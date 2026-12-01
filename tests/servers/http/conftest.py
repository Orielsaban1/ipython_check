"""HTTP clients for the FastAPI app wired with fakes. Used only by tests in tests/servers/http_api/.

The whole folder is skipped when FastAPI or httpx is not installed.
"""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi", reason="FastAPI not installed; HTTP API tests skipped")
httpx = pytest.importorskip("httpx", reason="httpx not installed; HTTP API tests skipped")

from exec_server.servers.http import create_http_app  # noqa: E402


@pytest.fixture
def make_http_client(make_fake_application_services):
    """Build an async HTTP client for the app; pass Settings overrides (e.g. api_key) by keyword."""

    def _build(**setting_overrides):
        app = create_http_app(make_fake_application_services(**setting_overrides))
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://exec-server.test")

    return _build


@pytest.fixture
async def http_client(make_http_client):
    """An async HTTP client for the app with no API key."""
    async with make_http_client() as client:
        yield client
        # Teardown closes the client after the test


@pytest.fixture
async def protected_http_client(make_http_client):
    """An async HTTP client for an app that requires X-API-Key: secret."""
    async with make_http_client(api_key="secret") as client:
        yield client
