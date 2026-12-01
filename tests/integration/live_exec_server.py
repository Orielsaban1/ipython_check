"""Runs the real program (kernel + servers, wired by the real container) in a background thread."""

from __future__ import annotations

from exec_server.container import build_application_services, build_enabled_servers
from exec_server.servers.background_server_thread import BackgroundServerThread
from exec_server.servers.socket_server import SocketServer
from exec_server.settings import Settings


class LiveExecServer:
    """Every server enabled in ``settings`` around one real kernel, like a real process."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.servers: list[SocketServer] = []
        self._background: BackgroundServerThread | None = None

    def start(self) -> LiveExecServer:
        """Start and wait until every server listens; raise the startup error if there is one."""
        services = build_application_services(self.settings)
        self.servers = build_enabled_servers(self.settings, services)
        self._background = BackgroundServerThread(services, self.servers)
        self._background.start()
        return self

    def start_and_return_startup_error(self) -> BaseException | None:
        """Start, and return the error startup failed with (None if it started fine)."""
        try:
            self.start()
        except Exception as error:
            return error
        return None

    def stop(self) -> None:
        if self._background is not None:
            self._background.stop()

    def port_of(self, server_kind: str) -> int:
        return next(s.bound_address[1] for s in self.servers if s.server_kind == server_kind and s.bound_address)
