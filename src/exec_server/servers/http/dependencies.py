"""What routes receive through ``Depends``: the shared services and a request id."""

from __future__ import annotations

from typing import Final

from fastapi import Request

from exec_server.servers.http.constants import Header
from exec_server.servers.shared.request_ids import new_request_id
from exec_server.services.application_services import ApplicationServices

APPLICATION_SERVICES_STATE_KEY: Final = "application_services"


def get_application_services(request: Request) -> ApplicationServices:
    services: ApplicationServices = getattr(request.app.state, APPLICATION_SERVICES_STATE_KEY)
    return services


def get_request_id(request: Request) -> str:
    """The client's X-Request-ID header, or a new short id."""
    return request.headers.get(Header.REQUEST_ID) or new_request_id()
