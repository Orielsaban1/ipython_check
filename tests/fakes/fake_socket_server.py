"""A SocketServer child that opens no real socket, for testing the parent class and the runner."""

from __future__ import annotations

from exec_server.domain.server_kind import ServerKind
from exec_server.servers.socket_server import SocketAddress, SocketServer

FAKE_BOUND_PORT = 4242


class FakeSocketServer(SocketServer):
    def __init__(
        self, kind: ServerKind = ServerKind.TCP, fail_to_bind: bool = False, events: list[str] | None = None
    ) -> None:
        super().__init__("127.0.0.1", 0)
        self._kind = kind
        self.fail_to_bind = fail_to_bind
        self.events = events if events is not None else []  # a shared list shows the start/stop order

    @property
    def server_kind(self) -> ServerKind:
        return self._kind

    def close_by_itself(self) -> None:
        """Simulate the server crashing or exiting without stop_serving()."""
        self.events.append(f"{self._kind}:crashed")
        self._report_closed_by_itself()

    async def _open_listening_socket(self, bind_host: str, requested_port: int) -> SocketAddress:
        if self.fail_to_bind:
            raise OSError("simulated: address already in use")
        self.events.append(f"{self._kind}:open")
        return bind_host, FAKE_BOUND_PORT

    async def _close_listening_socket(self) -> None:
        self.events.append(f"{self._kind}:close")
