"""GET /health - no API key; used by Docker's HEALTHCHECK."""

from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter, Depends, HTTPException

from exec_server.servers.http.constants import Route, Tag
from exec_server.servers.http.dependencies import get_application_services
from exec_server.servers.shared.json_schemas import MessageBody
from exec_server.services.application_services import ApplicationServices

router = APIRouter(tags=[Tag.HEALTH])


@router.get(Route.HEALTH, response_model=MessageBody)
async def check_server_health(services: ApplicationServices = Depends(get_application_services)) -> MessageBody:
    if not (await services.kernel_manager.get_kernel_status()).is_alive:
        raise HTTPException(status_code=HTTPStatus.SERVICE_UNAVAILABLE, detail="kernel is not alive")
    return MessageBody(message="ok")
