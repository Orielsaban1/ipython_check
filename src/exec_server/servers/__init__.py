"""Network servers. Every server is a child of ``SocketServer`` and shares the same services.

servers/
  socket_server.py        SocketServer - the parent class (shared lifecycle)
  multi_server_runner.py  runs several servers around one kernel
  shared/                 used by every transport: JSON schemas, error -> status codes, request ids
  json_protocol/          the JSON command protocol spoken over TCP and UDP
  http/                   HttpApiServer + the FastAPI app (routes, auth, error handlers)
  tcp/                    TcpJsonServer
  udp/                    UdpJsonServer
"""

from exec_server.servers.multi_server_runner import MultiServerRunner
from exec_server.servers.socket_server import SocketServer

__all__ = ["MultiServerRunner", "SocketServer"]
