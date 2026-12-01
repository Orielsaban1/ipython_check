"""``TcpServer`` - one request per line in, one response per line out.

A connection may send many requests; they are answered in order. Many
connections are served at the same time and share the kernel's waiting line.

    $ printf '{"code": "6 * 7"}\\n' | nc 127.0.0.1 8001
"""

from __future__ import annotations

import asyncio
import logging

from exec_server.domain.errors import InvalidRequestMessageError
from exec_server.domain.server_kind import ServerKind
from exec_server.servers.socket_protocol.dispatcher import SocketRequestDispatcher
from exec_server.servers.socket_protocol.utils import encode_failure_response
from exec_server.servers.socket_server import SocketAddress, SocketServer
from exec_server.servers.tcp.utils import is_blank_line, send_line

logger = logging.getLogger(__name__)


class TcpServer(SocketServer):
    def __init__(
        self,
        bind_host: str,
        requested_port: int,
        request_dispatcher: SocketRequestDispatcher,
        maximum_message_bytes: int,
    ) -> None:
        super().__init__(bind_host, requested_port)
        self._request_dispatcher = request_dispatcher
        self._maximum_message_bytes = maximum_message_bytes
        self._listener: asyncio.Server | None = None
        self._client_connections: set[asyncio.StreamWriter] = set()
        self._client_handlers: set[asyncio.Task[None]] = set()

    @property
    def server_kind(self) -> ServerKind:
        return ServerKind.TCP

    @property
    def connected_client_count(self) -> int:
        return len(self._client_connections)

    async def _open_listening_socket(self, bind_host: str, requested_port: int) -> SocketAddress:
        self._listener = await asyncio.start_server(
            self._serve_client, bind_host, requested_port, limit=self._maximum_message_bytes
        )
        host, port = self._listener.sockets[0].getsockname()[:2]
        return str(host), int(port)

    async def _close_listening_socket(self) -> None:
        if self._listener is None:
            return
        self._listener.close()
        for handler in tuple(self._client_handlers):
            handler.cancel()  # KernelCodeExecutor interrupts a job that is still running
        for connection in tuple(self._client_connections):
            connection.close()
        await asyncio.gather(*self._client_handlers, return_exceptions=True)
        await self._listener.wait_closed()
        self._listener = None

    async def _serve_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        handler = asyncio.current_task()
        if handler is not None:
            self._client_handlers.add(handler)
        self._client_connections.add(writer)
        peer = writer.get_extra_info("peername")
        logger.debug("TCP client connected: %s", peer)
        try:
            await self._answer_until_disconnected(reader, writer)
        except (ConnectionError, asyncio.IncompleteReadError):
            pass  # the client went away
        finally:
            self._client_connections.discard(writer)
            if handler is not None:
                self._client_handlers.discard(handler)
            writer.close()
            logger.debug("TCP client disconnected: %s", peer)

    async def _answer_until_disconnected(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        while True:
            try:
                line = await reader.readline()
            except ValueError:  # longer than maximum_message_bytes: the stream can't be resynchronised
                too_large = InvalidRequestMessageError(f"request is larger than {self._maximum_message_bytes} bytes")
                await send_line(writer, encode_failure_response(too_large, None))
                return
            if not line:
                return  # end of stream
            if not is_blank_line(line):
                await send_line(writer, await self._request_dispatcher.handle_raw_request(line))
