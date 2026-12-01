"""Fixtures that yield every implementation of an interface, for the contract tests in this folder.

Adding an implementation = adding one ``pytest.param`` here; the contract tests stay unchanged.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from exec_server.adapters.clock.system_clock import SystemClock
from exec_server.adapters.queue.fifo_kernel_access_queue import FifoKernelAccessQueue
from exec_server.adapters.settings.environment_settings_source import EnvironmentVariablesSettingsSource
from exec_server.adapters.settings.json_file_settings_source import JsonFileSettingsSource
from exec_server.adapters.storage.local_disk_workspace_storage import LocalDiskWorkspaceStorage
from exec_server.domain.kernel_startup_plan import KernelStartupPlan
from exec_server.services.kernel_lifecycle_manager import KernelLifecycleManager
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_ipython_kernel import FakeIPythonKernel
from tests.fakes.fake_kernel_access_queue import FakeKernelAccessQueue
from tests.fakes.fake_kernel_restarter import FakeKernelRestarter
from tests.fakes.fake_settings_source import FakeSettingsSource
from tests.fakes.fake_workspace_file_storage import FakeWorkspaceFileStorage

KERNEL_IMPLEMENTATIONS = [
    pytest.param("fake", id="fake"),
    pytest.param("jupyter", id="jupyter", marks=pytest.mark.integration),
]


def build_kernel_for_contract(implementation: str, working_directory):
    if implementation == "fake":
        return FakeIPythonKernel()
    pytest.importorskip("jupyter_client", reason="jupyter_client not installed; real-kernel contract skipped")
    pytest.importorskip("ipykernel", reason="ipykernel not installed; real-kernel contract skipped")
    from exec_server.adapters.kernel.jupyter_ipython_kernel import JupyterIPythonKernel

    return JupyterIPythonKernel("python3", working_directory, startup_timeout_seconds=60, alive_check_seconds=0.2)


# --- KernelProcessController + KernelCodeRunner ---------------------------------


@pytest.fixture(params=KERNEL_IMPLEMENTATIONS)
async def any_kernel(request, tmp_path):
    """Every kernel implementation, started before and stopped after each test."""
    kernel = build_kernel_for_contract(request.param, tmp_path)
    await kernel.start_kernel()
    yield kernel
    # Teardown runs after the test finishes (even if an assertion fails)
    await kernel.stop_kernel()


@pytest.fixture(params=KERNEL_IMPLEMENTATIONS)
def any_unstarted_kernel(request, tmp_path):
    """Every kernel implementation, not started yet."""
    return build_kernel_for_contract(request.param, tmp_path)


# --- KernelAccessQueue ----------------------------------------------------------


@pytest.fixture(params=[pytest.param(FifoKernelAccessQueue, id="fifo"), pytest.param(FakeKernelAccessQueue, id="fake")])
def any_access_queue(request):
    """Every queue implementation, allowing 2 waiting requests for at most 0.3 s."""
    return request.param(maximum_waiting_requests=2, maximum_wait_seconds=0.3)


# --- KernelRestarter ------------------------------------------------------------


@pytest.fixture(params=["lifecycle_manager", "fake"])
async def any_kernel_restarter(request, clock, usage_statistics, tmp_path):
    """Every KernelRestarter, paired with the started fake kernel it controls: (restarter, kernel)."""
    kernel = FakeIPythonKernel()
    await kernel.start_kernel()
    if request.param == "lifecycle_manager":
        plan = KernelStartupPlan(workspace_directory=str(tmp_path), enable_autoreload=False)
        restarter = KernelLifecycleManager(kernel, FakeKernelAccessQueue(), clock, usage_statistics, plan)
    else:
        restarter = FakeKernelRestarter(kernel)
    yield restarter, kernel
    # Teardown runs after the test finishes
    await kernel.stop_kernel()


# --- WorkspaceFileStorage -------------------------------------------------------


@pytest.fixture(params=["local_disk", "fake"])
def any_file_storage(request, tmp_path):
    """Every WorkspaceFileStorage implementation, empty."""
    if request.param == "local_disk":
        workspace_root = tmp_path / "workspace"
        workspace_root.mkdir()
        return LocalDiskWorkspaceStorage(workspace_root)
    return FakeWorkspaceFileStorage()


# --- Clock ----------------------------------------------------------------------


@pytest.fixture(
    params=[
        pytest.param(SystemClock, id="system"),
        pytest.param(lambda: FakeClock(datetime(2026, 1, 1, tzinfo=UTC)), id="fake"),
    ]
)
def any_clock(request):
    """Every Clock implementation."""
    return request.param()


# --- SettingsSource -------------------------------------------------------------


@pytest.fixture(params=["json_file", "environment", "fake"])
def any_settings_source(request, tmp_path):
    """Every SettingsSource, each providing http_port=9000, kernel_autoreload=False, enabled_servers=("tcp",)."""
    if request.param == "json_file":
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"http_port": 9000, "kernel_autoreload": False, "enabled_servers": ["tcp"]}))
        return JsonFileSettingsSource(path)
    if request.param == "environment":
        environment = {"HTTP_PORT": "9000", "KERNEL_AUTORELOAD": "false", "ENABLED_SERVERS": "tcp", "UNRELATED": "x"}
        return EnvironmentVariablesSettingsSource(environment)
    return FakeSettingsSource({"http_port": 9000, "kernel_autoreload": False, "enabled_servers": ("tcp",)})


@pytest.fixture(params=["json_file", "environment", "fake"])
def any_invalid_settings_source(request, tmp_path):
    """Every SettingsSource, each set up with an http_port that is not an integer."""
    if request.param == "json_file":
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"http_port": "eighty"}))
        return JsonFileSettingsSource(path)
    if request.param == "environment":
        return EnvironmentVariablesSettingsSource({"HTTP_PORT": "eighty"})
    return FakeSettingsSource(error_message="'http_port' must be an integer")
