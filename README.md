# IPython Exec Server

Run Python code from many clients in **one long-lived IPython kernel**, over **HTTP, TCP and UDP**.

The kernel starts with the server and stays open. Import your library once, and every
later request can use it: `my_library.run()`, then `my_library.add(...)`. Requests **wait
in line** and run one after another in arrival order, so they never get in each other's way.

* Python 3.12+ (tested on 3.12 and 3.13), Docker-ready, typed (`mypy --strict` clean), SOLID layers.
* Three servers, one kernel: `HttpServer` (FastAPI), `TcpServer`, `UdpServer`.
  All three are children of the parent class `SocketServer`. Config picks which ones run.
* JSON in, JSON out: code, variables to inject, variables to read back, timeout.
* Safety: timeouts (Ctrl-C first, restart only if needed), automatic recovery after a
  crash, output caps, a limit on how many can wait in line, an optional API key, and a
  non-root container.
* Workspace: upload files and modules. Edited modules hot-reload without a restart.

**Contents:** [Quick start](#quick-start) ·
[Your library on the kernel](#your-library-on-the-kernel-requests-waiting-like-a-queue) ·
[The three servers](#the-three-servers) · [Python client](#python-client-clientexec_client-standard-library-only) ·
[Using it as a library](#using-it-as-a-library) · [Configuration](#configuration) ·
[Architecture](#architecture-solid) · [Tests](#tests) · [Troubleshooting](#troubleshooting) ·
[Releasing](#releasing) · [Security](#security)

---

## Quick start

```bash
docker compose up -d --build
curl http://127.0.0.1:8000/health                 # {"message":"ok"}

pip install ./client                              # the client: standard library only, installs anywhere
exec-client run "6 * 7"                           # HTTP
exec-client --transport tcp run "6 * 7"           # TCP
exec-client --transport udp ping                  # UDP
```

Interactive HTTP docs: **http://127.0.0.1:8000/docs**

Try a full job, with variables in and out (see [`examples/job.json`](examples/job.json)):

```bash
exec-client run-file examples/job.json
exec-client run "y = x * 2" --var x=21 --get y
curl -s -X POST http://127.0.0.1:8000/execute -H 'Content-Type: application/json' \
     -d '{"code": "import sys; sys.version"}'
```

Without Docker (Python 3.12+):

```bash
python -m venv .venv && source .venv/bin/activate
pip install .                                   # or: pip install ipython-exec-server (once published)
exec-server --write-default-config config.json  # every setting, ready to edit
exec-server --config config.json
```

---

## Your library on the kernel, requests waiting like a queue

1. **Make the library importable** in the kernel. Pick one of these:
   * drop `my_library.py` (or a package folder) into `./workspace`, since it is on `sys.path`, or
   * `pip install` it in the `Dockerfile` (there's a commented spot).
2. **Import it once per kernel.** Add it to `config/config.json`:
   ```json
   "kernel_preload_modules": ["my_library"]
   ```
   It is imported every time the kernel starts or restarts. If the import fails, the
   kernel still runs and `GET /kernel/status` shows the reason in `startup_error`.
3. **Send requests** from any number of clients:
   ```python
   from exec_client import HttpExecClient, TcpExecClient

   HttpExecClient("127.0.0.1", 8000).execute("my_library.run()")  # takes a while
   TcpExecClient("127.0.0.1", 8001).execute("my_library.add(5)")  # sent meanwhile: waits, then runs
   ```
   The second request **waits until the first has finished**, then runs and sees its
   results. Every response contains only its own output, and `timing.queued_ms` says
   how long it waited.

See it live: `python examples/library_queue_demo.py`.

How the line behaves:

| situation | what happens |
|---|---|
| kernel busy | the request waits its turn (first come, first served) |
| more than `max_queue_size` waiting | immediate error 503 "busy, try again" (`Retry-After: 5`) |
| waited longer than `queue_timeout` | error 503 |
| code runs past its `timeout` | Ctrl-C (variables kept); restart if it won't stop; `status: "timeout"` |
| kernel crashes | restarted automatically; `status: "kernel_died"` (variables lost) |
| client disconnects mid-run | its code is interrupted, so the next client starts clean |

---

## The three servers

All three accept the same job and return the same result:

```json
{"code": "total = sum(numbers)", "variables": {"numbers": [1, 2, 3]}, "return_variables": ["total"], "timeout": 10}
```
```json
{"request_id": "3f9c1a2b7d10", "status": "ok", "execution_count": 4, "stdout": "", "stderr": "",
 "result": null, "outputs": [], "error": null, "variables": {"total": 6}, "variable_errors": {},
 "truncated": false, "timing": {"queued_ms": 0.1, "run_ms": 3.2}}
```

`status` is `ok`, `error` (your code raised; see `error.ename/evalue/traceback`), `timeout`
or `kernel_died`. A failing piece of user code is not a server error.

### HTTP (port 8000), `HttpServer`

| method | path | purpose |
|---|---|---|
| GET | `/health` | 200 while the kernel is alive (no API key) |
| POST | `/execute` | run a JSON job |
| POST | `/execute/file` | run an uploaded `.json` job file (form field `file`) |
| GET | `/kernel/status` | alive, busy, waiting requests, executions, restarts, startup_error |
| POST | `/kernel/interrupt` | Ctrl-C the running code (variables kept) |
| POST | `/kernel/restart` | fresh kernel; waits for the running code first |
| GET / POST / DELETE | `/files`, `/files/{path}` | list, upload (`file`, optional `path`), download, delete |
| GET | `/config` | settings in use (API key shown as `***`) |

Errors: 400 bad path · 401 API key · 404 no such file · 413 too large · 422 invalid job · 503 busy or kernel down.

### TCP (port 8001), `TcpServer`: one JSON object per line

```bash
printf '{"command": "execute", "code": "6 * 7"}\n' | nc 127.0.0.1 8001
```

A connection can send many lines; replies come back in the same order. Many connections
are served at once and share the kernel's line.

### UDP (port 8002), `UdpServer`: one JSON object per datagram

```bash
echo '{"command": "ping"}' | nc -u -w1 127.0.0.1 8002
```

Good for small, quick commands. A reply must fit in one datagram (~64 KB); bigger ones
are replaced by a `ResponseTooLargeError` that suggests TCP or HTTP. UDP itself doesn't
guarantee delivery, so the client uses a timeout and never re-sends (code never runs twice).

### TCP/UDP message format (JSON schemas in `servers/socket_protocol/schemas.py`)

```text
request : {"command": "execute", "request_id": "optional", "api_key": "if set", ...arguments}
success : {"ok": true,  "request_id": "...", "command": "execute", "result": {...}}
failure : {"ok": false, "request_id": "...", "error": {"type": "QueueFullError", "message": "...", "status": 503}}
```

| command | arguments | result |
|---|---|---|
| `execute` (default) | `code`, `variables`, `return_variables`, `timeout` | execution result (as above) |
| `ping` | – (no API key needed) | `{"message": "pong"}` |
| `kernel_status` | – | kernel status |
| `interrupt_kernel` / `restart_kernel` | – | `{"message": ...}` |
| `list_files` | – | workspace files |
| `show_settings` | – | settings (API key hidden) |

`exec-server --print-protocol-schema` prints the JSON Schema of every message, so you can
generate or validate clients in any language.

---

## Python client (`client/exec_client/`, standard library only)

```bash
pip install ./client          # gives the `exec_client` package and the `exec-client` command
```

```python
from exec_client import HttpExecClient, TcpExecClient, UdpExecClient, ExecServerRequestError

client = TcpExecClient("127.0.0.1", 8001, api_key=None)
result = client.execute("y = x * 2", variables={"x": 21}, return_variables=["y"])
print(result["variables"]["y"])  # 42

http = HttpExecClient("127.0.0.1", 8000)
http.upload_file("my_library.py")  # HTTP only: upload / download / delete files
```

```
client/exec_client/
  base_client.py         ExecClient - parent class: execute, kernel_status, restart_kernel ...
  http_client.py         HttpExecClient (also moves files)
  json_socket_client.py  JsonSocketClient - the JSON protocol shared by TCP and UDP
  tcp_client.py          TcpExecClient
  udp_client.py          UdpExecClient
  constants.py           transports, default ports, commands, routes, wire field names
  errors.py              ExecServerRequestError (same status codes over every transport)
  cli.py                 the exec-client command
```

Command line: `run`, `run-script FILE`, `run-file JOB.json`, `upload FILE [PATH]`, `status`,
`files`, `interrupt`, `restart`, `ping`. Global options: `--transport http|tcp|udp`, `--host`,
`--port`, `--api-key` and `--json`. `run` and `run-script` also take `--var NAME=VALUE`,
`--get NAME` (both repeatable; `--var` values are read as JSON when possible, else as text)
and `--timeout SECONDS`. Defaults can come from the environment:
`EXEC_TRANSPORT`, `EXEC_HOST` and `EXEC_API_KEY`. The exit code is 0 when the code ran, 1 when
the code raised, and 2 when the request failed.

Load test across all three servers: `python examples/many_clients.py --clients 30`.

---

## Using it as a library

`exec_server` is a typed package (`py.typed`). Everything in `exec_server.__all__` is its
public, semantically versioned API. `import exec_server` loads no third-party package
until you touch something that needs one.

```python
import asyncio
import exec_server

settings = exec_server.Settings(enabled_servers=("tcp",), tcp_port=9001, kernel_preload_modules=("my_library",))
exec_server.run(settings)  # blocking; Ctrl-C / SIGTERM stops it


async def main() -> None:  # or inside your own event loop
    stop = asyncio.Event()
    await exec_server.serve(settings, shutdown_requested=stop)
```

Extension points: subclass `exec_server.SocketServer` for a new transport, or implement a
Protocol from `exec_server.interfaces` (kernel, storage, settings source) and wire it in
`container.py`. To run the servers around services you built yourself, pass
`application_services=` to `serve()`.

---

## Configuration

Layers, later ones win: **built-in defaults < `config/config.json` < environment variables**.

```json
{
  "enabled_servers": ["http", "tcp", "udp"],
  "kernel_preload_modules": ["my_library"],
  "exec_timeout_default": 60
}
```

* File: `exec-server --config FILE`, else `$CONFIG_FILE`, else `./config.json` if present.
  Start one with `exec-server --write-default-config config.json`.
  Docker compose mounts `./config`; edit the file, then run `docker compose restart`.
* Environment: the same name in UPPER case (`EXEC_TIMEOUT_DEFAULT=60`). Lists are
  comma-separated (`ENABLED_SERVERS=http,tcp`). Keep `API_KEY` in `.env`.
* Mistakes stop startup with a clear message: unknown keys, wrong types (with the
  setting's name), invalid JSON (line and column), and impossible values.
* `exec-server --print-config` shows the final settings and where they came from.

| key | default | meaning |
|---|---|---|
| `enabled_servers` | `["http","tcp","udp"]` | which servers run (all share one kernel) |
| `bind_host` | `127.0.0.1` | address to listen on (`0.0.0.0` in Docker) |
| `http_port` / `tcp_port` / `udp_port` | `8000` / `8001` / `8002` | ports; `0` = any free port |
| `api_key` | *(empty)* | if set: HTTP header `X-API-Key`, or `"api_key"` in TCP/UDP messages |
| `log_level` | `info` | `critical`, `error`, `warning`, `info`, `debug` or `trace` |
| `kernel_name` | `python3` | Jupyter kernel spec |
| `workspace_dir` | `./workspace` | kernel working directory + uploads (relative to the config file) |
| `kernel_preload_modules` | `[]` | modules imported in every fresh kernel |
| `kernel_autoreload` | `true` | `%autoreload 2`: edited modules reload automatically |
| `kernel_startup_code` | *(empty)* | extra code run in every fresh kernel |
| `kernel_startup_timeout` | `60` | seconds to wait for the kernel to start |
| `exec_timeout_default` / `exec_timeout_max` | `30` / `600` | seconds per job (default / hard cap) |
| `interrupt_grace` | `5` | seconds after Ctrl-C before the kernel is restarted |
| `max_queue_size` / `queue_timeout` | `100` / `300` | max waiting requests / max seconds waiting |
| `max_output_chars` / `max_code_chars` | `1000000` | caps on output and on code length |
| `max_upload_mb` | `100` | max upload size |

---

## Architecture (SOLID)

```
src/exec_server/
  domain/                  pure logic, no I/O: jobs, limits, results, output, variable transfer, ServerKind
  interfaces/              Protocols (ports): Kernel (= KernelProcessController + KernelCodeRunner),
                           KernelAccessQueue, KernelRestarter, WorkspaceFileStorage, Clock, SettingsSource
  adapters/                real implementations
    kernel/                JupyterIPythonKernel + jupyter_messages (Jupyter protocol names)
    queue/                 FifoKernelAccessQueue
    storage/               LocalDiskWorkspaceStorage
    settings/              JsonFileSettingsSource, EnvironmentVariablesSettingsSource
    clock/                 SystemClock
  services/                use cases, depend only on interfaces:
                           KernelCodeExecutor, KernelLifecycleManager, WorkspaceFileManager
  servers/
    socket_server.py       SocketServer - the parent class of every server
    multi_server_runner.py starts the kernel, then every server; stops in reverse
    utils.py               stop_servers_quietly
    shared/                used by all transports: json_schemas, error_status (HTTPStatus), request_ids
    socket_protocol/       what TCP and UDP speak:
                           constants (Command), schemas (JSON envelopes), commands, dispatcher, utils
    http/                  constants, HttpServer, app_factory, api_key_guard, error_handlers,
                           dependencies, utils, routes/
    tcp/                   constants, TcpServer, utils
    udp/                   constants, UdpServer, DatagramReceiver, utils
  settings.py              typed, validated Settings
  container.py             composition root: the ONLY place concrete classes are named
```

Rules the code follows:

* **Dependencies point inward.** Servers and adapters depend on services and interfaces.
  Services depend on interfaces and the domain. The domain depends on nothing.
* **No magic values.** Wire names, routes, headers, commands, Jupyter message types,
  limits and status codes are named constants or enums (`StrEnum`, `HTTPStatus`), kept in
  the `constants.py` of the folder that owns them.
* **One reason to change per module.** Each transport lives in its own folder, and each
  route group and command handler is a small, separate unit.
* **Helpers are public and tested.** Each folder keeps its stateless helper functions in
  its own `utils.py`. There are no module-level `_private` helpers. A helper class (like
  `DatagramReceiver`) gets its own module. Private attributes and methods inside classes
  (`self._kernel`) are normal encapsulation.
* **Every wire format is a schema.** HTTP bodies and TCP/UDP envelopes are pydantic models.
  Their JSON Schema is published at `/docs` (HTTP) and by `exec-server --print-protocol-schema`.

**Add a kind of server** (e.g. WebSocket): create `servers/websocket/` with its
`constants.py`, `utils.py` and a `WebSocketServer(SocketServer)` child that implements `server_kind`,
`_open_listening_socket` and `_close_listening_socket`. Then add a `ServerKind` member and
one builder in `container.SERVER_BUILDERS`. The parent class already provides start/stop,
`bound_address`, `wait_until_closed`, logging and `ServerBindError` for busy ports.

**Add a TCP/UDP command**: add it to `Command`, write the handler, and register it in `COMMAND_HANDLERS`.

**Swap an implementation** (a remote kernel, S3 storage): write a class that satisfies
the interface, add it to that interface's contract-test fixture, and change one line in `container.py`.

---

## Tests

```bash
docker build --target test -t ipython-exec-server:test . && docker run --rm ipython-exec-server:test
```

Locally: `pip install ".[dev]"`, then:

* `pytest -m "not integration"` runs the fast unit tests.
* `pytest -m integration` runs the real kernel, real sockets and the whole program.
* `mypy`, `ruff check .` and `ruff format --check .` check types (strict, server and client),
  lint and formatting, the same as CI. Install the client too (`pip install ./client`) to run the client tests.

* `tests/` mirrors `src/exec_server/` and `client/exec_client/` file by file. Fixtures sit in layered `conftest.py` files, and
  every interface has a fake in `tests/fakes/`.
* Contract tests (`tests/interfaces/`) run the same checks against every implementation.
  For example, the fake kernel and the real Jupyter kernel must behave alike.
* Integration flows (`tests/integration/`) start the real program (kernel + HTTP + TCP +
  UDP) and drive it with the real client. That includes the `library.run` / `library.add`
  queue case.

---

## Troubleshooting

| symptom | what to check |
|---|---|
| `ServerBindError` at startup | the port is taken. Change `http_port`/`tcp_port`/`udp_port` (or the `*_HOST_PORT` values in `.env` for Docker), or use `0` for any free port |
| `ModuleNotFoundError` for your library | it must be in `workspace_dir` or installed in the image. `GET /kernel/status` shows `startup_error` if a preload failed |
| startup stops with a config error | the message names the key. Run `exec-server --print-config` to see the final values and where each one came from |
| 401 / `"status": 401` | an `api_key` is set: send `X-API-Key` (HTTP), `"api_key"` (TCP/UDP) or `--api-key` / `EXEC_API_KEY` (client) |
| 503 busy | too many requests waiting (`max_queue_size`) or waited too long (`queue_timeout`). Retry later, or raise the limits |
| variables are gone | the kernel was restarted: by a timeout that Ctrl-C couldn't stop, a crash (`kernel_died`) or `/kernel/restart` |
| UDP reply is `ResponseTooLargeError`, or no reply at all | use TCP or HTTP for large outputs. UDP can drop packets, so the client times out instead of re-sending |
| edits to my module don't show up | `kernel_autoreload` must be `true`. Some changes (new classes, C extensions) still need `/kernel/restart` |
| no change after editing `config/config.json` in Docker | run `docker compose restart`. Settings are read once at startup |

Logs: `docker compose logs -f`, or set `log_level` to `debug`.

---

## Releasing

```bash
pip install build twine
python -m build --outdir dist . && python -m build --outdir dist client   # server + client
twine check dist/* && twine upload dist/*
```

1. Bump `__version__` in `src/exec_server/__init__.py` (and `client/exec_client/__init__.py`).
2. Add an entry to `CHANGELOG.md`.
3. Before the first upload, fill in `license`, `authors` and `[project.urls]` in both
   `pyproject.toml` files.

CI (`.github/workflows/ci.yml`) runs lint, strict typing, unit and integration tests on
Python 3.12 and 3.13, then builds and `twine check`s the distributions.

---

## Security

The server **runs any code it receives**. Treat access to it like shell access to the container.

* Compose publishes the ports on `127.0.0.1` only (your machine).
* Before exposing it, set `API_KEY` and put HTTP behind HTTPS (e.g. a reverse proxy).
  TCP and UDP are plain text; keep them on trusted networks.
* The container runs as a non-root user and can write only to `/workspace` and its home folder.
