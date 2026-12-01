"""How a run ended on the kernel, before it becomes the result sent to the client."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from exec_server.domain.code_execution_job import CodeExecutionJob
from exec_server.domain.constants import NOT_EVALUATED_UNFINISHED_RUN
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.execution_result import CodeExecutionResult, ExecutionStatus, ExecutionTiming
from exec_server.domain.kernel_cell import KernelCellReply
from exec_server.domain.variable_transfer import decode_returned_variables


@dataclass(frozen=True, slots=True)
class ExecutionOutcome:
    """The status, everything the run printed, and the kernel's reply (None if it never finished)."""

    status: ExecutionStatus
    output_collector: ExecutionOutputCollector
    kernel_reply: KernelCellReply | None = None

    def to_result(self, request_id: str, job: CodeExecutionJob, timing: ExecutionTiming) -> CodeExecutionResult:
        values, errors = self._returned_variables(job)
        collector = self.output_collector
        return CodeExecutionResult(
            request_id=request_id,
            status=self.status,
            timing=timing,
            execution_count=self.kernel_reply.execution_count if self.kernel_reply else None,
            stdout_text=collector.stdout_text,
            stderr_text=collector.stderr_text,
            last_expression_value=collector.last_expression_value,
            rich_outputs=collector.rich_outputs,
            error=collector.error,
            returned_variables=values,
            returned_variable_errors=errors,
            output_was_truncated=collector.output_was_truncated,
        )

    def _returned_variables(self, job: CodeExecutionJob) -> tuple[dict[str, Any], dict[str, str]]:
        if self.kernel_reply is None:
            return {}, dict.fromkeys(job.returned_variable_names, NOT_EVALUATED_UNFINISHED_RUN)
        return decode_returned_variables(self.kernel_reply.expression_results, job.returned_variable_names)
