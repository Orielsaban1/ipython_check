"""A clock that only moves when a test tells it to."""

from __future__ import annotations

from datetime import datetime, timedelta


class FakeClock:
    def __init__(self, fixed_time: datetime, monotonic_start: float = 1000.0) -> None:
        self._current_time = fixed_time
        self._monotonic_seconds = monotonic_start

    def current_time(self) -> datetime:
        return self._current_time

    def monotonic_seconds(self) -> float:
        return self._monotonic_seconds

    def advance_by(self, seconds: float) -> None:
        self._current_time += timedelta(seconds=seconds)
        self._monotonic_seconds += seconds
