"""GET /config - the settings the server is running with (API key hidden)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from exec_server.servers.http.constants import Route, Tag
from exec_server.servers.http.dependencies import get_application_services
from exec_server.servers.shared.json_schemas import SettingsBody
from exec_server.services.application_services import ApplicationServices

router = APIRouter(tags=[Tag.SETTINGS])


@router.get(Route.SETTINGS, response_model=SettingsBody)
async def show_active_settings(services: ApplicationServices = Depends(get_application_services)) -> SettingsBody:
    return SettingsBody(settings=services.settings.to_public_dict())
