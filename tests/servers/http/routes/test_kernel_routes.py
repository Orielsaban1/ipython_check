import pytest

pytestmark = pytest.mark.anyio


async def test_status_reports_the_kernel(http_client):
    body = (await http_client.get("/kernel/status")).json()
    assert (body["alive"], body["busy"], body["waiting_requests"]) == (True, False, 0)


async def test_interrupt_is_sent_to_the_kernel(http_client, fake_kernel):
    assert (await http_client.post("/kernel/interrupt")).json() == {"message": "interrupt sent"}
    assert fake_kernel.interrupt_count == 1


async def test_restart_clears_variables(http_client):
    await http_client.post("/execute", json={"code": "before_restart = 1"})
    assert (await http_client.post("/kernel/restart")).status_code == 200
    body = (await http_client.post("/execute", json={"code": "before_restart"})).json()
    assert body["error"]["ename"] == "NameError"


async def test_restart_that_fails_answers_503(http_client, fake_kernel):
    fake_kernel.fail_on_restart = True
    response = await http_client.post("/kernel/restart")
    assert response.status_code == 503
    assert "cannot restart" in response.json()["detail"]
