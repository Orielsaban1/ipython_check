"""Services wired with fakes from the main conftest. Used only by tests in tests/services/."""

from __future__ import annotations

import pytest

from exec_server.domain.kernel_startup_plan import KernelStartupPlan
from exec_server.services.kernel_code_executor import KernelCodeExecutor
from exec_server.services.kernel_lifecycle_manager import KernelLifecycleManager
from exec_server.services.workspace_file_manager import WorkspaceFileManager

FAKE_LIBRARY_SOURCE = '''
import time as _time

class library:
    """Stands in for the user's own library, loaded once in the kernel."""
    calls = []

    @classmethod
    def run(cls, seconds):
        cls.calls.append("run started")
        _time.sleep(seconds)
        cls.calls.append("run finished")
        return "ran"

    @classmethod
    def add(cls, item):
        cls.calls.append(f"add {item}")
        return len(cls.calls)
'''


@pytest.fixture
def startup_plan():
    """A startup plan with no autoreload and no extra code."""
    return KernelStartupPlan(workspace_directory="/workspace", enable_autoreload=False, timeout_seconds=5)


@pytest.fixture
def kernel_code_executor(
    fake_kernel, fake_access_queue, fake_kernel_restarter, clock, usage_statistics, execution_limits
):
    """KernelCodeExecutor wired entirely with fakes."""
    return KernelCodeExecutor(
        fake_kernel, fake_access_queue, fake_kernel_restarter, clock, usage_statistics, execution_limits
    )


@pytest.fixture
async def kernel_with_fake_library(kernel_code_executor, make_job):
    """kernel_code_executor whose kernel already has the user's ``library`` loaded."""
    await kernel_code_executor.run_code_on_kernel(make_job(code=FAKE_LIBRARY_SOURCE), "load-library")
    return kernel_code_executor


@pytest.fixture
def kernel_lifecycle_manager(fake_kernel, fake_access_queue, clock, usage_statistics, startup_plan):
    """KernelLifecycleManager over the (already started) fake kernel."""
    return KernelLifecycleManager(fake_kernel, fake_access_queue, clock, usage_statistics, startup_plan)


@pytest.fixture
def workspace_file_manager(fake_file_storage):
    """WorkspaceFileManager over in-memory storage with a 10-byte upload limit."""
    return WorkspaceFileManager(fake_file_storage, maximum_upload_bytes=10)
