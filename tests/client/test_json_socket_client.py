"""The JSON protocol shared by the TCP and UDP clients, against the real servers (fake services)."""

import asyncio

import pytest

from exec_client import ExecServerRequestError, TcpExecClient
from exec_server.domain.errors import QueueFullError

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


# --- success --------------------------------------------------------------------


async def test_execute_returns_the_result(any_socket_client):
    result = await asyncio.to_thread(any_socket_client.execute, "x = 6\nx * 7", return_variables=["x"])
    assert (result["status"], result["result"], result["variables"]) == ("ok", "42", {"x": 6})


async def test_ping_answers_pong(any_socket_client):
    assert await asyncio.to_thread(any_socket_client.ping) == {"message": "pong"}


async def test_kernel_status_reports_alive(any_socket_client):
    assert (await asyncio.to_thread(any_socket_client.kernel_status))["alive"] is True


async def test_api_key_is_sent_when_configured(make_fake_application_services):
    from exec_server.servers.socket_protocol.dispatcher import SocketRequestDispatcher
    from exec_server.servers.tcp.tcp_server import TcpServer

    server = TcpServer("127.0.0.1", 0, SocketRequestDispatcher(make_fake_application_services(api_key="k")), 4096)
    await server.start_serving()
    try:
        client = TcpExecClient(*server.bound_address, api_key="k", timeout_seconds=10)
        assert (await asyncio.to_thread(client.execute, "1 + 1"))["result"] == "2"
    finally:
        await server.stop_serving()


# --- failure --------------------------------------------------------------------


async def test_invalid_job_raises_with_the_server_status(any_socket_client):
    with pytest.raises(ExecServerRequestError) as raised:
        await asyncio.to_thread(any_socket_client.execute_job, {"code": "1", "unknown": True})
    assert (raised.value.status, raised.value.error_type) == (400, "InvalidRequestMessageError")


async def test_busy_server_raises_503(any_socket_client, fake_access_queue):
    fake_access_queue.fail_with = QueueFullError("line is full")
    with pytest.raises(ExecServerRequestError, match="line is full") as raised:
        await asyncio.to_thread(any_socket_client.execute, "1")
    assert raised.value.status == 503


async def test_code_error_is_a_result_not_an_exception(any_socket_client):
    result = await asyncio.to_thread(any_socket_client.execute, "1 / 0")
    assert (result["status"], result["error"]["ename"]) == ("error", "ZeroDivisionError")
