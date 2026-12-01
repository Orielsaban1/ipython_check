import socket

import pytest

from exec_server.servers.http.utils import download_headers, guess_media_type, socket_family_for_host


def test_download_headers_name_the_file_and_its_size():
    assert download_headers("data/in.csv", 12) == {
        "Content-Disposition": 'attachment; filename="in.csv"',
        "Content-Length": "12",
    }


@pytest.mark.parametrize(
    "path, media_type",
    [("a.json", "application/json"), ("b.csv", "text/csv"), ("c.unknownext", "application/octet-stream")],
    ids=["json", "csv", "unknown"],
)
def test_media_type_is_guessed_from_the_file_name(path, media_type):
    assert guess_media_type(path) == media_type


@pytest.mark.parametrize(
    "host, family", [("127.0.0.1", socket.AF_INET), ("0.0.0.0", socket.AF_INET), ("::1", socket.AF_INET6)], ids=str
)
def test_socket_family_follows_the_address_form(host, family):
    assert socket_family_for_host(host) is family
