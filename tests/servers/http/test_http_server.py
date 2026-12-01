"""HttpServer: the FastAPI app served by uvicorn on a real localhost socket (services are fakes)."""

import asyncio
import json
import socket
import urllib.request

import pytest

pytest.importorskip("fastapi", reason="FastAPI not installed")
pytest.importorskip("uvicorn", reason="uvicorn not installed")

from exec_server.domain.errors import ServerBindError
from exec_server.servers.http import HttpServer, create_http_app

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


@pytest.fixture
async def running_http_server(fake_application_services):
    """HttpServer on a free localhost port, stopped after the test."""
    server = HttpServer("127.0.0.1", 0, create_http_app(fake_application_services), log_level="warning")
    await server.start_serving()
    yield server
    # Teardown runs after the test finishes
    await server.stop_serving()


def http_get_json(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read())


async def test_server_answers_http_on_its_port(running_http_server):
    host, port = running_http_server.bound_address
    body = await asyncio.to_thread(http_get_json, f"http://{host}:{port}/health")
    assert body == {"message": "ok"}


async def test_stopped_server_no_longer_answers(running_http_server):
    host, port = running_http_server.bound_address
    await running_http_server.stop_serving()
    with pytest.raises(OSError):
        await asyncio.to_thread(http_get_json, f"http://{host}:{port}/health")
    assert not running_http_server.is_serving


async def test_port_already_in_use_raises(fake_application_services):
    blocker = socket.create_server(("127.0.0.1", 0))
    try:
        busy_port = blocker.getsockname()[1]
        server = HttpServer("127.0.0.1", busy_port, create_http_app(fake_application_services))
        with pytest.raises(ServerBindError, match="HTTP server could not listen"):
            await server.start_serving()
        assert not server.is_serving
    finally:
        blocker.close()
