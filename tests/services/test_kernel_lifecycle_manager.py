import pytest

from exec_server.domain.errors import KernelUnavailableError
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.kernel_cell import KernelCellRequest
from exec_server.domain.kernel_startup_plan import KernelStartupPlan
from exec_server.services.kernel_lifecycle_manager import KernelLifecycleManager

pytestmark = pytest.mark.anyio


async def value_of(kernel, expression):
    collector = ExecutionOutputCollector(1000)
    await kernel.run_cell(KernelCellRequest(expression, 5), collector)
    return collector.last_expression_value, collector.error


# --- success --------------------------------------------------------------------


async def test_start_runs_the_startup_code_silently(kernel_lifecycle_manager, fake_kernel, usage_statistics, fixed_now):
    await kernel_lifecycle_manager.start_kernel()
    assert fake_kernel.received_cells[-1].silent
    assert "_sys.path.insert" in fake_kernel.received_cells[-1].code
    assert (usage_statistics.started_at, usage_statistics.startup_error) == (fixed_now, None)


async def test_preloaded_module_is_ready_for_every_request(fake_kernel, fake_access_queue, clock, usage_statistics):
    plan = KernelStartupPlan("/workspace", enable_autoreload=False, preloaded_module_names=("json",))
    manager = KernelLifecycleManager(fake_kernel, fake_access_queue, clock, usage_statistics, plan)
    await manager.start_kernel()
    value, error = await value_of(fake_kernel, "json.dumps([1])")
    assert (value, error) == ("'[1]'", None)


async def test_restart_clears_variables_and_counts(kernel_lifecycle_manager, fake_kernel, usage_statistics):
    await value_of(fake_kernel, "old = 1")
    await kernel_lifecycle_manager.restart_kernel_after_failure("test")
    _, error = await value_of(fake_kernel, "old")
    assert error.exception_name == "NameError"
    assert usage_statistics.total_restarts == 1


async def test_restart_when_idle_takes_a_turn_on_the_queue(kernel_lifecycle_manager, fake_access_queue, fake_kernel):
    await kernel_lifecycle_manager.restart_kernel_when_idle()
    assert fake_access_queue.turns_granted == 1
    assert fake_kernel.restart_count == 1


async def test_interrupt_is_forwarded_to_the_kernel(kernel_lifecycle_manager, fake_kernel):
    await kernel_lifecycle_manager.interrupt_running_code()
    assert fake_kernel.interrupt_count == 1


async def test_status_reports_the_kernel_and_the_queue(kernel_lifecycle_manager, usage_statistics, fixed_now):
    await kernel_lifecycle_manager.start_kernel()
    usage_statistics.record_execution_finished()
    report = await kernel_lifecycle_manager.get_kernel_status()
    assert (report.is_alive, report.is_busy, report.waiting_request_count) == (True, False, 0)
    assert (report.started_at, report.total_executions, report.total_restarts) == (fixed_now, 1, 0)


async def test_stop_marks_the_kernel_stopped(kernel_lifecycle_manager, fake_kernel, usage_statistics):
    await kernel_lifecycle_manager.start_kernel()
    await kernel_lifecycle_manager.stop_kernel()
    assert not await fake_kernel.is_kernel_alive()
    assert usage_statistics.started_at is None


# --- failure --------------------------------------------------------------------


async def test_failing_startup_code_is_reported_but_the_kernel_runs(
    fake_kernel, fake_access_queue, clock, usage_statistics
):
    plan = KernelStartupPlan("/workspace", enable_autoreload=False, preloaded_module_names=("no_such_library_xyz",))
    manager = KernelLifecycleManager(fake_kernel, fake_access_queue, clock, usage_statistics, plan)
    await manager.start_kernel()
    report = await manager.get_kernel_status()
    assert report.is_alive
    assert "ModuleNotFoundError" in report.startup_error and "no_such_library_xyz" in report.startup_error


async def test_kernel_that_cannot_start_raises(
    failing_kernel, fake_access_queue, clock, usage_statistics, startup_plan
):
    manager = KernelLifecycleManager(failing_kernel, fake_access_queue, clock, usage_statistics, startup_plan)
    with pytest.raises(KernelUnavailableError, match="cannot start"):
        await manager.start_kernel()
    assert usage_statistics.started_at is None


async def test_kernel_that_cannot_restart_raises(kernel_lifecycle_manager, fake_kernel, usage_statistics):
    fake_kernel.fail_on_restart = True
    with pytest.raises(KernelUnavailableError, match="cannot restart"):
        await kernel_lifecycle_manager.restart_kernel_after_failure("test")
    assert usage_statistics.total_restarts == 0
