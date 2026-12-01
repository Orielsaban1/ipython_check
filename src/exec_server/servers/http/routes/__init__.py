"""HTTP routes, one module per group. Add a router to one of the two lists to publish it."""

from typing import Final

from fastapi import APIRouter

from exec_server.servers.http.routes import (
    execute_routes,
    file_routes,
    health_routes,
    kernel_routes,
    settings_routes,
)

#: Reachable without the API key.
PUBLIC_ROUTERS: Final[tuple[APIRouter, ...]] = (health_routes.router,)

#: Need X-API-Key when an API key is configured.
PROTECTED_ROUTERS: Final[tuple[APIRouter, ...]] = (
    execute_routes.router,
    kernel_routes.router,
    file_routes.router,
    settings_routes.router,
)
