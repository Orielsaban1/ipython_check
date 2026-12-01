"""Turns domain errors raised inside routes into JSON HTTP responses."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from exec_server.domain.errors import ExecServerError
from exec_server.servers.http.constants import ERROR_DETAIL_FIELD, Header
from exec_server.servers.shared.error_status import RETRY_AFTER_SECONDS, should_retry_later, status_for_error


async def respond_to_domain_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, ExecServerError)
    headers = {Header.RETRY_AFTER: str(RETRY_AFTER_SECONDS)} if should_retry_later(error) else None
    return JSONResponse(status_code=status_for_error(error), content={ERROR_DETAIL_FIELD: str(error)}, headers=headers)


def install_domain_error_handlers(http_app: FastAPI) -> None:
    http_app.add_exception_handler(ExecServerError, respond_to_domain_error)
