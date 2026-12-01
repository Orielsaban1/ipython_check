import pytest

pytestmark = pytest.mark.anyio


async def test_health_is_ok_while_the_kernel_lives(http_client):
    response = await http_client.get("/health")
    assert (response.status_code, response.json()) == (200, {"message": "ok"})


async def test_health_is_503_when_the_kernel_is_dead(http_client, fake_kernel):
    await fake_kernel.stop_kernel()
    response = await http_client.get("/health")
    assert (response.status_code, response.json()["detail"]) == (503, "kernel is not alive")
