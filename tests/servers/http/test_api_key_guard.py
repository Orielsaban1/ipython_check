import pytest
from fastapi import HTTPException

from exec_server.servers.http.api_key_guard import build_api_key_guard

pytestmark = pytest.mark.anyio


async def test_no_expected_key_lets_everyone_in():
    assert await build_api_key_guard("")(None) is None


async def test_right_key_is_accepted():
    assert await build_api_key_guard("secret")("secret") is None


@pytest.mark.parametrize("provided", [None, "", "wrong"], ids=["missing", "empty", "wrong"])
async def test_missing_or_wrong_key_is_rejected_with_401(provided):
    with pytest.raises(HTTPException) as raised:
        await build_api_key_guard("secret")(provided)
    assert raised.value.status_code == 401
