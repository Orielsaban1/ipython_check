import asyncio

import pytest

from exec_server.domain.errors import InvalidJobError, QueueFullError
from exec_server.domain.execution_result import ExecutionStatus
from exec_server.services.kernel_code_executor import KernelCodeExecutor

pytestmark = pytest.mark.anyio


# --- success --------------------------------------------------------------------


async def test_job_returns_stdout_and_result(kernel_code_executor, make_job):
    result = await kernel_code_executor.run_code_on_kernel(make_job(code="print('hi')\n6 * 7"), "r1")
    assert (result.status, result.stdout_text, result.last_expression_value) == (ExecutionStatus.OK, "hi\n", "42")
    assert result.request_id == "r1"


async def test_variables_go_in_and_come_back(kernel_code_executor, make_job):
    job = make_job(
        code="total = sum(numbers) * k",
        injected_variables={"numbers": [1, 2, 3], "k": 2},
        returned_variable_names=("total",),
    )
    result = await kernel_code_executor.run_code_on_kernel(job, "r1")
    assert (result.returned_variables, result.returned_variable_errors) == ({"total": 12}, {})


async def test_variables_are_injected_in_a_silent_cell(kernel_code_executor, make_job, fake_kernel):
    await kernel_code_executor.run_code_on_kernel(make_job(code="x", injected_variables={"x": 1}), "r1")
    assert [cell.silent for cell in fake_kernel.received_cells] == [True, False]


async def test_missing_returned_variable_is_reported(kernel_code_executor, make_job):
    result = await kernel_code_executor.run_code_on_kernel(
        make_job(code="a = 1", returned_variable_names=("a", "nope")), "r1"
    )
    assert result.returned_variables == {"a": 1}
    assert "NameError" in result.returned_variable_errors["nope"]


async def test_state_is_shared_between_jobs(kernel_code_executor, make_job):
    await kernel_code_executor.run_code_on_kernel(make_job(code="shared = 'yes'"), "r1")
    result = await kernel_code_executor.run_code_on_kernel(make_job(code="shared"), "r2")
    assert result.last_expression_value == "'yes'"


async def test_each_job_counts_as_one_execution(kernel_code_executor, make_job, usage_statistics):
    await kernel_code_executor.run_code_on_kernel(make_job(), "r1")
    await kernel_code_executor.run_code_on_kernel(make_job(code="1/0"), "r2")
    assert usage_statistics.total_executions == 2


async def test_timing_comes_from_the_clock(kernel_code_executor, make_job):
    result = await kernel_code_executor.run_code_on_kernel(make_job(), "r1")
    assert (result.timing.queued_milliseconds, result.timing.run_milliseconds) == (0, 0)  # the fake clock stays still


async def test_job_takes_one_turn_on_the_queue(kernel_code_executor, make_job, fake_access_queue):
    await kernel_code_executor.run_code_on_kernel(make_job(), "r1")
    assert fake_access_queue.turns_granted == 1


async def test_concurrent_jobs_each_get_only_their_own_output(kernel_code_executor, make_job):
    jobs = [kernel_code_executor.run_code_on_kernel(make_job(code=f"print({n})"), f"r{n}") for n in range(10)]
    results = await asyncio.gather(*jobs)
    assert [result.stdout_text for result in results] == [f"{n}\n" for n in range(10)]


async def test_library_add_waits_until_library_run_has_finished(kernel_with_fake_library, make_job):
    """The user's case: run() and add() arrive together; add() waits in line, then sees run()'s work."""
    run_request = kernel_with_fake_library.run_code_on_kernel(make_job(code="library.run(0.3)"), "run")
    add_request = kernel_with_fake_library.run_code_on_kernel(make_job(code="library.add('x')"), "add")
    run_result, add_result = await asyncio.gather(run_request, add_request)

    assert run_result.last_expression_value == "'ran'"
    assert add_result.last_expression_value == "3"  # "run started", "run finished", "add x"
    calls = await kernel_with_fake_library.run_code_on_kernel(make_job(code="library.calls"), "check")
    assert calls.last_expression_value == "['run started', 'run finished', 'add x']"


# --- failure: the user's code ---------------------------------------------------


async def test_code_error_is_reported_not_raised(kernel_code_executor, make_job):
    result = await kernel_code_executor.run_code_on_kernel(make_job(code="1 / 0"), "r1")
    assert result.status is ExecutionStatus.ERROR
    assert result.error.exception_name == "ZeroDivisionError"


