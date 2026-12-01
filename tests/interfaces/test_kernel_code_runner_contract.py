import pytest

from exec_server.domain.errors import ExecutionTimeoutError, KernelUnavailableError
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.kernel_cell import KernelCellRequest

pytestmark = pytest.mark.anyio


async def run_cell(kernel, code, timeout_seconds=10, **options):
    collector = ExecutionOutputCollector(10_000)
    reply = await kernel.run_cell(KernelCellRequest(code, timeout_seconds, **options), collector)
    return reply, collector


# --- success --------------------------------------------------------------------


async def test_cell_captures_stdout_and_stderr(any_kernel):
    reply, collector = await run_cell(any_kernel, "import sys\nprint('out')\nsys.stderr.write('err\\n')")
    assert reply.succeeded
    assert (collector.stdout_text, collector.stderr_text) == ("out\n", "err\n")


async def test_cell_returns_the_last_expression_value(any_kernel):
    reply, collector = await run_cell(any_kernel, "6 * 7")
    assert collector.last_expression_value == "42"
    assert isinstance(reply.execution_count, int)


async def test_variables_persist_between_cells(any_kernel):
    await run_cell(any_kernel, "kept = [1, 2]")
    _, collector = await run_cell(any_kernel, "kept + [3]")
    assert collector.last_expression_value == "[1, 2, 3]"


async def test_cells_run_in_order_and_see_earlier_effects(any_kernel):
    await run_cell(any_kernel, "log = []\nlog.append('run')")
    await run_cell(any_kernel, "log.append('add')")
    _, collector = await run_cell(any_kernel, "log")
    assert collector.last_expression_value == "['run', 'add']"


async def test_execution_count_grows_for_visible_cells_only(any_kernel):
    first, _ = await run_cell(any_kernel, "1")
    await run_cell(any_kernel, "2", silent=True)
    second, _ = await run_cell(any_kernel, "3")
    assert second.execution_count == first.execution_count + 1


async def test_silent_cell_has_no_last_expression_value(any_kernel):
    _, collector = await run_cell(any_kernel, "123", silent=True)
    assert collector.last_expression_value is None


async def test_expressions_are_evaluated_after_success(any_kernel):
    reply, _ = await run_cell(any_kernel, "value = 5", expressions_to_evaluate={"v": "value * 2", "missing": "nope"})
    assert reply.expression_results["v"].succeeded and reply.expression_results["v"].text == "10"
    assert not reply.expression_results["missing"].succeeded
    assert "NameError" in reply.expression_results["missing"].error_message


async def test_idle_kernel_reports_idle(any_kernel):
    assert await any_kernel.wait_until_kernel_idle(grace_seconds=5)


# --- failure --------------------------------------------------------------------


async def test_code_that_raises_gives_a_failed_reply(any_kernel):
    reply, collector = await run_cell(any_kernel, "1 / 0")
    assert not reply.succeeded
    assert collector.error.exception_name == "ZeroDivisionError"
    assert any("ZeroDivisionError" in line for line in collector.error.traceback_lines)


async def test_syntax_error_gives_a_failed_reply(any_kernel):
    reply, collector = await run_cell(any_kernel, "def broken(:")
    assert not reply.succeeded
    assert collector.error.exception_name == "SyntaxError"


async def test_failed_cell_keeps_earlier_variables(any_kernel):
    await run_cell(any_kernel, "safe = 'yes'")
    await run_cell(any_kernel, "raise ValueError('boom')")
    _, collector = await run_cell(any_kernel, "safe")
    assert collector.last_expression_value == "'yes'"


async def test_cell_past_its_timeout_raises_and_keeps_partial_output(any_kernel):
    collector = ExecutionOutputCollector(10_000)
    with pytest.raises(ExecutionTimeoutError):
        await any_kernel.run_cell(KernelCellRequest("print('started', flush=True)\nwhile True: pass", 1.5), collector)
    assert "started" in collector.stdout_text
    # Clean up: Ctrl-C the loop so the kernel is usable again.
    await any_kernel.interrupt_kernel()
    assert await any_kernel.wait_until_kernel_idle(grace_seconds=10)


async def test_interrupted_kernel_keeps_variables(any_kernel):
    await run_cell(any_kernel, "survivor = 1")
    with pytest.raises(ExecutionTimeoutError):
        await run_cell(any_kernel, "while True: pass", timeout_seconds=0.5)
    await any_kernel.interrupt_kernel()
    await any_kernel.wait_until_kernel_idle(grace_seconds=10)
    _, collector = await run_cell(any_kernel, "survivor")
    assert collector.last_expression_value == "1"


async def test_cell_before_start_raises(any_unstarted_kernel):
    with pytest.raises(KernelUnavailableError, match="not running"):
        await any_unstarted_kernel.run_cell(KernelCellRequest("1", 5), ExecutionOutputCollector(100))
