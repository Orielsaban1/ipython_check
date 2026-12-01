"""Port: time."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    """Contract: ``current_time`` is timezone-aware; ``monotonic_seconds`` never goes backwards."""

    def current_time(self) -> datetime: ...

    def monotonic_seconds(self) -> float: ...
