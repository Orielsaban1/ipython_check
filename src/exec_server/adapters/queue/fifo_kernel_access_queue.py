"""A first-come-first-served line built on ``asyncio.Lock`` (which wakes waiters in order)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from exec_server.domain.errors import QueueFullError, QueueTimeoutError


class FifoKernelAccessQueue:
    def __init__(self, maximum_waiting_requests: int, maximum_wait_seconds: float) -> None:
        self._maximum_waiting_requests = maximum_waiting_requests
        self._maximum_wait_seconds = maximum_wait_seconds
        self._kernel_lock = asyncio.Lock()
        self._waiting_request_count = 0

    @property
    def waiting_request_count(self) -> int:
        return self._waiting_request_count

    @property
    def is_turn_taken(self) -> bool:
        return self._kernel_lock.locked()

    @asynccontextmanager
    async def wait_for_turn(self) -> AsyncIterator[None]:
        await self._join_line_and_wait()
        try:
            yield
        finally:
            self._kernel_lock.release()

    async def _join_line_and_wait(self) -> None:
        if self._waiting_request_count >= self._maximum_waiting_requests:
            raise QueueFullError(f"Too many waiting requests ({self._waiting_request_count}); try again later")
        self._waiting_request_count += 1
        try:
            await asyncio.wait_for(self._kernel_lock.acquire(), timeout=self._maximum_wait_seconds)
        except TimeoutError:
            raise QueueTimeoutError(
                f"Waited {self._maximum_wait_seconds:g} s for the kernel; try again later"
            ) from None
        finally:
            self._waiting_request_count -= 1
