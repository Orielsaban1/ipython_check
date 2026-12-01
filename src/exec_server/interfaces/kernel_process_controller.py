"""Port: the lifecycle of the kernel process."""

from __future__ import annotations

from typing import Protocol


class KernelProcessController(Protocol):
    """Starts, stops and signals one kernel process.

    Contract:
    * ``start_kernel`` makes ``is_kernel_alive()`` True, or raises ``KernelUnavailableError``.
    * ``restart_kernel`` gives a fresh kernel (all variables gone) and leaves it alive.
    * ``interrupt_kernel`` sends Ctrl-C; harmless when nothing is running.
    * ``restart_kernel`` / ``interrupt_kernel`` raise ``KernelUnavailableError``
      when the kernel is not running (never started, or stopped).
    * ``stop_kernel`` is safe to call more than once; afterwards ``is_kernel_alive()`` is False.
    """

    async def start_kernel(self) -> None: ...

    async def stop_kernel(self) -> None: ...

    async def restart_kernel(self) -> None: ...

    async def interrupt_kernel(self) -> None: ...

    async def is_kernel_alive(self) -> bool: ...
