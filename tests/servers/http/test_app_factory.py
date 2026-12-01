import pytest

pytestmark = pytest.mark.anyio


async def test_app_publishes_its_openapi_description(http_client):
    paths = (await http_client.get("/openapi.json")).json()["paths"]
    assert {"/health", "/execute", "/execute/file", "/kernel/status", "/files", "/config"} <= set(paths)


async def test_health_route_needs_no_api_key(protected_http_client):
    assert (await protected_http_client.get("/health")).status_code == 200


async def test_other_routes_need_the_api_key(protected_http_client):
    assert (await protected_http_client.get("/kernel/status")).status_code == 401
    assert (await protected_http_client.get("/kernel/status", headers={"X-API-Key": "secret"})).status_code == 200
