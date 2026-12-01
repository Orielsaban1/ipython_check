"""A code execution job: what a client asks the kernel to run."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .errors import InvalidJobError
from .utils import require_python_identifiers


@dataclass(frozen=True, slots=True)
class CodeExecutionJob:
    """Code to run, variables to inject before it, and variable names to send back after it.

    Raises ``InvalidJobError`` on construction if any field is invalid.
    """

    code: str
    injected_variables: Mapping[str, Any] = field(default_factory=dict)
    returned_variable_names: tuple[str, ...] = ()
    timeout_seconds: float | None = None

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise InvalidJobError("code must not be empty")
        require_python_identifiers("variables", list(self.injected_variables))
        require_python_identifiers("return_variables", list(self.returned_variable_names))
        if self.timeout_seconds is not None and self.timeout_seconds <= 0:
            raise InvalidJobError(f"timeout must be > 0, got {self.timeout_seconds}")
        # De-duplicate the returned names but keep their order.
        object.__setattr__(self, "returned_variable_names", tuple(dict.fromkeys(self.returned_variable_names)))

    def resolve_timeout_seconds(self, default_seconds: float, maximum_seconds: float) -> float:
        """The job's own timeout, or ``default_seconds`` if unset - never above ``maximum_seconds``."""
        requested = self.timeout_seconds if self.timeout_seconds is not None else default_seconds
        return min(requested, maximum_seconds)
