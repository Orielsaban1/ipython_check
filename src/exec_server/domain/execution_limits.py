"""Limits applied to every code execution job."""

from __future__ import annotations

from dataclasses import dataclass

from .code_execution_job import CodeExecutionJob
from .errors import InvalidJobError


@dataclass(frozen=True, slots=True)
class ExecutionLimits:
    default_timeout_seconds: float = 30.0
    maximum_timeout_seconds: float = 600.0
    interrupt_grace_seconds: float = 5.0
    maximum_output_characters: int = 1_000_000
    maximum_code_characters: int = 1_000_000

    def validate_job_and_get_timeout(self, job: CodeExecutionJob) -> float:
        """Check ``job`` against the limits and return how many seconds it may run.

        Raises ``InvalidJobError`` if the code is longer than ``maximum_code_characters``.
        """
        if len(job.code) > self.maximum_code_characters:
            raise InvalidJobError(f"code is longer than the limit of {self.maximum_code_characters} characters")
        return job.resolve_timeout_seconds(self.default_timeout_seconds, self.maximum_timeout_seconds)
