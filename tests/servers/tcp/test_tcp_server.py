"""TcpServer over a real localhost socket (services are fakes)."""

import asyncio
import json

import pytest

from exec_server.domain.errors import ServerBindError
from exec_server.servers.tcp.constants import MESSAGE_DELIMITER
from exec_server.servers.tcp.tcp_server import TcpServer

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


@pytest.fixture
def send_tcp_lines():
    """Send JSON messages (or raw bytes) over one TCP connection; return the decoded replies."""

    async def _send(server, *messages, timeout_seconds=5.0):
        host, port = server.bound_address
        reader, writer = await asyncio.open_connection(host, port)
        try:
            for message in messages:
                raw = message if isinstance(message, bytes) else json.dumps(message).encode()
                writer.write(raw + MESSAGE_DELIMITER)
            await writer.drain()
            return [json.loads(await asyncio.wait_for(reader.readline(), timeout_seconds)) for _ in messages]
        finally:
            writer.close()

    return _send


# --- success --------------------------------------------------------------------


async def test_server_listens_on_a_free_port(running_tcp_server):
    assert running_tcp_server.server_kind == "tcp"
    assert running_tcp_server.bound_address[1] > 0


async def test_one_line_request_gets_one_line_reply(running_tcp_server, send_tcp_lines):
    [reply] = await send_tcp_lines(running_tcp_server, {"code": "6 * 7"})
    assert reply["ok"] and reply["result"]["result"] == "42"


async def test_many_requests_on_one_connection_are_answered_in_order(running_tcp_server, send_tcp_lines):
    replies = await send_tcp_lines(running_tcp_server, {"code": "log = ['run']"}, {"code": "log.append('add'); log"})
    assert replies[1]["result"]["result"] == "['run', 'add']"


async def test_many_clients_at_once_share_one_kernel(running_tcp_server, send_tcp_lines):
    clients = [send_tcp_lines(running_tcp_server, {"code": f"tcp_{n} = {n}\nprint({n})"}) for n in range(10)]
    replies = [reply for [reply] in await asyncio.gather(*clients)]
    assert [reply["result"]["stdout"] for reply in replies] == [f"{n}\n" for n in range(10)]
    [check] = await send_tcp_lines(running_tcp_server, {"code": "tcp_9"})
    assert check["result"]["result"] == "9"


async def test_blank_lines_are_ignored(running_tcp_server):
    reader, writer = await asyncio.open_connection(*running_tcp_server.bound_address)
    writer.write(b"\n\n" + json.dumps({"command": "ping"}).encode() + b"\n")
    await writer.drain()
    reply = json.loads(await asyncio.wait_for(reader.readline(), 5))
    writer.close()
    assert reply["result"] == {"message": "pong"}


async def test_stopping_disconnects_clients(running_tcp_server):
    reader, writer = await asyncio.open_connection(*running_tcp_server.bound_address)
    await asyncio.sleep(0.05)
    assert running_tcp_server.connected_client_count == 1
    await running_tcp_server.stop_serving()
    assert await asyncio.wait_for(reader.read(), 5) == b""
    writer.close()


# --- failure --------------------------------------------------------------------


async def test_bad_json_line_gets_an_error_reply_and_the_connection_stays_open(running_tcp_server, send_tcp_lines):
    replies = await send_tcp_lines(running_tcp_server, b"{broken", {"command": "ping"})
    assert replies[0]["error"]["type"] == "InvalidRequestMessageError"
    assert replies[1]["ok"] is True


async def test_too_long_line_gets_an_error_and_the_connection_closes(request_dispatcher):
    server = TcpServer("127.0.0.1", 0, request_dispatcher, maximum_message_bytes=100)
    await server.start_serving()
    try:
        reader, writer = await asyncio.open_connection(*server.bound_address)
        writer.write(b'{"code": "' + b"x" * 500 + b'"}\n')
        await writer.drain()
        reply = json.loads(await asyncio.wait_for(reader.readline(), 5))
        assert "larger than 100 bytes" in reply["error"]["message"]
        assert await asyncio.wait_for(reader.read(), 5) == b""
        writer.close()
    finally:
        await server.stop_serving()


async def test_port_already_in_use_raises(running_tcp_server, request_dispatcher):
    _, busy_port = running_tcp_server.bound_address
    second_server = TcpServer("127.0.0.1", busy_port, request_dispatcher, maximum_message_bytes=1024)
    with pytest.raises(ServerBindError, match="TCP server could not listen"):
        await second_server.start_serving()
    assert not second_server.is_serving
