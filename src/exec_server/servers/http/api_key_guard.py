"""Optional API-key protection: requests must send ``X-API-Key`` when an API key is configured."""

from __future__ import annotations

import secrets
from collections.abc import Awaitable, Callable
from http import HTTPStatus

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from exec_server.servers.http.constants import API_KEY_AUTH_SCHEME, Header

#: Reads the optional X-API-Key header (and documents it in /docs).
API_KEY_HEADER_SCHEME = APIKeyHeader(name=Header.API_KEY, auto_error=False)

ApiKeyGuard = Callable[[str | None], Awaitable[None]]


def build_api_key_guard(expected_api_key: str) -> ApiKeyGuard:
    """A FastAPI dependency that answers 401 unless the request carries the right key."""

    async def require_valid_api_key(provided_api_key: str | None = Security(API_KEY_HEADER_SCHEME)) -> None:
        if not expected_api_key:
            return
        # compare_digest avoids leaking the key through response timing
        if provided_api_key is None or not secrets.compare_digest(provided_api_key, expected_api_key):
            raise HTTPException(
                status_code=HTTPStatus.UNAUTHORIZED,
                detail=f"Missing or invalid {Header.API_KEY} header",
                headers={Header.WWW_AUTHENTICATE: API_KEY_AUTH_SCHEME},
            )

    return require_valid_api_key
