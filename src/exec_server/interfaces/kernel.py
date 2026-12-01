"""Port: a whole kernel - its process lifecycle plus running cells on it.

Consumers that need only one role depend on ``KernelProcessController`` or
``KernelCodeRunner``; services that orchestrate both depend on ``Kernel``.
"""

from __future__ import annotations

from typing import Protocol

from exec_server.interfaces.kernel_code_runner import KernelCodeRunner
from exec_server.interfaces.kernel_process_controller import KernelProcessController


class Kernel(KernelProcessController, KernelCodeRunner, Protocol):
    """Both contracts at once; see the two parent protocols."""
