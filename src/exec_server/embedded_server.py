"""``ExecServer`` - the one class you need: a server (HTTP, TCP or UDP) with its own IPython kernel.

    from exec_server import ExecServer

    with ExecServer("tcp", port=9001) as server:         # any Settings field as a keyword
        server.execute("10 + 20")["result"]              # '30'
        server.execute("x = n * 2", variables={"n": 5}, return_variables=["x"])["variables"]   # {'x': 10}
        server.kernel_status()                           # alive, busy, waiting_requests, executions ...
        server.interrupt_kernel()                        # stop the running code (call it from another thread)
        server.restart_kernel()                          # a fresh kernel: every variable is gone
        server.upload_file("data.csv")                   # also list_files, download_file, delete_file
        server.show_settings()

Without ``with``: ``server.start()`` ... ``server.stop()``. Port 0 picks a free port; ``server.address``
tells which. Every ``ExecServer`` has its own kernel and runs in the background, so one program can run
several. The methods return the same dicts a network client gets, and wait in the same line as clients.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Mapping
from pathlib import Path
from typing import Any, Final

from exec_server.container import build_application_services, build_enabled_servers
from exec_server.domain.errors import ConfigError
from exec_server.domain.server_kind import ServerKind
from exec_server.servers.background_server_thread import (
    DEFAULT_START_TIMEOUT_SECONDS,
    DEFAULT_STOP_TIMEOUT_SECONDS,
    BackgroundServerThread,
)
from exec_server.servers.shared.json_schemas import ExecuteRequestBody, MessageBody, WorkspaceFileBody
from exec_server.servers.shared.request_ids import new_request_id
from exec_server.servers.socket_protocol.commands import COMMAND_HANDLERS
from exec_server.servers.socket_protocol.constants import Command
from exec_server.servers.socket_protocol.utils import as_json_data
from exec_server.servers.socket_server import SocketServer
from exec_server.services.application_services import ApplicationServices
from exec_server.settings import Settings

#: The Settings field that holds the port of each kind of server.
PORT_SETTING_BY_SERVER_KIND: Final = {
    ServerKind.HTTP: "http_port",
    ServerKind.TCP: "tcp_port",
    ServerKind.UDP: "udp_port",
}
#: Chosen through ``transport``, ``host`` and ``port`` - not accepted as setting keywords.
SETTINGS_SET_BY_ARGUMENTS: Final = frozenset({"enabled_servers", "bind_host", *PORT_SETTING_BY_SERVER_KIND.values()})
UPLOAD_CHUNK_BYTES: Final = 1024 * 1024


class ExecServer:
    def __init__(
        self,
        transport: ServerKind | str = ServerKind.TCP,
        *,
        host: str = "127.0.0.1",
        port: int | None = None,
        application_services: ApplicationServices | None = None,
        **settings: Any,
    ) -> None:
        """``transport``: http, tcp or udp. ``port``: None = the transport's default port, 0 = any free port.

        Other keywords are ``Settings`` fields (``workspace_dir``, ``api_key``, ``kernel_preload_modules``,
        ``exec_timeout_default`` ...). ``application_services``: services you wired yourself (e.g. fakes in
        tests); by default the real kernel is used. Raises ``ConfigError``.
        """
        self.server_kind = parse_server_kind(transport)
        self.settings = build_single_server_settings(self.server_kind, host, port, settings)
        self._application_services = application_services
        self._server: SocketServer | None = None
        self._background: BackgroundServerThread | None = None

    # ---------------------------------------------------------------- start / stop --
    def start(self, timeout_seconds: float = DEFAULT_START_TIMEOUT_SECONDS) -> ExecServer:
        """Start the kernel and the server; return once it listens.

        Raises ``KernelUnavailableError``, ``ServerBindError``, ``WorkspaceUnavailableError``,
        ``TimeoutError``, or ``RuntimeError`` if this object was started before.
        """
        if self._background is not None:
            raise RuntimeError("this ExecServer was already started; create a new one to start again")
        services = self._application_services or build_application_services(self.settings)
        (self._server,) = build_enabled_servers(self.settings, services)
        self._background = BackgroundServerThread(services, [self._server])
        self._background.start(timeout_seconds)
        return self

    def stop(self, timeout_seconds: float = DEFAULT_STOP_TIMEOUT_SECONDS) -> None:
        """Stop the server, then the kernel. Safe to call more than once."""
        if self._background is not None:
            self._background.stop(timeout_seconds)

    def wait(self, timeout_seconds: float | None = None) -> None:
        """Block until the server stops (``stop`` from another thread, or a failure)."""
        if self._background is not None:
            self._background.wait(timeout_seconds)

    def __enter__(self) -> ExecServer:
        return self.start()

    def __exit__(self, *_: object) -> None:
        self.stop()

    # ---------------------------------------------------------------------- status --
    @property
    def is_running(self) -> bool:
        return self._background is not None and self._background.is_running

    @property
    def address(self) -> tuple[str, int]:
        """(host, port) the server listens on - the real port, also when you asked for port 0."""
        bound_address = self._server.bound_address if self._server is not None else None
        if bound_address is None:
            raise RuntimeError("the server is not running")
        return str(bound_address[0]), int(bound_address[1])

    def __repr__(self) -> str:
        if not self.is_running:
            return f"ExecServer({self.server_kind.value!r}, stopped)"
        host, port = self.address
        return f"ExecServer({self.server_kind.value!r}, listening on {host}:{port})"

    # ------------------------------------------------------------ code and kernel --
    def execute(
        self,
        code: str,
        *,
        variables: Mapping[str, Any] | None = None,
        return_variables: list[str] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Run ``code`` in this server's kernel. Raises ``InvalidRequestMessageError``, ``QueueFullError`` ..."""
        job = ExecuteRequestBody.model_construct(
            code=code, variables=dict(variables or {}), return_variables=list(return_variables or []), timeout=timeout
        )
        return dict(self._run_command(Command.EXECUTE, job.model_dump()))  # the handler validates the job

    def kernel_status(self) -> dict[str, Any]:
        """alive, busy, waiting_requests, started_at, executions, restarts, startup_error. Never waits in line."""
        return dict(self._run_command(Command.KERNEL_STATUS))

    def interrupt_kernel(self) -> dict[str, Any]:
        """Stop the code that is running right now (like Ctrl-C in IPython); variables are kept."""
        return dict(self._run_command(Command.INTERRUPT_KERNEL))

    def restart_kernel(self) -> dict[str, Any]:
        """Wait until the kernel is idle, then restart it; every variable is gone afterwards."""
        return dict(self._run_command(Command.RESTART_KERNEL))

    def show_settings(self) -> dict[str, Any]:
        return dict(self._run_command(Command.SHOW_SETTINGS))

    # ------------------------------------------------------------- workspace files --
    def list_files(self) -> list[dict[str, Any]]:
        return list(self._run_command(Command.LIST_FILES))

    def upload_file(self, local_path: str | Path, workspace_path: str | None = None) -> dict[str, Any]:
        """Copy a local file into the kernel's workspace (named like the local file unless you say otherwise)."""
        source = Path(local_path)

        async def upload(services: ApplicationServices) -> Any:
            stored = await services.file_manager.upload_file(workspace_path or source.name, read_in_chunks(source))
            return as_json_data(WorkspaceFileBody.from_stored_file(stored))

        return dict(self._in_background().run_on_server_loop(upload))

    def download_file(self, workspace_path: str) -> bytes:
        """The content of a workspace file. Raises ``WorkspaceFileNotFoundError``."""

        async def download(services: ApplicationServices) -> bytes:
            _, chunks = await services.file_manager.open_file_for_download(workspace_path)
            return b"".join([chunk async for chunk in chunks])

        return self._in_background().run_on_server_loop(download)

    def delete_file(self, workspace_path: str) -> dict[str, Any]:
        """Delete a workspace file. Raises ``WorkspaceFileNotFoundError``."""

        async def delete(services: ApplicationServices) -> Any:
            await services.file_manager.delete_file(workspace_path)
            return as_json_data(MessageBody(message=f"deleted {workspace_path}"))

        return dict(self._in_background().run_on_server_loop(delete))

    # -------------------------------------------------------------------- helpers --
    def _run_command(self, command: Command, arguments: Mapping[str, Any] | None = None) -> Any:
        """Run one protocol command - the same code the TCP and UDP servers run for a client."""
        handler, request_id = COMMAND_HANDLERS[command], new_request_id()
        return self._in_background().run_on_server_loop(lambda services: handler(services, arguments or {}, request_id))

    def _in_background(self) -> BackgroundServerThread:
        if self._background is None:
            raise RuntimeError("the server is not running; call start() first")
        return self._background


