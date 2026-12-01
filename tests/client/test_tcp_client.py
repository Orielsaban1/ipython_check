import asyncio
import socket

import pytest

from exec_client import TcpExecClient

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


async def test_large_output_comes_back_over_tcp(tcp_client):
    result = await asyncio.to_thread(tcp_client.execute, "print('x' * 200)")
    assert result["stdout"] == "x" * 200 + "\n"


async def test_requests_from_one_client_share_the_kernel(tcp_client):
    await asyncio.to_thread(tcp_client.execute, "shared_value = 'kept'")
    assert (await asyncio.to_thread(tcp_client.execute, "shared_value"))["result"] == "'kept'"


async def test_unreachable_server_raises_a_connection_error():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
    client = TcpExecClient("127.0.0.1", free_port, timeout_seconds=2)
    with pytest.raises(ConnectionRefusedError):
        await asyncio.to_thread(client.ping)
