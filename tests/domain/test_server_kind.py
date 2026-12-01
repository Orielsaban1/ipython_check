import pytest

from exec_server.domain.server_kind import ServerKind


def test_server_kinds_are_the_names_used_in_settings():
    assert [kind.value for kind in ServerKind] == ["http", "tcp", "udp"]


def test_server_kind_can_be_read_from_its_name():
    assert ServerKind("tcp") is ServerKind.TCP


def test_unknown_server_name_is_rejected():
    with pytest.raises(ValueError, match="'ftp' is not a valid ServerKind"):
        ServerKind("ftp")
