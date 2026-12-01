"""HttpExecClient against the real HTTP server (fake services). Needs FastAPI and uvicorn."""

import asyncio

import pytest

pytest.importorskip("fastapi", reason="FastAPI not installed")
pytest.importorskip("uvicorn", reason="uvicorn not installed")

from exec_client import ExecServerRequestError, HttpExecClient
from exec_server.servers.http import HttpServer, create_http_app

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


@pytest.fixture
async def http_client(make_fake_application_services, tmp_path):
    """An HttpExecClient for a running HttpServer whose workspace is a real folder."""
    server = HttpServer("127.0.0.1", 0, create_http_app(make_fake_application_services()), log_level="warning")
    await server.start_serving()
    yield HttpExecClient(*server.bound_address, timeout_seconds=10)
    # Teardown runs after the test finishes
    await server.stop_serving()


async def test_execute_over_http(http_client):
    assert (await asyncio.to_thread(http_client.execute, "6 * 7"))["result"] == "42"


async def test_upload_download_and_delete(http_client, tmp_path):
    local_file = tmp_path / "note.txt"
    local_file.write_text("hello")
    uploaded = await asyncio.to_thread(http_client.upload_file, local_file, "notes/note.txt")
    assert uploaded["path"] == "notes/note.txt"
    assert await asyncio.to_thread(http_client.download_file, "notes/note.txt") == b"hello"
    await asyncio.to_thread(http_client.delete_file, "notes/note.txt")
    assert await asyncio.to_thread(http_client.list_files) == []


async def test_json_job_file_runs(http_client, tmp_path):
    job_file = tmp_path / "job.json"
    job_file.write_text('{"code": "y = 2 * x", "variables": {"x": 21}, "return_variables": ["y"]}')
    assert (await asyncio.to_thread(http_client.execute_json_file, job_file))["variables"] == {"y": 42}


async def test_missing_file_raises_404(http_client):
    with pytest.raises(ExecServerRequestError) as raised:
        await asyncio.to_thread(http_client.download_file, "nope.txt")
    assert raised.value.status == 404