async def test_returned_variables_after_a_code_error_are_reported(kernel_code_executor, make_job):
    job = make_job(code="raise ValueError('x')", returned_variable_names=("a",))
    result = await kernel_code_executor.run_code_on_kernel(job, "r1")
    assert result.returned_variables == {}
    assert "not evaluated" in result.returned_variable_errors["a"]


async def test_failing_library_call_does_not_block_the_next_one(kernel_with_fake_library, make_job):
    failing = kernel_with_fake_library.run_code_on_kernel(make_job(code="library.run('not a number')"), "bad")
    following = kernel_with_fake_library.run_code_on_kernel(make_job(code="library.add('y')"), "next")
    failed_result, next_result = await asyncio.gather(failing, following)
    assert failed_result.status is ExecutionStatus.ERROR
    assert next_result.status is ExecutionStatus.OK


# --- failure: timeouts and crashes ----------------------------------------------


async def test_timeout_interrupts_and_keeps_variables(
    kernel_code_executor, make_job, fake_kernel, fake_kernel_restarter
):
    await kernel_code_executor.run_code_on_kernel(make_job(code="survivor = 1"), "r1")
    job = make_job(code="print('start')\nwhile True: pass", timeout_seconds=0.5)
    result = await kernel_code_executor.run_code_on_kernel(job, "r2")
    assert result.status is ExecutionStatus.TIMEOUT
    assert result.error.exception_name == "TimeoutError"
    assert "start" in result.stdout_text
    assert fake_kernel.interrupt_count == 1
    assert fake_kernel_restarter.restart_reasons == []  # Ctrl-C was enough
    assert (await kernel_code_executor.run_code_on_kernel(make_job(code="survivor"), "r3")).last_expression_value == "1"


async def test_hanging_kernel_is_restarted_after_a_timeout(
    kernel_code_executor, make_job, fake_kernel, fake_kernel_restarter
):
    fake_kernel.hang_on_next_cell = True
    result = await kernel_code_executor.run_code_on_kernel(make_job(code="anything", timeout_seconds=0.2), "r1")
    assert result.status is ExecutionStatus.TIMEOUT
    assert fake_kernel_restarter.restart_reasons == ["still busy 1 s after interrupt"]
    assert (await kernel_code_executor.run_code_on_kernel(make_job(code="2 + 2"), "r2")).last_expression_value == "4"


async def test_dead_kernel_is_restarted_and_reported(
    kernel_code_executor, make_job, fake_kernel, fake_kernel_restarter
):
    fake_kernel.die_on_next_cell = True
    result = await kernel_code_executor.run_code_on_kernel(make_job(code="1", returned_variable_names=("x",)), "r1")
    assert result.status is ExecutionStatus.KERNEL_DIED
    assert result.error.exception_name == "KernelDied"
    assert "not evaluated" in result.returned_variable_errors["x"]
    assert fake_kernel_restarter.restart_reasons == ["kernel died"]
    assert await fake_kernel.is_kernel_alive()


async def test_cancelled_job_interrupts_the_kernel(kernel_code_executor, make_job, fake_kernel):
    running_job = asyncio.create_task(kernel_code_executor.run_code_on_kernel(make_job(code="while True: pass"), "r1"))
    await asyncio.sleep(0.1)
    running_job.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running_job
    assert fake_kernel.interrupt_count == 1
    assert await fake_kernel.wait_until_kernel_idle(grace_seconds=5)


# --- failure: rejected before running -------------------------------------------


async def test_code_over_the_limit_is_rejected_and_nothing_runs(
    kernel_code_executor, make_job, fake_kernel, usage_statistics
):
    with pytest.raises(InvalidJobError, match="longer than the limit"):
        await kernel_code_executor.run_code_on_kernel(make_job(code="x" * 2000), "r1")
    assert fake_kernel.received_cells == []
    assert usage_statistics.total_executions == 0


async def test_unserialisable_variable_is_rejected_and_nothing_runs(kernel_code_executor, make_job, fake_kernel):
    with pytest.raises(InvalidJobError, match="JSON-serialisable"):
        await kernel_code_executor.run_code_on_kernel(make_job(injected_variables={"bad": object()}), "r1")
    assert fake_kernel.received_cells == []


async def test_full_queue_is_rejected_and_nothing_runs(
    fake_kernel, failing_access_queue, fake_kernel_restarter, clock, usage_statistics, execution_limits, make_job
):
    executor = KernelCodeExecutor(
        fake_kernel, failing_access_queue, fake_kernel_restarter, clock, usage_statistics, execution_limits
    )
    with pytest.raises(QueueFullError):
        await executor.run_code_on_kernel(make_job(), "r1")
    assert fake_kernel.received_cells == []
    assert usage_statistics.total_executions == 0
