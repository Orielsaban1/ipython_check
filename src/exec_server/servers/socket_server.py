"""``SocketServer`` - the parent class of every server (HTTP, TCP, UDP).

It owns the lifecycle all servers share: start, stop, "am I serving?", "where am
I listening?", logging, and turning bind failures into ``ServerBindError``.
A child only says which kind it is and how to open and close its socket.

To add a kind of server (e.g. WebSocket): subclass, implement the three abstract
members, add a ``ServerKind`` and register a builder in ``container.SERVER_BUILDERS``.
"""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod

from exec_server.domain.errors import ServerBindError
from exec_server.domain.server_kind import ServerKind

logger = logging.getLogger(__name__)

SocketAddress = tuple[str, int]


class SocketServer(ABC):
    def __init__(self, bind_host: str, requested_port: int) -> None:
        self._bind_host = bind_host
        self._requested_port = requested_port  # 0 = let the operating system pick a free port
        self._bound_address: SocketAddress | None = None
        self._closed_event = asyncio.Event()

    # -------------------------------------------------------- for children --
    @property
    @abstractmethod
    def server_kind(self) -> ServerKind:
        """Which kind of server this is."""

    @abstractmethod
    async def _open_listening_socket(self, bind_host: str, requested_port: int) -> SocketAddress:
        """Start listening and return the address actually bound. May raise ``OSError``."""

    @abstractmethod
    async def _close_listening_socket(self) -> None:
        """Stop listening and drop open connections."""

    def _report_closed_by_itself(self) -> None:
        """Children call this when their socket closed without ``stop_serving`` (e.g. a crash)."""
        self._bound_address = None
        self._closed_event.set()

    # ----------------------------------------------- the shared lifecycle --
    @property
    def is_serving(self) -> bool:
        return self._bound_address is not None

    @property
    def bound_address(self) -> SocketAddress | None:
        """(host, port) while serving - useful when the requested port was 0 - else None."""
        return self._bound_address

    async def start_serving(self) -> None:
        """Open the listening socket. Raises ``ServerBindError`` (e.g. port in use). No-op if serving."""
        if self.is_serving:
            return
        try:
            self._bound_address = await self._open_listening_socket(self._bind_host, self._requested_port)
        except OSError as exc:
            requested = f"{self._bind_host}:{self._requested_port}"
            raise ServerBindError(f"{self._display_name} server could not listen on {requested}: {exc}") from exc
        self._closed_event.clear()
        logger.info("%s server listening on %s:%s", self._display_name, *self._bound_address)

    async def stop_serving(self) -> None:
        """Close the listening socket. Safe to call more than once."""
        if not self.is_serving:
            return
        await self._close_listening_socket()
        self._report_closed_by_itself()
        logger.info("%s server stopped", self._display_name)

    async def wait_until_closed(self) -> None:
        """Return once the server has stopped, by ``stop_serving`` or by itself."""
        await self._closed_event.wait()

    @property
    def _display_name(self) -> str:
        return self.server_kind.value.upper()
