import pytest

from exec_server.domain.errors import KernelUnavailableError
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.kernel_cell import KernelCellRequest

pytestmark = pytest.mark.anyio


async def test_started_kernel_is_alive(any_kernel):
    assert await any_kernel.is_kernel_alive()


async def test_unstarted_kernel_is_not_alive(any_unstarted_kernel):
    assert not await any_unstarted_kernel.is_kernel_alive()


async def test_stopped_kernel_is_not_alive(any_kernel):
    await any_kernel.stop_kernel()
    assert not await any_kernel.is_kernel_alive()


async def test_stopping_twice_is_harmless(any_kernel):
    await any_kernel.stop_kernel()
    await any_kernel.stop_kernel()
    assert not await any_kernel.is_kernel_alive()


async def test_restart_keeps_the_kernel_alive_and_clears_variables(any_kernel):
    await any_kernel.run_cell(KernelCellRequest("before = 1", 10), ExecutionOutputCollector(1000))
    await any_kernel.restart_kernel()

    collector = ExecutionOutputCollector(1000)
    reply = await any_kernel.run_cell(KernelCellRequest("before", 10), collector)
    assert await any_kernel.is_kernel_alive()
    assert not reply.succeeded and collector.error.exception_name == "NameError"


async def test_interrupt_when_idle_is_harmless(any_kernel):
    await any_kernel.interrupt_kernel()
    reply = await any_kernel.run_cell(KernelCellRequest("1 + 1", 10), ExecutionOutputCollector(1000))
    assert reply.succeeded


async def test_interrupt_before_start_raises(any_unstarted_kernel):
    with pytest.raises(KernelUnavailableError, match="not running"):
        await any_unstarted_kernel.interrupt_kernel()
    assert not await any_unstarted_kernel.is_kernel_alive()


async def test_restart_before_start_raises(any_unstarted_kernel):
    with pytest.raises(KernelUnavailableError, match="not running"):
        await any_unstarted_kernel.restart_kernel()
    assert not await any_unstarted_kernel.is_kernel_alive()
