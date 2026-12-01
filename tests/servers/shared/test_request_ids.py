import string

from exec_server.servers.shared.request_ids import REQUEST_ID_LENGTH, new_request_id


def test_request_id_is_short_and_hexadecimal():
    request_id = new_request_id()
    assert len(request_id) == REQUEST_ID_LENGTH
    assert set(request_id) <= set(string.hexdigits.lower())


def test_request_ids_do_not_repeat():
    assert len({new_request_id() for _ in range(1000)}) == 1000
