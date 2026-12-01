"""exec_server.serve - the programmatic entry point, run around services wired with fakes."""

import asyncio
import json

import pytest

from exec_server.domain.errors import ServerBindError
from exec_server.domain.server_kind import ServerKind
from exec_server.runtime import serve

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


async def ask_tcp_server(host, port, message):
    reader, writer = await asyncio.open_connection(host, port)
    writer.write(json.dumps(message).encode() + b"\n")
    await writer.drain()
    reply = json.loads(await reader.readline())
    writer.close()
    return reply


async def wait_for_port(port_holder):
    for _ in range(200):
        if port_holder:
            return port_holder[0]
        await asyncio.sleep(0.01)
    raise AssertionError("the server did not start")


async def test_serve_runs_until_shutdown_is_requested(make_fake_application_services, monkeypatch, fake_kernel):
    services = make_fake_application_services(enabled_servers=(ServerKind.TCP,))
    bound_ports: list[int] = []
    original_start = __import__("exec_server.servers.tcp.tcp_server", fromlist=["x"]).TcpServer.start_serving

    async def start_and_remember_port(server):
        await original_start(server)
        bound_ports.append(server.bound_address[1])

    monkeypatch.setattr("exec_server.servers.tcp.tcp_server.TcpServer.start_serving", start_and_remember_port)
    shutdown_requested = asyncio.Event()
    serving = asyncio.create_task(serve(services.settings, shutdown_requested, application_services=services))

    port = await wait_for_port(bound_ports)
    reply = await ask_tcp_server("127.0.0.1", port, {"code": "6 * 7"})
    shutdown_requested.set()
    await asyncio.wait_for(serving, 5)

    assert reply["result"]["result"] == "42"
    assert not await fake_kernel.is_kernel_alive()  # the kernel was stopped on shutdown


async def test_serve_on_a_busy_port_raises(make_fake_application_services):
    blocker = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
    busy_port = blocker.sockets[0].getsockname()[1]
    try:
        services = make_fake_application_services(enabled_servers=(ServerKind.TCP,), tcp_port=busy_port)
        with pytest.raises(ServerBindError, match="TCP server could not listen"):
            await serve(services.settings, asyncio.Event(), application_services=services)
    finally:
        blocker.close()
