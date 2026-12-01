"""The client package's public API: what users may import."""

import re

import exec_client
from exec_client import CLIENT_BY_TRANSPORT, Transport


def test_version_is_semantic():
    assert re.fullmatch(r"\d+\.\d+\.\d+", exec_client.__version__)


def test_everything_in_all_is_importable():
    missing = [name for name in exec_client.__all__ if not hasattr(exec_client, name)]
    assert missing == []


def test_public_api_offers_the_clients_and_connect():
    assert {"connect", "ExecConnection", "TcpExecClient", "UdpExecClient", "HttpExecClient"} <= set(exec_client.__all__)


def test_every_transport_has_a_client_class():
    assert set(CLIENT_BY_TRANSPORT) == set(Transport)


def test_client_and_server_report_the_same_version():
    import exec_server

    assert exec_client.__version__ == exec_server.__version__
