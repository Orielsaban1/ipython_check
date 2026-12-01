"""The JSON wire format of requests and responses, shared by every server (HTTP, TCP, UDP).

Field names here are the public wire format; they convert to and from the
domain objects, whose names are longer and more descriptive.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from exec_server.domain.code_execution_job import CodeExecutionJob
from exec_server.domain.execution_result import (
    CodeExecutionResult,
    ErrorDetails,
    ExecutionStatus,
    KernelStatusReport,
    RichOutput,
    RichOutputType,
)
from exec_server.domain.stored_workspace_file import StoredWorkspaceFile


class ExecuteRequestBody(BaseModel):
    """A job: code plus optional variables in and out."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=1, description="Python / IPython source", examples=["x = 21 * 2\nprint(x)"])
    variables: dict[str, Any] = Field(default_factory=dict, description="JSON values set in the kernel first")
    return_variables: list[str] = Field(default_factory=list, description="Variable names to send back as JSON")
    timeout: float | None = Field(None, gt=0, description="Seconds; default and maximum come from the settings")

    def to_code_execution_job(self) -> CodeExecutionJob:
        """Raises ``InvalidJobError`` (e.g. a variable name isn't a Python identifier)."""
        return CodeExecutionJob(
            code=self.code,
            injected_variables=self.variables,
            returned_variable_names=tuple(self.return_variables),
            timeout_seconds=self.timeout,
        )


class ErrorDetailsBody(BaseModel):
    ename: str = Field(description="Exception class name, e.g. ZeroDivisionError")
    evalue: str = Field(description="Exception message")
    traceback: list[str]

    @classmethod
    def from_error_details(cls, error: ErrorDetails) -> ErrorDetailsBody:
        return cls(ename=error.exception_name, evalue=error.exception_message, traceback=list(error.traceback_lines))


class RichOutputBody(BaseModel):
    type: RichOutputType = Field(description="execute_result | display_data")
    data: dict[str, Any] = Field(description="MIME bundle: text/plain, text/html, image/png (base64) ...")
    metadata: dict[str, Any]

    @classmethod
    def from_rich_output(cls, output: RichOutput) -> RichOutputBody:
        return cls(type=output.output_type, data=dict(output.mime_bundle), metadata=dict(output.metadata))


class TimingBody(BaseModel):
    queued_ms: float = Field(description="Time spent waiting for the kernel")
    run_ms: float = Field(description="Time the kernel spent on this request")


class ExecuteResponseBody(BaseModel):
    request_id: str
    status: ExecutionStatus = Field(description="ok | error | timeout | kernel_died")
    execution_count: int | None
    stdout: str
    stderr: str
    result: str | None = Field(description="text/plain of the last expression, like Out[n]")
    outputs: list[RichOutputBody]
    error: ErrorDetailsBody | None
    variables: dict[str, Any]
    variable_errors: dict[str, str]
    truncated: bool
    timing: TimingBody

    @classmethod
    def from_execution_result(cls, result: CodeExecutionResult) -> ExecuteResponseBody:
        return cls(
            request_id=result.request_id,
            status=result.status,
            execution_count=result.execution_count,
            stdout=result.stdout_text,
            stderr=result.stderr_text,
            result=result.last_expression_value,
            outputs=[RichOutputBody.from_rich_output(o) for o in result.rich_outputs],
            error=ErrorDetailsBody.from_error_details(result.error) if result.error else None,
            variables=dict(result.returned_variables),
            variable_errors=dict(result.returned_variable_errors),
            truncated=result.output_was_truncated,
            timing=TimingBody(queued_ms=result.timing.queued_milliseconds, run_ms=result.timing.run_milliseconds),
        )


class KernelStatusBody(BaseModel):
    alive: bool
    busy: bool
    waiting_requests: int
    started_at: datetime | None
    executions: int
    restarts: int
    startup_error: str | None

    @classmethod
    def from_status_report(cls, report: KernelStatusReport) -> KernelStatusBody:
        return cls(
            alive=report.is_alive,
            busy=report.is_busy,
            waiting_requests=report.waiting_request_count,
            started_at=report.started_at,
            executions=report.total_executions,
            restarts=report.total_restarts,
            startup_error=report.startup_error,
        )


class WorkspaceFileBody(BaseModel):
    path: str = Field(description="Relative to the workspace")
    location: str = Field(description="Path the kernel can open()")
    size: int
    modified: datetime

    @classmethod
    def from_stored_file(cls, stored: StoredWorkspaceFile) -> WorkspaceFileBody:
        return cls(
            path=stored.relative_path,
            location=stored.kernel_visible_location,
            size=stored.size_bytes,
            modified=stored.modified_at,
        )


class MessageBody(BaseModel):
    message: str


class SettingsBody(BaseModel):
    settings: dict[str, Any] = Field(description="Settings in use; the API key is shown as ***")
