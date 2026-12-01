"""POST /execute and POST /execute/file."""

from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import ValidationError

from exec_server.servers.http.constants import Route, Tag
from exec_server.servers.http.dependencies import get_application_services, get_request_id
from exec_server.servers.http.utils import run_execute_request
from exec_server.servers.shared.json_schemas import ExecuteRequestBody, ExecuteResponseBody
from exec_server.services.application_services import ApplicationServices

router = APIRouter(tags=[Tag.EXECUTE])


@router.post(Route.EXECUTE, response_model=ExecuteResponseBody)
async def execute_code_from_json_body(
    body: ExecuteRequestBody,
    services: ApplicationServices = Depends(get_application_services),
    request_id: str = Depends(get_request_id),
) -> ExecuteResponseBody:
    """Run code on the shared kernel. HTTP 200 even if the code raised - check ``status``."""
    return await run_execute_request(body, services, request_id)


@router.post(Route.EXECUTE_FILE, response_model=ExecuteResponseBody)
async def execute_code_from_json_file(
    file: UploadFile = File(..., description="A .json file with the same fields as POST /execute"),
    services: ApplicationServices = Depends(get_application_services),
    request_id: str = Depends(get_request_id),
) -> ExecuteResponseBody:
    """Run a job described by an uploaded JSON file."""
    maximum_bytes = services.settings.maximum_socket_message_bytes
    raw_job = await file.read(maximum_bytes + 1)
    if len(raw_job) > maximum_bytes:
        raise HTTPException(status_code=HTTPStatus.REQUEST_ENTITY_TOO_LARGE, detail="JSON job file is too large")
    try:
        body = ExecuteRequestBody.model_validate_json(raw_job)
    except ValidationError as exc:
        # include_input=False: the raw upload may be bytes, which can't be sent back as JSON
        detail = exc.errors(include_url=False, include_context=False, include_input=False)
        raise HTTPException(status_code=HTTPStatus.UNPROCESSABLE_ENTITY, detail=detail) from exc
    return await run_execute_request(body, services, request_id)
