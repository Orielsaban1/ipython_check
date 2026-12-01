"""Port: running one cell on the kernel."""

from __future__ import annotations

from typing import Protocol

from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.kernel_cell import KernelCellReply, KernelCellRequest


class KernelCodeRunner(Protocol):
    """Runs cells and streams their output into an ``ExecutionOutputCollector``.

    Contract:
    * ``run_cell`` returns when the cell has finished; output is written to
      ``output_collector`` while the code runs. An exception raised by the
      *code* is not raised here: the reply has ``succeeded=False`` and the
      collector's ``error`` is set.
    * Variables persist between cells until the kernel restarts.
    * ``run_cell`` raises ``ExecutionTimeoutError`` after
      ``cell_request.timeout_seconds`` (the collector keeps the partial output;
      the code may still be running), ``KernelDiedError`` if the kernel process
      dies, and ``KernelUnavailableError`` if the kernel is not running.
    * ``wait_until_kernel_idle`` returns True once nothing is running, or
      False if the kernel is still busy after ``grace_seconds``.
    """

    async def run_cell(
        self, cell_request: KernelCellRequest, output_collector: ExecutionOutputCollector
    ) -> KernelCellReply: ...

    async def wait_until_kernel_idle(self, grace_seconds: float) -> bool: ...
