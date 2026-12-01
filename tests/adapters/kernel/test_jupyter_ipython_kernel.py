"""Behaviour only the real IPython kernel has (rich output, magics, real crashes)."""

import pytest

from exec_server.domain.errors import KernelDiedError, KernelUnavailableError
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.kernel_cell import KernelCellRequest

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


async def run_cell(kernel, code, timeout_seconds=30):
    collector = ExecutionOutputCollector(100_000)
    return await kernel.run_cell(KernelCellRequest(code, timeout_seconds), collector), collector


def build_kernel(kernel_name, working_directory):
    pytest.importorskip("jupyter_client", reason="jupyter_client not installed")
    from exec_server.adapters.kernel.jupyter_ipython_kernel import JupyterIPythonKernel

    return JupyterIPythonKernel(kernel_name, working_directory, startup_timeout_seconds=10)


async def test_display_produces_rich_mime_output(jupyter_kernel):
    _, collector = await run_cell(
        jupyter_kernel, "from IPython.display import HTML, display\ndisplay(HTML('<b>hi</b>'))"
    )
    assert collector.rich_outputs[0].output_type == "display_data"
    assert collector.rich_outputs[0].mime_bundle["text/html"] == "<b>hi</b>"


async def test_ipython_magics_work(jupyter_kernel):
    reply, collector = await run_cell(jupyter_kernel, "%time total = sum(range(10))\ntotal")
    assert reply.succeeded and collector.last_expression_value == "45"


async def test_kernel_runs_in_its_working_directory(jupyter_kernel, workspace_root):
    _, collector = await run_cell(jupyter_kernel, "import os; os.getcwd()")
    assert collector.last_expression_value == repr(str(workspace_root))


async def test_traceback_has_no_terminal_colors(jupyter_kernel):
    _, collector = await run_cell(jupyter_kernel, "1/0")
    assert all("\x1b[" not in line for line in collector.error.traceback_lines)


async def test_process_exit_raises_kernel_died(jupyter_kernel):
    with pytest.raises(KernelDiedError, match="died"):
        await run_cell(jupyter_kernel, "import os; os._exit(1)")
    assert not await jupyter_kernel.is_kernel_alive()


async def test_dead_kernel_can_be_restarted(jupyter_kernel):
    with pytest.raises(KernelDiedError):
        await run_cell(jupyter_kernel, "import os; os._exit(1)")
    await jupyter_kernel.restart_kernel()
    reply, collector = await run_cell(jupyter_kernel, "2 + 2")
    assert reply.succeeded and collector.last_expression_value == "4"


async def test_unknown_kernel_name_raises(workspace_root):
    kernel = build_kernel("no-such-kernel", workspace_root)
    with pytest.raises(KernelUnavailableError, match="no-such-kernel"):
        await kernel.start_kernel()
    assert not await kernel.is_kernel_alive()


async def test_missing_working_directory_raises(tmp_path):
    kernel = build_kernel("python3", tmp_path / "does-not-exist")
    with pytest.raises(KernelUnavailableError, match="Could not start"):
        await kernel.start_kernel()
    assert not await kernel.is_kernel_alive()
