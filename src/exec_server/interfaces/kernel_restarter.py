"""Port: bringing the kernel back after a crash or a stuck cell."""

from __future__ import annotations

from typing import Protocol


class KernelRestarter(Protocol):
    """Restarts the kernel and prepares it again (startup code, counters).

    Contract: after ``restart_kernel_after_failure`` returns, the kernel is
    alive and empty. The caller must already hold the kernel's turn. Raises
    ``KernelUnavailableError`` if the kernel cannot be started again.
    """

    async def restart_kernel_after_failure(self, reason: str) -> None: ...
