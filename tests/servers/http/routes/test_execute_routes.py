import asyncio
import json

import pytest

from exec_server.domain.errors import QueueFullError

pytestmark = pytest.mark.anyio


# --- success --------------------------------------------------------------------


async def test_json_body_runs_code(http_client):
    response = await http_client.post("/execute", json={"code": "print('hi')\n6 * 7", "return_variables": []})
    body = response.json()
    assert response.status_code == 200
    assert (body["status"], body["stdout"], body["result"]) == ("ok", "hi\n", "42")


async def test_request_id_header_is_used(http_client):
    response = await http_client.post("/execute", json={"code": "1"}, headers={"X-Request-ID": "my-id"})
    assert response.json()["request_id"] == "my-id"


async def test_variables_go_in_and_come_back(http_client):
    job = {"code": "y = x * 2", "variables": {"x": 21}, "return_variables": ["y"]}
    assert (await http_client.post("/execute", json=job)).json()["variables"] == {"y": 42}


async def test_json_file_runs_code(http_client):
    job = json.dumps({"code": "greeting = f'hi {who}'", "variables": {"who": "file"}, "return_variables": ["greeting"]})
    response = await http_client.post("/execute/file", files={"file": ("job.json", job, "application/json")})
    assert response.json()["variables"] == {"greeting": "hi file"}


async def test_second_request_waits_for_the_first(http_client):
    first = asyncio.create_task(
        http_client.post("/execute", json={"code": "import time\norder = ['run']\ntime.sleep(0.3)"})
    )
    while not (await http_client.get("/kernel/status")).json()["busy"]:  # send the second only once the first runs
        await asyncio.sleep(0.01)
    second_response = await http_client.post("/execute", json={"code": "order.append('add'); order"})
    await first
    assert second_response.json()["result"] == "['run', 'add']"


async def test_code_error_still_answers_200(http_client):
    body = (await http_client.post("/execute", json={"code": "1/0"})).json()
    assert (body["status"], body["error"]["ename"]) == ("error", "ZeroDivisionError")


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize(
    "job",
    [
        {"code": ""},
        {"code": "1", "unknown": 1},
        {"code": "1", "variables": {"not valid": 1}},
        {"code": "1", "timeout": 0},
    ],
    ids=["empty-code", "unknown-field", "bad-variable-name", "zero-timeout"],
)
async def test_invalid_job_is_rejected_with_422(http_client, fake_kernel, job):
    assert (await http_client.post("/execute", json=job)).status_code == 422
    assert fake_kernel.received_cells == []


async def test_broken_json_file_is_rejected_with_422(http_client):
    response = await http_client.post("/execute/file", files={"file": ("job.json", "{not json", "application/json")})
    assert response.status_code == 422


async def test_too_large_json_file_is_rejected_with_413(make_http_client):
    async with make_http_client(max_code_chars=10) as client:
        big_job = json.dumps({"code": "x" * 200_000})
        response = await client.post("/execute/file", files={"file": ("job.json", big_job, "application/json")})
    assert response.status_code == 413


async def test_full_line_answers_503_with_retry_after(http_client, fake_access_queue):
    fake_access_queue.fail_with = QueueFullError("full")
    response = await http_client.post("/execute", json={"code": "1"})
    assert (response.status_code, response.headers["Retry-After"]) == (503, "5")
