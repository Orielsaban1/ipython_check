"""The lifecycle every server inherits from the SocketServer parent class."""

import asyncio

import pytest

from exec_server.domain.errors import ServerBindError
from exec_server.domain.server_kind import ServerKind
from exec_server.servers.socket_server import SocketServer
from tests.fakes.fake_socket_server import FAKE_BOUND_PORT, FakeSocketServer

pytestmark = pytest.mark.anyio


# --- success --------------------------------------------------------------------


async def test_new_server_is_not_serving():
    server = FakeSocketServer()
    assert (server.is_serving, server.bound_address) == (False, None)


async def test_started_server_reports_its_bound_address():
    server = FakeSocketServer()
    await server.start_serving()
    assert server.is_serving
    assert server.bound_address == ("127.0.0.1", FAKE_BOUND_PORT)


async def test_starting_twice_opens_the_socket_once():
    server = FakeSocketServer(ServerKind.TCP)
    await server.start_serving()
    await server.start_serving()
    assert server.events == ["tcp:open"]


async def test_stopping_closes_the_socket_and_wakes_waiters():
    server = FakeSocketServer(ServerKind.TCP)
    await server.start_serving()
    waiter = asyncio.create_task(server.wait_until_closed())
    await server.stop_serving()
    await asyncio.wait_for(waiter, 1)
    assert server.events == ["tcp:open", "tcp:close"]
    assert not server.is_serving


async def test_stopping_twice_is_harmless():
    server = FakeSocketServer(ServerKind.UDP)
    await server.start_serving()
    await server.stop_serving()
    await server.stop_serving()
    assert server.events == ["udp:open", "udp:close"]


async def test_server_closing_by_itself_wakes_waiters():
    server = FakeSocketServer()
    await server.start_serving()
    waiter = asyncio.create_task(server.wait_until_closed())
    server.close_by_itself()
    await asyncio.wait_for(waiter, 1)
    assert not server.is_serving


async def test_server_can_be_started_again_after_stopping():
    server = FakeSocketServer()
    await server.start_serving()
    await server.stop_serving()
    await server.start_serving()
    assert server.is_serving


# --- failure --------------------------------------------------------------------


async def test_bind_failure_raises_server_bind_error():
    server = FakeSocketServer(ServerKind.TCP, fail_to_bind=True)
    with pytest.raises(ServerBindError, match=r"TCP server could not listen on 127\.0\.0\.1:0: simulated"):
        await server.start_serving()
    assert not server.is_serving


def test_child_without_the_abstract_members_cannot_be_created():
    class IncompleteServer(SocketServer):
        pass

    with pytest.raises(TypeError, match="abstract"):
        IncompleteServer("127.0.0.1", 0)  # type: ignore[abstract]
