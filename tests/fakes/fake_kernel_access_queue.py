"""KernelAccessQueue for tests: exclusive and first-come-first-served, with failure injection."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from exec_server.domain.errors import ExecServerError, QueueFullError, QueueTimeoutError


class FakeKernelAccessQueue:
    """Grants turns one at a time; set ``fail_with`` to make every ``wait_for_turn()`` raise it."""

    def __init__(self, maximum_waiting_requests: int = 100, maximum_wait_seconds: float = 5.0) -> None:
        self.fail_with: ExecServerError | None = None
        self.turns_granted = 0
        self._maximum_waiting_requests = maximum_waiting_requests
        self._maximum_wait_seconds = maximum_wait_seconds
        self._lock = asyncio.Lock()
        self._waiting_request_count = 0

    @property
    def waiting_request_count(self) -> int:
        return self._waiting_request_count

    @property
    def is_turn_taken(self) -> bool:
        return self._lock.locked()

    @asynccontextmanager
    async def wait_for_turn(self) -> AsyncIterator[None]:
        if self.fail_with is not None:
            raise self.fail_with
        if self._waiting_request_count >= self._maximum_waiting_requests:
            raise QueueFullError("simulated: the line is full")
        self._waiting_request_count += 1
        try:
            await asyncio.wait_for(self._lock.acquire(), self._maximum_wait_seconds)
        except TimeoutError:
            raise QueueTimeoutError("simulated: waited too long") from None
        finally:
            self._waiting_request_count -= 1
        self.turns_granted += 1
        try:
            yield
        finally:
            self._lock.release()
