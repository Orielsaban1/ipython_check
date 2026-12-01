"""BackgroundServerThread: real TCP sockets, fake services (no real kernel)."""

import socket

import pytest

from exec_server.domain.errors import ServerBindError
from exec_server.servers.background_server_thread import BackgroundServerThread
from exec_server.servers.socket_protocol.dispatcher import SocketRequestDispatcher
from exec_server.servers.tcp.tcp_server import TcpServer

MESSAGE_LIMIT_BYTES = 1_000_000


@pytest.fixture
def make_background_thread(unstarted_fake_application_services):
    """Build a BackgroundServerThread around one TCP server on the given port; stopped after the test."""
    started = []

    def _build(port=0):
        dispatcher = SocketRequestDispatcher(unstarted_fake_application_services)
        server = TcpServer("127.0.0.1", port, dispatcher, MESSAGE_LIMIT_BYTES)
        background = BackgroundServerThread(unstarted_fake_application_services, [server])
        started.append(background)
        return background, server

    yield _build
    # Teardown runs after the test finishes (even if an assertion fails)
    for background in started:
        background.stop()


# --- success --------------------------------------------------------------------


def test_start_returns_once_the_server_listens(make_background_thread):
    background, server = make_background_thread()
    background.start()
    assert background.is_running and server.is_serving


def test_work_runs_on_the_server_loop_with_the_services(make_background_thread, unstarted_fake_application_services):
    background, _ = make_background_thread()
    background.start()

    async def read_settings(services):
        return services.settings

    assert background.run_on_server_loop(read_settings) is unstarted_fake_application_services.settings


def test_stop_closes_the_server_and_can_be_repeated(make_background_thread):
    background, server = make_background_thread()
    background.start()
    background.stop()
    background.stop()
    assert not background.is_running and not server.is_serving


def test_stop_before_start_does_nothing(make_background_thread):
    background, _ = make_background_thread()
    background.stop()
    assert not background.is_running


# --- failure --------------------------------------------------------------------


def test_port_in_use_raises_from_start(make_background_thread):
    with socket.create_server(("127.0.0.1", 0)) as blocker:
        background, _ = make_background_thread(port=blocker.getsockname()[1])
        with pytest.raises(ServerBindError):
            background.start()
    assert not background.is_running


def test_starting_twice_raises(make_background_thread):
    background, _ = make_background_thread()
    background.start()
    with pytest.raises(RuntimeError, match="already started"):
        background.start()
    assert background.is_running  # the first start is unaffected


def test_work_before_start_raises(make_background_thread):
    background, _ = make_background_thread()

    async def anything(services):
        return None

    with pytest.raises(RuntimeError, match="not running"):
        background.run_on_server_loop(anything)
