"""Port: the line requests wait in for the kernel."""

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from typing import Protocol


class KernelAccessQueue(Protocol):
    """Gives one request at a time exclusive use of the kernel.

    Contract:
    * ``async with queue.wait_for_turn():`` waits for the caller's turn; turns
      are granted first come, first served, and only one is held at a time.
    * ``wait_for_turn()`` raises ``QueueFullError`` at once if the line is
      full, and ``QueueTimeoutError`` if the caller waits too long; a rejected
      caller is not counted as waiting.
    * ``waiting_request_count`` is how many callers are in line;
      ``is_turn_taken`` is True while someone holds a turn.
    """

    def wait_for_turn(self) -> AbstractAsyncContextManager[None]: ...

    @property
    def waiting_request_count(self) -> int: ...

    @property
    def is_turn_taken(self) -> bool: ...
