"""HTTP transport: the FastAPI app and the server that runs it under uvicorn.

http/
  constants.py         routes, headers, tags, tuning
  http_api_server.py   HttpApiServer - a SocketServer child
  app_factory.py       builds the FastAPI app around the shared services
  api_key_guard.py     optional X-API-Key check
  error_handlers.py    domain errors -> JSON responses
  dependencies.py      what routes receive (services, request id)
  routes/              one module per group of endpoints
"""

from exec_server.servers.http.app_factory import create_http_app
from exec_server.servers.http.http_server import HttpServer

__all__ = ["HttpServer", "create_http_app"]
