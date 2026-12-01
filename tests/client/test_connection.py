import asyncio
import socket

import pytest

from exec_client import HttpExecClient, TcpExecClient, UdpExecClient, connect
from exec_client.constants import DEFAULT_HOST, DEFAULT_TIMEOUT_SECONDS

# --- success --------------------------------------------------------------------


def test_connection_keeps_its_name_and_own_parameters():
    worker = connect("my_worker", transport="tcp", parameters={"host": "10.0.0.1", "port": 9001, "api_key": "k"})
    assert worker.name == "my_worker"
    assert isinstance(worker.client, TcpExecClient)
    assert (worker.client.host, worker.client.port, worker.client.api_key) == ("10.0.0.1", 9001, "k")


def test_two_connections_do_not_share_parameters():
    first = connect("first", transport="tcp", parameters={"port": 9001})
    second = connect("second", transport="tcp", parameters={"port": 9002, "timeout_seconds": 5})
    assert (first.client.port, first.client.timeout_seconds) == (9001, DEFAULT_TIMEOUT_SECONDS)
    assert (second.client.port, second.client.timeout_seconds) == (9002, 5)


@pytest.mark.parametrize(
    ("transport", "client_class", "default_port"),
    [("http", HttpExecClient, 8000), ("tcp", TcpExecClient, 8001), ("UDP", UdpExecClient, 8002)],
)
def test_missing_parameters_use_the_transport_defaults(transport, client_class, default_port):
    connection = connect("defaults", transport=transport)
    assert isinstance(connection.client, client_class)
    assert (connection.client.host, connection.client.port) == (DEFAULT_HOST, default_port)


def test_repr_names_the_connection():
    assert repr(connect("w", parameters={"port": 9001})) == (
        "ExecConnection(name='w', transport='tcp', host='127.0.0.1', port=9001)"
    )


@pytest.mark.anyio
@pytest.mark.integration
async def test_send_command_runs_code_over_tcp(running_tcp_server):
    host, port = running_tcp_server.bound_address
    worker = connect("my_worker", transport="tcp", parameters={"host": host, "port": port, "timeout_seconds": 10})
    result = await asyncio.to_thread(worker.send_command, "10 + 20")
    assert result["status"] == "ok"
    assert result["result"] == "30"


# --- failure --------------------------------------------------------------------


def test_unknown_parameter_raises():
    with pytest.raises(ValueError, match="hots"):
        connect("w", parameters={"hots": "127.0.0.1"})


def test_unknown_transport_raises():
    with pytest.raises(ValueError, match="smtp"):
        connect("w", transport="smtp")


@pytest.mark.parametrize("name", ["", "   "])
def test_empty_name_raises(name):
    with pytest.raises(ValueError, match="name"):
        connect(name)


def test_send_command_to_a_server_that_is_not_there_raises():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
    worker = connect("w", parameters={"port": free_port, "timeout_seconds": 2})
    with pytest.raises(ConnectionRefusedError):
        worker.send_command("1")
