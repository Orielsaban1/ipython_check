"""Builds the FastAPI application around already-wired services."""

from __future__ import annotations

from fastapi import Depends, FastAPI

from exec_server import __version__
from exec_server.servers.http.api_key_guard import build_api_key_guard
from exec_server.servers.http.constants import API_DESCRIPTION, API_TITLE
from exec_server.servers.http.dependencies import APPLICATION_SERVICES_STATE_KEY
from exec_server.servers.http.error_handlers import install_domain_error_handlers
from exec_server.servers.http.routes import PROTECTED_ROUTERS, PUBLIC_ROUTERS
from exec_server.services.application_services import ApplicationServices


def create_http_app(application_services: ApplicationServices) -> FastAPI:
    """The HTTP API. It does not start the kernel - ``MultiServerRunner`` does, once for all servers."""
    http_app = FastAPI(title=API_TITLE, version=__version__, description=API_DESCRIPTION)
    setattr(http_app.state, APPLICATION_SERVICES_STATE_KEY, application_services)
    install_domain_error_handlers(http_app)

    for router in PUBLIC_ROUTERS:
        http_app.include_router(router)
    api_key_required = [Depends(build_api_key_guard(application_services.settings.api_key))]
    for router in PROTECTED_ROUTERS:
        http_app.include_router(router, dependencies=api_key_required)
    return http_app
