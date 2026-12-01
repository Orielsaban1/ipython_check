"""Everything the servers need, started and stopped together.

Every server (HTTP, TCP, UDP) receives the same ``ApplicationServices``, so
they all share one kernel, one waiting line and one workspace.
"""

from __future__ import annotations

from dataclasses import dataclass

from exec_server.services.kernel_code_executor import KernelCodeExecutor
from exec_server.services.kernel_lifecycle_manager import KernelLifecycleManager
from exec_server.services.workspace_file_manager import WorkspaceFileManager
from exec_server.settings import Settings


@dataclass(frozen=True, slots=True)
class ApplicationServices:
    settings: Settings
    code_executor: KernelCodeExecutor
    kernel_manager: KernelLifecycleManager
    file_manager: WorkspaceFileManager

    async def start_all_services(self) -> None:
        await self.kernel_manager.start_kernel()

    async def stop_all_services(self) -> None:
        await self.kernel_manager.stop_kernel()
