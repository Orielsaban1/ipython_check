"""KernelRestarter for tests: restarts a fake kernel and records why."""

from __future__ import annotations

from exec_server.domain.errors import KernelUnavailableError
from tests.fakes.fake_ipython_kernel import FakeIPythonKernel


class FakeKernelRestarter:
    def __init__(self, kernel: FakeIPythonKernel, fail: bool = False) -> None:
        self.kernel = kernel
        self.fail = fail
        self.restart_reasons: list[str] = []

    async def restart_kernel_after_failure(self, reason: str) -> None:
        self.restart_reasons.append(reason)
        if self.fail:
            raise KernelUnavailableError("simulated: the restart failed")
        await self.kernel.restart_kernel()
