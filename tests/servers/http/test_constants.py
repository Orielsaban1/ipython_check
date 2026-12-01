from exec_server.servers.http.constants import Header, Route, Tag


def test_kernel_routes_combine_prefix_and_path():
    assert Route.KERNEL_PREFIX + Route.KERNEL_STATUS == "/kernel/status"


def test_api_key_header_is_the_documented_one():
    assert Header.API_KEY == "X-API-Key"


def test_every_tag_is_lower_case():
    assert all(tag.value == tag.value.lower() for tag in Tag)
