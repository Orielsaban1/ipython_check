"""One low-level cell sent to the kernel, and the kernel's reply."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from .execution_result import ErrorDetails


@dataclass(frozen=True, slots=True)
class KernelCellRequest:
    """A single cell for the kernel.

    ``silent`` cells don't increase the execution count or enter history; they
    are used for injecting variables and for startup code.
    ``expressions_to_evaluate`` (name -> Python expression) are evaluated after
    the cell succeeds.
    """

    code: str
    timeout_seconds: float
    silent: bool = False
    expressions_to_evaluate: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ExpressionResult:
    """One evaluated expression: ``text`` is its repr when it ``succeeded``, else ``error_message``."""

    succeeded: bool
    text: str | None = None
    error_message: str | None = None


@dataclass(frozen=True, slots=True)
class KernelCellReply:
    """The kernel's answer once a cell has finished."""

    succeeded: bool
    execution_count: int | None = None
    expression_results: Mapping[str, ExpressionResult] = field(default_factory=dict)
    error: ErrorDetails | None = None
