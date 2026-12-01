# Changelog

All notable changes. The project follows [Semantic Versioning](https://semver.org):
the public API is what `exec_server.__all__` and `exec_client.__all__` export, plus the
HTTP/TCP/UDP wire formats and the settings keys.

## 3.3.0

### Changed
- Servers are named by transport only: `TcpServer`, `UdpServer` and `HttpServer`, all
  children of `SocketServer` (they were `TcpJsonServer`, `UdpJsonServer` and `HttpApiServer`).
- `servers/json_protocol/` is now `servers/socket_protocol/`, and `JsonRequestDispatcher`
  is now `SocketRequestDispatcher`.
- No module-level private helpers. Stateless helpers live in each folder's `utils.py`
  (public and tested). Helper classes such as `DatagramReceiver` live in their own modules.
  Every constant is public, in its folder's `constants.py`.
- Socket-protocol command handlers receive only their own arguments; the envelope is
  separated by the schema.

### Added
- JSON schemas (pydantic) for the socket protocol's envelopes: `SocketRequest`,
  `SocketSuccessResponse` and `SocketFailureResponse`.
- `exec-server --print-protocol-schema` prints their JSON Schema.
- `ExecutionOutcome.to_result()` (domain) replaces the executor's private result builder.

## 3.2.0

### Added
- Installable library: lazy public API (`import exec_server` imports no third-party
  package), `py.typed` markers, a single-source `__version__`, and PyPI metadata.
- `exec_server.run()` / `exec_server.serve()` to embed the server in your own program.
- `exec-server --write-default-config FILE` and `--version`; the default config ships inside the package.
- `ipython-exec-client` distribution (`client/`): `exec_client` package and `exec-client` command.
- Tests that build both wheels, install them into a clean environment and run them outside the repo.

### Changed
- `servers/` is split by transport: `http/`, `tcp/`, `udp/`, `json_protocol/` and `shared/`.
  Each has its own `constants.py`.
- Magic values became enums and constants: `ServerKind`, `Command`, `MessageField`,
  Jupyter message types, `OutputStream`, `RichOutputType` and `HTTPStatus`.
- Services take one `Kernel` (composite port) instead of the same object twice.
- The console script is now `exec-server` (was `ipython-exec-server`).

## 3.0.0

### Added
- TCP and UDP servers next to HTTP, all children of `SocketServer` and all sharing one kernel.
- `kernel_preload_modules` setting.

### Changed
- Settings renamed: `host` → `bind_host`, `port` → `http_port`.
