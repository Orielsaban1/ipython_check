"""Use case: run a client's job on the shared kernel."""

from __future__ import annotations

import asyncio
import logging
from typing import Final

from exec_server.domain.code_execution_job import CodeExecutionJob
from exec_server.domain.errors import ExecutionTimeoutError, KernelDiedError
from exec_server.domain.execution_limits import ExecutionLimits
from exec_server.domain.execution_outcome import ExecutionOutcome
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.execution_result import CodeExecutionResult, ExecutionStatus, ExecutionTiming
from exec_server.domain.kernel_cell import KernelCellReply, KernelCellRequest
from exec_server.domain.kernel_usage_statistics import KernelUsageStatistics
from exec_server.domain.utils import seconds_to_milliseconds
from exec_server.domain.variable_transfer import build_variable_injection_code, build_variable_readback_expressions
from exec_server.interfaces.clock import Clock
from exec_server.interfaces.kernel import Kernel
from exec_server.interfaces.kernel_access_queue import KernelAccessQueue
from exec_server.interfaces.kernel_restarter import KernelRestarter

logger = logging.getLogger(__name__)

#: Error names reported when the server - not the user's code - ended the run.
TIMEOUT_ERROR_NAME: Final = "TimeoutError"
KERNEL_DIED_ERROR_NAME: Final = "KernelDied"
RESTART_REASON_KERNEL_DIED: Final = "kernel died"
KERNEL_DIED_MESSAGE: Final = "The kernel crashed and was restarted; all variables were lost"
MINIMUM_CELL_TIMEOUT_SECONDS: Final = 0.1  # the main cell always gets at least this long


class KernelCodeExecutor:
    """Waits for the kernel's turn, runs the job, and recovers the kernel when needed.

    * Timeout: Ctrl-C the kernel (variables kept); restart it if it stays busy.
    * Kernel died: restart it; the result reports ``kernel_died``.
    * Client gone (task cancelled): Ctrl-C the kernel so the next client in
      line doesn't inherit the running code.
    """

    def __init__(
        self,
        kernel: Kernel,
        access_queue: KernelAccessQueue,
        kernel_restarter: KernelRestarter,
        clock: Clock,
        usage_statistics: KernelUsageStatistics,
        execution_limits: ExecutionLimits,
    ) -> None:
        self._kernel = kernel
        self._access_queue = access_queue
        self._kernel_restarter = kernel_restarter
        self._clock = clock
        self._usage_statistics = usage_statistics
        self._execution_limits = execution_limits

    async def run_code_on_kernel(self, job: CodeExecutionJob, request_id: str) -> CodeExecutionResult:
        """Run ``job``. Raises ``InvalidJobError``, ``QueueFullError`` or ``QueueTimeoutError``."""
        timeout_seconds = self._execution_limits.validate_job_and_get_timeout(job)
        injection_code = build_variable_injection_code(job.injected_variables) if job.injected_variables else None
        queued_at = self._clock.monotonic_seconds()
        async with self._access_queue.wait_for_turn():
            started_at = self._clock.monotonic_seconds()
            outcome = await self._run_and_recover(job, injection_code, timeout_seconds, request_id)
            finished_at = self._clock.monotonic_seconds()
        self._usage_statistics.record_execution_finished()
        timing = ExecutionTiming(
            seconds_to_milliseconds(started_at - queued_at), seconds_to_milliseconds(finished_at - started_at)
        )
        logger.info("[%s] %s in %.0f ms", request_id, outcome.status.value, timing.run_milliseconds)
        return outcome.to_result(request_id, job, timing)

    async def _run_and_recover(
        self, job: CodeExecutionJob, injection_code: str | None, timeout_seconds: float, request_id: str
    ) -> ExecutionOutcome:
        collector = ExecutionOutputCollector(self._execution_limits.maximum_output_characters)
        try:
            reply = await self._inject_variables_then_run(job, injection_code, timeout_seconds, collector)
        except ExecutionTimeoutError:
            await self._recover_from_timeout(request_id)
            collector.record_error(
                "TimeoutError", f"Execution exceeded {timeout_seconds:g} seconds and was interrupted"
            )
            return ExecutionOutcome(ExecutionStatus.TIMEOUT, collector)
        except KernelDiedError:
            logger.error("[%s] the kernel died during execution", request_id)
            await self._kernel_restarter.restart_kernel_after_failure(RESTART_REASON_KERNEL_DIED)
            collector.record_error(KERNEL_DIED_ERROR_NAME, KERNEL_DIED_MESSAGE)
            return ExecutionOutcome(ExecutionStatus.KERNEL_DIED, collector)
        except asyncio.CancelledError:
            logger.warning("[%s] request cancelled; interrupting the kernel", request_id)
            await self._kernel.interrupt_kernel()
            raise
        if not reply.succeeded and collector.error is None and reply.error is not None:
            collector.record_error(
                reply.error.exception_name, reply.error.exception_message, reply.error.traceback_lines
            )
        status = ExecutionStatus.OK if reply.succeeded else ExecutionStatus.ERROR
        return ExecutionOutcome(status, collector, reply)

    async def _inject_variables_then_run(
        self,
        job: CodeExecutionJob,
        injection_code: str | None,
        timeout_seconds: float,
        collector: ExecutionOutputCollector,
    ) -> KernelCellReply:
        deadline = self._clock.monotonic_seconds() + timeout_seconds
        if injection_code is not None:
            injection_cell = KernelCellRequest(code=injection_code, timeout_seconds=timeout_seconds, silent=True)
            injection_reply = await self._kernel.run_cell(injection_cell, collector)
            if not injection_reply.succeeded:
                return injection_reply
        main_cell = KernelCellRequest(
            code=job.code,
            timeout_seconds=max(deadline - self._clock.monotonic_seconds(), MINIMUM_CELL_TIMEOUT_SECONDS),
            expressions_to_evaluate=build_variable_readback_expressions(job.returned_variable_names),
        )
        return await self._kernel.run_cell(main_cell, collector)

    async def _recover_from_timeout(self, request_id: str) -> None:
        logger.warning("[%s] timed out; interrupting the kernel", request_id)
        await self._kernel.interrupt_kernel()
        grace_seconds = self._execution_limits.interrupt_grace_seconds
        if not await self._kernel.wait_until_kernel_idle(grace_seconds):
            await self._kernel_restarter.restart_kernel_after_failure(f"still busy {grace_seconds:g} s after interrupt")