def parse_server_kind(transport: ServerKind | str) -> ServerKind:
    """``"TCP"``, ``" tcp "`` and ``ServerKind.TCP`` all give ``ServerKind.TCP``. Raises ``ConfigError``."""
    try:
        return ServerKind(str(transport).strip().lower())
    except ValueError:
        available = [kind.value for kind in ServerKind]
        raise ConfigError(f"unknown transport {transport!r}; available: {available}") from None


def build_single_server_settings(
    server_kind: ServerKind, host: str, port: int | None, settings: dict[str, Any]
) -> Settings:
    """Settings that enable only ``server_kind``, listening on ``host``:``port``. Raises ``ConfigError``."""
    set_by_arguments = sorted(SETTINGS_SET_BY_ARGUMENTS & settings.keys())
    if set_by_arguments:
        raise ConfigError(f"set these through transport/host/port, not as settings: {set_by_arguments}")
    if port is not None:
        settings = settings | {PORT_SETTING_BY_SERVER_KIND[server_kind]: port}
    try:
        return Settings(enabled_servers=(server_kind.value,), bind_host=host, **settings)
    except TypeError as error:  # a keyword that is not a Settings field
        raise ConfigError(f"unknown setting: {error}") from None


async def read_in_chunks(path: Path) -> AsyncIterator[bytes]:
    """A local file's content, piece by piece, without blocking the event loop."""
    with path.open("rb") as file:
        while chunk := await asyncio.to_thread(file.read, UPLOAD_CHUNK_BYTES):
            yield chunk
