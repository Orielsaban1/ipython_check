"""UdpServer over a real localhost socket (services are fakes)."""

import asyncio
import json
import socket

import pytest

from exec_server.domain.errors import ServerBindError
from exec_server.servers.udp.udp_server import UdpServer

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


class UdpReplyCollector(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.replies: asyncio.Queue[bytes] = asyncio.Queue()

    def datagram_received(self, data, addr):
        self.replies.put_nowait(data)


@pytest.fixture
def send_udp_datagram():
    """Send one JSON message (or raw bytes) as a datagram; return the decoded reply."""

    async def _send(server, message, timeout_seconds=5.0):
        loop = asyncio.get_running_loop()
        transport, collector = await loop.create_datagram_endpoint(UdpReplyCollector, remote_addr=server.bound_address)
        try:
            transport.sendto(message if isinstance(message, bytes) else json.dumps(message).encode())
            return json.loads(await asyncio.wait_for(collector.replies.get(), timeout_seconds))
        finally:
            transport.close()

    return _send


# --- success --------------------------------------------------------------------


async def test_server_listens_on_a_free_port(running_udp_server):
    assert running_udp_server.server_kind == "udp"
    assert running_udp_server.bound_address[1] > 0


async def test_datagram_request_gets_a_datagram_reply(running_udp_server, send_udp_datagram):
    reply = await send_udp_datagram(running_udp_server, {"code": "6 * 7", "request_id": "u1"})
    assert (reply["ok"], reply["request_id"], reply["result"]["result"]) == (True, "u1", "42")


async def test_many_datagrams_at_once_are_all_answered(running_udp_server, send_udp_datagram):
    replies = await asyncio.gather(*(send_udp_datagram(running_udp_server, {"code": f"{n} * 2"}) for n in range(10)))
    assert sorted(int(reply["result"]["result"]) for reply in replies) == [n * 2 for n in range(10)]


# --- failure --------------------------------------------------------------------


async def test_bad_datagram_gets_an_error_reply(running_udp_server, send_udp_datagram):
    reply = await send_udp_datagram(running_udp_server, b"not json")
    assert reply["error"]["type"] == "InvalidRequestMessageError"


async def test_response_too_big_for_a_datagram_gets_an_error_reply(request_dispatcher, send_udp_datagram):
    server = UdpServer("127.0.0.1", 0, request_dispatcher, maximum_datagram_bytes=200)
    await server.start_serving()
    try:
        reply = await send_udp_datagram(server, {"code": "print('x' * 500)", "request_id": "big"})
    finally:
        await server.stop_serving()
    assert (reply["error"]["type"], reply["request_id"]) == ("ResponseTooLargeError", "big")
    assert "use the TCP or HTTP server" in reply["error"]["message"]


async def test_port_already_in_use_raises(request_dispatcher):
    blocker = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    blocker.bind(("127.0.0.1", 0))
    try:
        server = UdpServer("127.0.0.1", blocker.getsockname()[1], request_dispatcher)
        with pytest.raises(ServerBindError, match="UDP server could not listen"):
            await server.start_serving()
        assert not server.is_serving
    finally:
        blocker.close()
