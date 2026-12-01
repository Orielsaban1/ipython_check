import pytest

from exec_server.domain.errors import KernelUnavailableError

pytestmark = pytest.mark.anyio


async def test_starting_all_services_starts_the_kernel(fake_application_services, fake_kernel):
    await fake_kernel.stop_kernel()
    await fake_application_services.start_all_services()
    assert await fake_kernel.is_kernel_alive()


async def test_stopping_all_services_stops_the_kernel(fake_application_services, fake_kernel):
    await fake_application_services.start_all_services()
    await fake_application_services.stop_all_services()
    assert not await fake_kernel.is_kernel_alive()


async def test_start_fails_when_the_kernel_cannot_start(fake_application_services, fake_kernel):
    await fake_kernel.stop_kernel()
    fake_kernel.fail_on_start = True
    with pytest.raises(KernelUnavailableError):
        await fake_application_services.start_all_services()
    assert not await fake_kernel.is_kernel_alive()
