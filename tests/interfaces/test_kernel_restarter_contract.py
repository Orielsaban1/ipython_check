import pytest

from exec_server.domain.errors import KernelDiedError
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.kernel_cell import KernelCellRequest

pytestmark = pytest.mark.anyio


async def test_restart_leaves_the_kernel_alive_and_empty(any_kernel_restarter):
    restarter, kernel = any_kernel_restarter
    await kernel.run_cell(KernelCellRequest("old = 1", 5), ExecutionOutputCollector(100))

    await restarter.restart_kernel_after_failure("test")

    collector = ExecutionOutputCollector(1000)
    reply = await kernel.run_cell(KernelCellRequest("old", 5), collector)
    assert await kernel.is_kernel_alive()
    assert not reply.succeeded and collector.error.exception_name == "NameError"


async def test_restart_brings_a_dead_kernel_back(any_kernel_restarter):
    restarter, kernel = any_kernel_restarter
    kernel.die_on_next_cell = True
    with pytest.raises(KernelDiedError, match="died"):
        await kernel.run_cell(KernelCellRequest("1", 5), ExecutionOutputCollector(100))

    await restarter.restart_kernel_after_failure("kernel died")
    assert await kernel.is_kernel_alive()
