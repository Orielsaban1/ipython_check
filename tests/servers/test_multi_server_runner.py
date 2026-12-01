import asyncio

import pytest

from exec_server.domain.errors import KernelUnavailableError, ServerBindError
from exec_server.domain.server_kind import ServerKind
from exec_server.servers.multi_server_runner import MultiServerRunner
from tests.fakes.fake_socket_server import FakeSocketServer

pytestmark = pytest.mark.anyio


@pytest.fixture
def server_events():
    """A shared list every FakeSocketServer writes its open/close events to."""
    return []


async def run_until_shutdown_in_background(runner):
    shutdown_requested = asyncio.Event()
    task = asyncio.create_task(runner.run_until_shutdown(shutdown_requested))
    await asyncio.sleep(0.05)
    return shutdown_requested, task


# --- success --------------------------------------------------------------------


async def test_all_servers_start_after_the_kernel(fake_application_services, fake_kernel, server_events):
    await fake_kernel.stop_kernel()
    servers = [
        FakeSocketServer(ServerKind.HTTP, events=server_events),
        FakeSocketServer(ServerKind.TCP, events=server_events),
    ]
    shutdown_requested, task = await run_until_shutdown_in_background(
        MultiServerRunner(fake_application_services, servers)
    )
    assert await fake_kernel.is_kernel_alive()
    assert all(server.is_serving for server in servers)
    shutdown_requested.set()
    await asyncio.wait_for(task, 5)


async def test_shutdown_stops_servers_in_reverse_order_then_the_kernel(
    fake_application_services, fake_kernel, server_events
):
    servers = [FakeSocketServer(kind, events=server_events) for kind in ServerKind]
    shutdown_requested, task = await run_until_shutdown_in_background(
        MultiServerRunner(fake_application_services, servers)
    )
    shutdown_requested.set()
    await asyncio.wait_for(task, 5)
    assert server_events == ["http:open", "tcp:open", "udp:open", "udp:close", "tcp:close", "http:close"]
    assert not await fake_kernel.is_kernel_alive()


async def test_one_server_closing_by_itself_stops_everything(fake_application_services, server_events):
    servers = [
        FakeSocketServer(ServerKind.HTTP, events=server_events),
        FakeSocketServer(ServerKind.TCP, events=server_events),
    ]
    _, task = await run_until_shutdown_in_background(MultiServerRunner(fake_application_services, servers))
    servers[0].close_by_itself()
    await asyncio.wait_for(task, 5)
    assert not servers[1].is_serving


# --- failure --------------------------------------------------------------------


async def test_server_that_cannot_bind_stops_the_ones_already_started(
    fake_application_services, fake_kernel, server_events
):
    servers = [
        FakeSocketServer(ServerKind.HTTP, events=server_events),
        FakeSocketServer(ServerKind.TCP, fail_to_bind=True, events=server_events),
    ]
    with pytest.raises(ServerBindError, match="TCP server could not listen"):
        await MultiServerRunner(fake_application_services, servers).run_until_shutdown(asyncio.Event())
    assert server_events == ["http:open", "http:close"]
    assert not await fake_kernel.is_kernel_alive()


async def test_kernel_that_cannot_start_means_no_server_starts(fake_application_services, fake_kernel, server_events):
    await fake_kernel.stop_kernel()
    fake_kernel.fail_on_start = True
    servers = [FakeSocketServer(ServerKind.HTTP, events=server_events)]
    with pytest.raises(KernelUnavailableError):
        await MultiServerRunner(fake_application_services, servers).run_until_shutdown(asyncio.Event())
    assert server_events == []
