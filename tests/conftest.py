"""Fixtures shared by the whole test suite. Folder-specific fixtures live in that folder's conftest.py."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from exec_server.domain.code_execution_job import CodeExecutionJob
from exec_server.domain.errors import QueueFullError
from exec_server.domain.execution_limits import ExecutionLimits
from exec_server.domain.kernel_startup_plan import KernelStartupPlan
from exec_server.domain.kernel_usage_statistics import KernelUsageStatistics
from exec_server.servers.socket_protocol.dispatcher import SocketRequestDispatcher
from exec_server.servers.tcp.tcp_server import TcpServer
from exec_server.servers.udp.udp_server import UdpServer
from exec_server.services.application_services import ApplicationServices
from exec_server.services.kernel_code_executor import KernelCodeExecutor
from exec_server.services.kernel_lifecycle_manager import KernelLifecycleManager
from exec_server.services.workspace_file_manager import WorkspaceFileManager
from exec_server.settings import Settings
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_ipython_kernel import FakeIPythonKernel
from tests.fakes.fake_kernel_access_queue import FakeKernelAccessQueue
from tests.fakes.fake_kernel_restarter import FakeKernelRestarter
from tests.fakes.fake_settings_source import FakeSettingsSource
from tests.fakes.fake_workspace_file_storage import FakeWorkspaceFileStorage

# --- Async ----------------------------------------------------------------------


@pytest.fixture
def anyio_backend():
    """Run async tests (marked anyio) on asyncio."""
    return "asyncio"


# --- Time -----------------------------------------------------------------------


@pytest.fixture
def fixed_now():
    """A fixed point in time used by every test that needs 'now'."""
    return datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
def clock(fixed_now):
    """A clock that stays at fixed_now until a test advances it."""
    return FakeClock(fixed_now)


# --- Test data builders ---------------------------------------------------------


@pytest.fixture
def make_job():
    """Build a CodeExecutionJob with sensible defaults; override any field by keyword."""

    def _make_job(**overrides):
        return CodeExecutionJob(**({"code": "1 + 1"} | overrides))

    return _make_job


@pytest.fixture
def make_settings(tmp_path):
    """Build Settings for tests (workspace in tmp_path, any port); override any field by keyword."""

    def _make_settings(**overrides):
        defaults = {"workspace_dir": tmp_path / "workspace", "http_port": 0, "tcp_port": 0, "udp_port": 0}
        return Settings(**(defaults | overrides))

    return _make_settings


@pytest.fixture
def execution_limits():
    """Small, fast execution limits for tests."""
    return ExecutionLimits(
        default_timeout_seconds=5.0,
        maximum_timeout_seconds=10.0,
        interrupt_grace_seconds=1.0,
        maximum_output_characters=1000,
        maximum_code_characters=1000,
    )


@pytest.fixture
def usage_statistics():
    """Fresh kernel counters."""
    return KernelUsageStatistics()


@pytest.fixture
def make_settings_source():
    """Build a FakeSettingsSource from values (or an error message)."""
    return FakeSettingsSource


# --- Fakes (one per interface) --------------------------------------------------


@pytest.fixture
async def fake_kernel():
    """A started in-process kernel (KernelProcessController + KernelCodeRunner)."""
    kernel = FakeIPythonKernel()
    await kernel.start_kernel()
    yield kernel
    # Teardown runs after the test finishes (even if an assertion fails)
    await kernel.stop_kernel()


@pytest.fixture
def failing_kernel():
    """A kernel that raises KernelUnavailableError when started."""
    return FakeIPythonKernel(fail_on_start=True)


@pytest.fixture
def fake_access_queue():
    """An empty first-come-first-served line."""
    return FakeKernelAccessQueue()


@pytest.fixture
def failing_access_queue():
    """A line that is always full (raises QueueFullError)."""
    queue = FakeKernelAccessQueue()
    queue.fail_with = QueueFullError("simulated: the line is full")
    return queue


@pytest.fixture
def fake_kernel_restarter(fake_kernel):
    """A restarter that restarts fake_kernel and records the reasons."""
    return FakeKernelRestarter(fake_kernel)


@pytest.fixture
def fake_file_storage():
    """Empty in-memory workspace storage."""
    return FakeWorkspaceFileStorage()


@pytest.fixture
def failing_file_storage():
    """Storage that raises WorkspaceUnavailableError for every call."""
    return FakeWorkspaceFileStorage(unavailable=True)


# --- Whole application wired with fakes ----------------------------------------


@pytest.fixture
def make_fake_application_services(
    fake_kernel, fake_access_queue, fake_file_storage, clock, usage_statistics, make_settings
):
    """Build ApplicationServices around the fakes; pass Settings overrides by keyword."""

    def _build(**setting_overrides):
        settings = make_settings(**setting_overrides)
        return wire_fake_services(settings, fake_kernel, fake_access_queue, fake_file_storage, clock, usage_statistics)

    return _build


@pytest.fixture
def fake_application_services(make_fake_application_services):
    """ApplicationServices wired with fakes and default test settings (no API key)."""
    return make_fake_application_services()


@pytest.fixture
def unstarted_fake_application_services(make_settings, clock, usage_statistics):
    """ApplicationServices on fakes whose kernel is NOT started yet - for servers that start it in their own thread."""
    return wire_fake_services(
        make_settings(),
        FakeIPythonKernel(),
        FakeKernelAccessQueue(),
        FakeWorkspaceFileStorage(),
        clock,
        usage_statistics,
    )


def wire_fake_services(settings, kernel, access_queue, file_storage, clock, usage_statistics):
    """The same wiring as container.build_application_services, around fakes."""
    plan = KernelStartupPlan(workspace_directory="/workspace", enable_autoreload=False)
    manager = KernelLifecycleManager(kernel, access_queue, clock, usage_statistics, plan)
    limits = settings.build_execution_limits()
    executor = KernelCodeExecutor(kernel, access_queue, manager, clock, usage_statistics, limits)
    files = WorkspaceFileManager(file_storage, settings.maximum_upload_bytes)
    return ApplicationServices(settings, executor, manager, files)


# --- Running socket servers (services are fakes) --------------------------------

TEST_TCP_MESSAGE_LIMIT_BYTES = 64 * 1024


@pytest.fixture
def request_dispatcher(fake_application_services):
    """A JSON request dispatcher over services wired with fakes (no API key)."""
    return SocketRequestDispatcher(fake_application_services)


@pytest.fixture
def protected_request_dispatcher(make_fake_application_services):
    """A JSON request dispatcher whose settings require api_key="secret"."""
    return SocketRequestDispatcher(make_fake_application_services(api_key="secret"))


@pytest.fixture
async def running_tcp_server(request_dispatcher):
    """A TcpServer on a free localhost port, stopped after the test."""
    server = TcpServer("127.0.0.1", 0, request_dispatcher, TEST_TCP_MESSAGE_LIMIT_BYTES)
    await server.start_serving()
    yield server
    # Teardown runs after the test finishes
    await server.stop_serving()


@pytest.fixture
async def running_udp_server(request_dispatcher):
    """A UdpServer on a free localhost port, stopped after the test."""
    server = UdpServer("127.0.0.1", 0, request_dispatcher)
    await server.start_serving()
    yield server
    # Teardown runs after the test finishes
    await server.stop_serving()


# --- Pytest configuration -------------------------------------------------------


def pytest_collection_modifyitems(config, items):
    """Mark every test under tests/integration/ as integration automatically."""
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(pytest.mark.integration)
