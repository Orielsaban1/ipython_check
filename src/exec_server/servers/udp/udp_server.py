"""``UdpServer`` - one request per datagram, one response datagram back to the sender.

Good for small, quick commands. A response that doesn't fit in one datagram is
replaced by a ``ResponseTooLargeError`` reply. UDP doesn't guarantee delivery,
so clients use a timeout (and must not blindly re-send code).

    $ echo '{"command": "ping"}' | nc -u -w1 127.0.0.1 8002
"""

from __future__ import annotations

import asyncio

from exec_server.domain.server_kind import ServerKind
from exec_server.servers.socket_protocol.dispatcher import SocketRequestDispatcher
from exec_server.servers.socket_server import SocketAddress, SocketServer
from exec_server.servers.udp.constants import MAXIMUM_DATAGRAM_BYTES
from exec_server.servers.udp.datagram_receiver import DatagramReceiver
from exec_server.servers.udp.utils import fit_response_into_datagram


class UdpServer(SocketServer):
    def __init__(
        self,
        bind_host: str,
        requested_port: int,
        request_dispatcher: SocketRequestDispatcher,
        maximum_datagram_bytes: int = MAXIMUM_DATAGRAM_BYTES,
    ) -> None:
        super().__init__(bind_host, requested_port)
        self._request_dispatcher = request_dispatcher
        self._maximum_datagram_bytes = maximum_datagram_bytes
        self._transport: asyncio.DatagramTransport | None = None
        self._pending_answers: set[asyncio.Task[None]] = set()

    @property
    def server_kind(self) -> ServerKind:
        return ServerKind.UDP

    async def _open_listening_socket(self, bind_host: str, requested_port: int) -> SocketAddress:
        loop = asyncio.get_running_loop()
        self._transport, _ = await loop.create_datagram_endpoint(
            lambda: DatagramReceiver(self._start_answering), local_addr=(bind_host, requested_port)
        )
        host, port = self._transport.get_extra_info("sockname")[:2]
        return str(host), int(port)

    async def _close_listening_socket(self) -> None:
        for answer in tuple(self._pending_answers):
            answer.cancel()
        await asyncio.gather(*self._pending_answers, return_exceptions=True)
        if self._transport is not None:
            self._transport.close()
            self._transport = None

    def _start_answering(self, datagram: bytes, sender_address: SocketAddress) -> None:
        answer = asyncio.create_task(self._answer(datagram, sender_address))
        self._pending_answers.add(answer)
        answer.add_done_callback(self._pending_answers.discard)

    async def _answer(self, datagram: bytes, sender_address: SocketAddress) -> None:
        response = await self._request_dispatcher.handle_raw_request(datagram)
        response = fit_response_into_datagram(response, datagram, self._maximum_datagram_bytes)
        if self._transport is not None:
            self._transport.sendto(response, sender_address)
