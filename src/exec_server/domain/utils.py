"""Small, stateless helpers used across the domain."""

from __future__ import annotations

from collections.abc import Sequence

from exec_server.domain.constants import MILLISECONDS_PER_SECOND, TERMINAL_COLOR_CODES, TIMING_DECIMAL_PLACES
from exec_server.domain.errors import InvalidJobError


def remove_terminal_colors(text: str) -> str:
    """``text`` without terminal colour codes."""
    return TERMINAL_COLOR_CODES.sub("", text)


def require_python_identifiers(field_name: str, names: Sequence[str]) -> None:
    """Raise ``InvalidJobError`` naming ``field_name`` unless every name is a Python identifier."""
    invalid_names = [name for name in names if not name.isidentifier()]
    if invalid_names:
        raise InvalidJobError(f"{field_name} must be valid Python identifiers: {invalid_names}")


def seconds_to_milliseconds(seconds: float) -> float:
    """Seconds as milliseconds, rounded for display."""
    return round(seconds * MILLISECONDS_PER_SECOND, TIMING_DECIMAL_PLACES)
