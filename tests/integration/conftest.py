"""The real program: real IPython kernel, real HTTP + TCP + UDP servers, wired by the real container.

Used only by tests in tests/integration/. Skipped when jupyter_client, ipykernel,
FastAPI or uvicorn is not installed (run them in Docker: see the README).
"""

from __future__ import annotations

import time

import pytest

for _module_name in ("jupyter_client", "ipykernel", "fastapi", "uvicorn"):
    pytest.importorskip(_module_name, reason=f"{_module_name} not installed; integration tests need the real stack")

from exec_client import HttpExecClient, TcpExecClient, UdpExecClient  # noqa: E402
from exec_server.domain.server_kind import ServerKind  # noqa: E402
from exec_server.settings import Settings  # noqa: E402
from tests.integration.live_exec_server import LiveExecServer  # noqa: E402


@pytest.fixture(scope="session")
def integration_settings(tmp_path_factory):
    """Settings for the live server: all three servers on free ports, a temp workspace, small limits."""
    return Settings(
        enabled_servers=tuple(ServerKind),
        http_port=0,
        tcp_port=0,
        udp_port=0,
        workspace_dir=tmp_path_factory.mktemp("workspace"),
        exec_timeout_default=20,
        exec_timeout_max=60,
        interrupt_grace=5,
        max_upload_mb=1,
        log_level="warning",
    )


@pytest.fixture(scope="session")
def live_exec_server(integration_settings):
    """The real server, started once for the whole integration run."""
    server = LiveExecServer(integration_settings).start()
    yield server
    # Teardown runs once after all integration tests finish
    server.stop()


@pytest.fixture
def http_client(live_exec_server):
    """A client for the live HTTP server."""
    return HttpExecClient("127.0.0.1", live_exec_server.port_of(ServerKind.HTTP), timeout_seconds=90)


@pytest.fixture
def tcp_client(live_exec_server):
    """A client for the live TCP server."""
    return TcpExecClient("127.0.0.1", live_exec_server.port_of(ServerKind.TCP), timeout_seconds=90)


@pytest.fixture
def udp_client(live_exec_server):
    """A client for the live UDP server."""
    return UdpExecClient("127.0.0.1", live_exec_server.port_of(ServerKind.UDP), timeout_seconds=90)


@pytest.fixture(params=list(ServerKind))
def any_live_client(request):
    """A client for each of the three live servers - they all share one kernel."""
    return request.getfixturevalue(f"{request.param}_client")


@pytest.fixture
def unique_name(request):
    """A variable name unique to this test, so tests sharing the kernel never collide."""
    return "v_" + "".join(c if c.isalnum() else "_" for c in request.node.name) + f"_{time.monotonic_ns()}"


@pytest.fixture
def start_live_exec_server():
    """Start an extra real server with given Settings; every one started is stopped after the test."""
    started: list[LiveExecServer] = []

    def _start(settings: Settings) -> LiveExecServer:
        server = LiveExecServer(settings)
        started.append(server)
        return server.start()

    yield _start
    # Teardown runs after the test finishes
    for server in started:
        server.stop()


@pytest.fixture
def run_server_until_it_fails():
    """Run the real program with given Settings; return the error its startup failed with."""

    def _run(settings: Settings) -> BaseException | None:
        server = LiveExecServer(settings)
        error = server.start_and_return_startup_error()
        server.stop()
        return error

    return _run
