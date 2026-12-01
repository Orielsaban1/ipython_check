import pytest

pytestmark = pytest.mark.anyio


async def test_config_shows_the_active_settings(http_client):
    settings = (await http_client.get("/config")).json()["settings"]
    assert settings["enabled_servers"] == ["http", "tcp", "udp"]


async def test_config_hides_the_api_key(protected_http_client):
    response = await protected_http_client.get("/config", headers={"X-API-Key": "secret"})
    assert response.json()["settings"]["api_key"] == "***"


async def test_config_without_the_api_key_answers_401(protected_http_client):
    assert (await protected_http_client.get("/config")).status_code == 401
