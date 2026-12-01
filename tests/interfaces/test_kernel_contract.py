"""The composite Kernel port: process control and running cells work together on one kernel."""

import pytest

from exec_server.domain.errors import KernelUnavailableError
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.kernel_cell import KernelCellRequest

pytestmark = pytest.mark.anyio


async def last_value(kernel, code):
    collector = ExecutionOutputCollector(1000)
    await kernel.run_cell(KernelCellRequest(code, 10), collector)
    return collector.last_expression_value


async def test_a_started_kernel_runs_cells_and_a_restart_gives_a_clean_one(any_unstarted_kernel):
    await any_unstarted_kernel.start_kernel()
    try:
        assert await last_value(any_unstarted_kernel, "x = 41\nx + 1") == "42"
        await any_unstarted_kernel.restart_kernel()
        assert await last_value(any_unstarted_kernel, "'x' in globals()") == "False"
    finally:
        await any_unstarted_kernel.stop_kernel()


async def test_a_stopped_kernel_runs_no_cells(any_kernel):
    await any_kernel.stop_kernel()
    with pytest.raises(KernelUnavailableError, match="not running"):
        await any_kernel.run_cell(KernelCellRequest("1", 5), ExecutionOutputCollector(100))
    assert not await any_kernel.is_kernel_alive()
