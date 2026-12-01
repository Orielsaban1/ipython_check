"""Use case: keep the kernel running and report how it is doing."""

from __future__ import annotations

import logging
from typing import Final

from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.execution_result import KernelStatusReport
from exec_server.domain.kernel_cell import KernelCellRequest
from exec_server.domain.kernel_startup_plan import KernelStartupPlan
from exec_server.domain.kernel_usage_statistics import KernelUsageStatistics
from exec_server.interfaces.clock import Clock
from exec_server.interfaces.kernel import Kernel
from exec_server.interfaces.kernel_access_queue import KernelAccessQueue

logger = logging.getLogger(__name__)

RESTART_REASON_CLIENT_REQUEST: Final = "requested by a client"
STARTUP_OUTPUT_LIMIT_CHARACTERS: Final = 100_000


class KernelLifecycleManager:
    """Starts, restarts, interrupts and describes the kernel.

    Also implements ``KernelRestarter`` for ``KernelCodeExecutor``. The startup
    code runs after every start and restart; if it fails the kernel still
    runs and the reason appears in ``get_kernel_status().startup_error``.
    """

    def __init__(
        self,
        kernel: Kernel,
        access_queue: KernelAccessQueue,
        clock: Clock,
        usage_statistics: KernelUsageStatistics,
        startup_plan: KernelStartupPlan,
    ) -> None:
        self._kernel = kernel
        self._access_queue = access_queue
        self._clock = clock
        self._usage_statistics = usage_statistics
        self._startup_plan = startup_plan

    async def start_kernel(self) -> None:
        """Raises ``KernelUnavailableError`` if the kernel cannot start."""
        await self._kernel.start_kernel()
        self._usage_statistics.record_kernel_started(self._clock.current_time(), await self._run_startup_code())

    async def stop_kernel(self) -> None:
        await self._kernel.stop_kernel()
        self._usage_statistics.record_kernel_stopped()

    async def restart_kernel_after_failure(self, reason: str) -> None:
        """Restart now; the caller must already hold the kernel's turn (``KernelRestarter``)."""
        logger.warning("Restarting the kernel (%s)", reason)
        await self._kernel.restart_kernel()
        self._usage_statistics.record_kernel_restarted(self._clock.current_time(), await self._run_startup_code())

    async def restart_kernel_when_idle(self) -> None:
        """Wait for the running cell to finish, then restart (all variables are cleared)."""
        async with self._access_queue.wait_for_turn():
            await self.restart_kernel_after_failure(RESTART_REASON_CLIENT_REQUEST)

    async def interrupt_running_code(self) -> None:
        """Ctrl-C whatever is running now, without waiting in line."""
        await self._kernel.interrupt_kernel()

    async def get_kernel_status(self) -> KernelStatusReport:
        statistics = self._usage_statistics
        return KernelStatusReport(
            is_alive=await self._kernel.is_kernel_alive(),
            is_busy=self._access_queue.is_turn_taken,
            waiting_request_count=self._access_queue.waiting_request_count,
            started_at=statistics.started_at,
            total_executions=statistics.total_executions,
            total_restarts=statistics.total_restarts,
            startup_error=statistics.startup_error,
        )

    async def _run_startup_code(self) -> str | None:
        """Run the startup code; return why it failed, or None if it worked."""
        collector = ExecutionOutputCollector(maximum_characters=STARTUP_OUTPUT_LIMIT_CHARACTERS)
        cell = KernelCellRequest(
            code=self._startup_plan.build_startup_code(),
            timeout_seconds=self._startup_plan.timeout_seconds,
            silent=True,
        )
        reply = await self._kernel.run_cell(cell, collector)
        if reply.succeeded:
            return None
        error = collector.error or reply.error
        reason = f"{error.exception_name}: {error.exception_message}" if error else "startup code failed"
        logger.error("Kernel startup code failed: %s", reason)
        return reason
