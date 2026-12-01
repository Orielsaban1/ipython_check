"""What a code execution produces, and how the kernel is doing - as reported to clients."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class ExecutionStatus(StrEnum):
    OK = "ok"  # the code finished without an exception
    ERROR = "error"  # the code raised an exception (see ``error``)
    TIMEOUT = "timeout"  # the code ran too long and was interrupted
    KERNEL_DIED = "kernel_died"  # the kernel crashed; it was restarted


class OutputStream(StrEnum):
    STDOUT = "stdout"
    STDERR = "stderr"


class RichOutputType(StrEnum):
    EXECUTE_RESULT = "execute_result"  # the value of the cell's last expression (Out[n])
    DISPLAY_DATA = "display_data"  # anything shown with display(): plots, HTML, tables


#: The MIME type every rich output carries as its plain-text form.
PLAIN_TEXT_MIME_TYPE = "text/plain"


@dataclass(frozen=True, slots=True)
class ErrorDetails:
    exception_name: str
    exception_message: str
    traceback_lines: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RichOutput:
    """A rich output as a MIME bundle, e.g. {"text/plain": ..., "image/png": ...}."""

    output_type: RichOutputType
    mime_bundle: Mapping[str, Any]
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ExecutionTiming:
    queued_milliseconds: float
    run_milliseconds: float


@dataclass(frozen=True, slots=True)
class CodeExecutionResult:
    request_id: str
    status: ExecutionStatus
    timing: ExecutionTiming
    execution_count: int | None = None
    stdout_text: str = ""
    stderr_text: str = ""
    last_expression_value: str | None = None
    rich_outputs: tuple[RichOutput, ...] = ()
    error: ErrorDetails | None = None
    returned_variables: Mapping[str, Any] = field(default_factory=dict)
    returned_variable_errors: Mapping[str, str] = field(default_factory=dict)
    output_was_truncated: bool = False


@dataclass(frozen=True, slots=True)
class KernelStatusReport:
    is_alive: bool
    is_busy: bool
    waiting_request_count: int
    started_at: datetime | None
    total_executions: int
    total_restarts: int
    startup_error: str | None = None
