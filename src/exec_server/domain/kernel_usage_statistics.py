"""Counters describing the kernel's life, shared by the services."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class KernelUsageStatistics:
    total_executions: int = 0
    total_restarts: int = 0
    started_at: datetime | None = None
    startup_error: str | None = None  # why the startup code failed, if it did

    def record_kernel_started(self, at: datetime, startup_error: str | None = None) -> None:
        self.started_at = at
        self.startup_error = startup_error

    def record_kernel_restarted(self, at: datetime, startup_error: str | None = None) -> None:
        self.total_restarts += 1
        self.record_kernel_started(at, startup_error)

    def record_execution_finished(self) -> None:
        self.total_executions += 1

    def record_kernel_stopped(self) -> None:
        self.started_at = None
