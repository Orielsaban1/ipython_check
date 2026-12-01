"""In-process stand-in for an IPython kernel.

``FakeIPythonKernel`` implements both ``KernelProcessController`` and
``KernelCodeRunner`` (like the real ``JupyterIPythonKernel``). It runs real
Python with ``exec`` in a worker thread, so prints, results, exceptions,
variables and expressions behave like a real kernel. Ctrl-C is simulated by
raising ``KeyboardInterrupt`` inside that thread, which stops pure-Python
loops such as ``while True: pass``. Lines starting with ``%`` (magics) are ignored.

Switches to simulate failures:
* ``fail_on_start`` / ``fail_on_restart``: raise ``KernelUnavailableError``.
* ``die_on_next_cell``: the next cell kills the kernel (``KernelDiedError``).
* ``hang_on_next_cell``: the next cell hangs and ignores Ctrl-C until a restart.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import ctypes
import io
import threading
from dataclasses import dataclass, field
from typing import Any

from exec_server.domain.errors import ExecutionTimeoutError, KernelDiedError, KernelUnavailableError
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.execution_result import PLAIN_TEXT_MIME_TYPE, ErrorDetails, OutputStream, RichOutputType
from exec_server.domain.kernel_cell import ExpressionResult, KernelCellReply, KernelCellRequest


@dataclass
class RunningCell:
    stdout: io.StringIO = field(default_factory=io.StringIO)
    stderr: io.StringIO = field(default_factory=io.StringIO)
    last_expression_value: str | None = None
    error: ErrorDetails | None = None
    expression_results: dict[str, ExpressionResult] = field(default_factory=dict)
    thread_id: int | None = None
    is_running: bool = True


class FakeIPythonKernel:
    def __init__(self, fail_on_start: bool = False, fail_on_restart: bool = False) -> None:
        self.fail_on_start = fail_on_start
        self.fail_on_restart = fail_on_restart
        self.die_on_next_cell = False
        self.hang_on_next_cell = False
        self.received_cells: list[KernelCellRequest] = []
        self.interrupt_count = 0
        self.restart_count = 0
        self._is_started = False
        self._is_alive = False
        self._is_hanging = False
        self._namespace: dict[str, Any] = {}
        self._execution_count = 0
        self._current_cell: RunningCell | None = None
        self._current_cell_future: asyncio.Future[None] | None = None
        self._thread_lock = threading.Lock()

    # --------------------------------------------- KernelProcessController --
    async def start_kernel(self) -> None:
        if self.fail_on_start:
            raise KernelUnavailableError("simulated: the kernel cannot start")
        self._is_started = self._is_alive = True

    async def stop_kernel(self) -> None:
        self._raise_keyboard_interrupt_in_cell_thread()
        self._is_started = self._is_alive = False

    async def restart_kernel(self) -> None:
        self._require_started()
        if self.fail_on_restart:
            raise KernelUnavailableError("simulated: the kernel cannot restart")
        self._raise_keyboard_interrupt_in_cell_thread()
        self._namespace, self._execution_count, self._is_hanging, self._is_alive = {}, 0, False, True
        self.restart_count += 1

    async def interrupt_kernel(self) -> None:
        self._require_started()
        self.interrupt_count += 1
        if not self._is_hanging:
            self._raise_keyboard_interrupt_in_cell_thread()

    async def is_kernel_alive(self) -> bool:
        return self._is_alive

    # ---------------------------------------------------- KernelCodeRunner --
    async def run_cell(
        self, cell_request: KernelCellRequest, output_collector: ExecutionOutputCollector
    ) -> KernelCellReply:
        if not self._is_alive:
            raise KernelUnavailableError("The kernel is not running")
        self.received_cells.append(cell_request)
        if self.die_on_next_cell:
            self.die_on_next_cell, self._is_alive = False, False
            raise KernelDiedError("simulated: the kernel died")
        if self.hang_on_next_cell:
            self.hang_on_next_cell, self._is_hanging = False, True
            await asyncio.sleep(cell_request.timeout_seconds)
            raise ExecutionTimeoutError("simulated: the kernel hangs")
        cell = RunningCell()
        self._current_cell = cell
        self._current_cell_future = asyncio.ensure_future(
            asyncio.to_thread(self._execute_in_thread, cell_request, cell)
        )
        try:
            await asyncio.wait_for(asyncio.shield(self._current_cell_future), cell_request.timeout_seconds)
        except TimeoutError:
            output_collector.add_stream_text(OutputStream.STDOUT, cell.stdout.getvalue())  # partial output so far
            raise ExecutionTimeoutError("Execution timed out") from None
        return self._build_reply(cell_request, cell, output_collector)

    async def wait_until_kernel_idle(self, grace_seconds: float) -> bool:
        if self._is_hanging:
            await asyncio.sleep(min(grace_seconds, 0.05))
            return False
        if self._current_cell_future is None or self._current_cell_future.done():
            return True
        try:
            await asyncio.wait_for(asyncio.shield(self._current_cell_future), grace_seconds)
        except TimeoutError:
            return False
        return True

    # ------------------------------------------------------------ helpers --
    def _execute_in_thread(self, cell_request: KernelCellRequest, cell: RunningCell) -> None:
        with self._thread_lock:
            cell.thread_id = threading.get_ident()
        try:
            self._execute_cell(cell_request, cell)
        except BaseException as exc:  # includes the simulated KeyboardInterrupt
            name = type(exc).__name__
            cell.error = ErrorDetails(name, str(exc), (f"{name}: {exc}",))
        finally:
            with self._thread_lock:
                cell.is_running = False

    def _execute_cell(self, cell_request: KernelCellRequest, cell: RunningCell) -> None:
        lines = [line for line in cell_request.code.splitlines() if not line.lstrip().startswith("%")]
        tree = ast.parse("\n".join(lines))
        last_expression = tree.body.pop() if tree.body and isinstance(tree.body[-1], ast.Expr) else None
        with contextlib.redirect_stdout(cell.stdout), contextlib.redirect_stderr(cell.stderr):
            exec(compile(tree, "<cell>", "exec"), self._namespace)
            if last_expression is not None:
                value = eval(compile(ast.Expression(last_expression.value), "<cell>", "eval"), self._namespace)
                if value is not None and not cell_request.silent:
                    cell.last_expression_value = repr(value)
        for name, expression in cell_request.expressions_to_evaluate.items():
            try:
                cell.expression_results[name] = ExpressionResult(True, text=repr(eval(expression, self._namespace)))
            except Exception as exc:
                cell.expression_results[name] = ExpressionResult(False, error_message=f"{type(exc).__name__}: {exc}")

    def _build_reply(
        self, cell_request: KernelCellRequest, cell: RunningCell, output_collector: ExecutionOutputCollector
    ) -> KernelCellReply:
        output_collector.add_stream_text(OutputStream.STDOUT, cell.stdout.getvalue())
        output_collector.add_stream_text(OutputStream.STDERR, cell.stderr.getvalue())
        if not cell_request.silent:
            self._execution_count += 1
        if cell.last_expression_value is not None:
            output_collector.add_rich_output(
                RichOutputType.EXECUTE_RESULT, {PLAIN_TEXT_MIME_TYPE: cell.last_expression_value}
            )
        if cell.error is not None:
            output_collector.record_error(
                cell.error.exception_name, cell.error.exception_message, cell.error.traceback_lines
            )
            return KernelCellReply(succeeded=False, execution_count=self._execution_count, error=cell.error)
        return KernelCellReply(True, self._execution_count, cell.expression_results)

    def _raise_keyboard_interrupt_in_cell_thread(self) -> None:
        with self._thread_lock:
            cell = self._current_cell
            if cell is None or not cell.is_running or cell.thread_id is None:
                return
            ctypes.pythonapi.PyThreadState_SetAsyncExc(
                ctypes.c_ulong(cell.thread_id), ctypes.py_object(KeyboardInterrupt)
            )

    def _require_started(self) -> None:
        if not self._is_started:
            raise KernelUnavailableError("The kernel is not running")
