"""Clients for the IPython Exec Server - standard library only.

    from exec_client import TcpExecClient

    client = TcpExecClient("127.0.0.1", 8001)
    client.execute("import my_library")
    result = client.execute("my_library.run()")   # returns when it (and everything before it) is done
    print(result["stdout"], result["result"])

    from exec_client import connect

    worker = connect("my_worker", transport="tcp", parameters={"host": "127.0.0.1", "port": 8001})
    worker.send_command("10 + 20")["result"]       # '30'

Every client returns the same result shape; pick the transport that suits you.
"""

from exec_client.base_client import ExecClient
from exec_client.connection import CLIENT_BY_TRANSPORT, ConnectionParameters, ExecConnection, connect
from exec_client.constants import Transport
from exec_client.errors import ExecServerRequestError
from exec_client.http_client import HttpExecClient
from exec_client.tcp_client import TcpExecClient
from exec_client.udp_client import UdpExecClient

__version__ = "3.3.0"

__all__ = [
    "CLIENT_BY_TRANSPORT",
    "ConnectionParameters",
    "ExecClient",
    "ExecConnection",
    "ExecServerRequestError",
    "HttpExecClient",
    "TcpExecClient",
    "Transport",
    "UdpExecClient",
    "__version__",
    "connect",
]
