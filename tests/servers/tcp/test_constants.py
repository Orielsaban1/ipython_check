from exec_server.servers.tcp.constants import MESSAGE_DELIMITER


def test_messages_are_separated_by_newlines():
    assert MESSAGE_DELIMITER == b"\n"
