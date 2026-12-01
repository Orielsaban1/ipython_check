import asyncio
import socket

import pytest

from exec_client import ExecServerRequestError, UdpExecClient
from exec_server.servers.udp.udp_server import UdpServer

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


async def test_small_command_round_trips_over_udp(udp_client):
    assert (await asyncio.to_thread(udp_client.execute, "2 ** 10"))["result"] == "1024"


async def test_response_too_big_for_a_datagram_raises_with_advice(request_dispatcher):
    server = UdpServer("127.0.0.1", 0, request_dispatcher, maximum_datagram_bytes=300)
    await server.start_serving()
    try:
        client = UdpExecClient(*server.bound_address, timeout_seconds=10)
        with pytest.raises(ExecServerRequestError, match="use the TCP or HTTP server") as raised:
            await asyncio.to_thread(client.execute, "print('x' * 1000)")
    finally:
        await server.stop_serving()
    assert raised.value.status == 413


async def test_no_answer_raises_a_timeout():
    silent = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    silent.bind(("127.0.0.1", 0))  # bound but never answers
    try:
        client = UdpExecClient(*silent.getsockname(), timeout_seconds=0.3)
        with pytest.raises(TimeoutError):
            await asyncio.to_thread(client.ping)
    finally:
        silent.close()
