from types import SimpleNamespace

import pytest

from exec_server.servers.http.dependencies import get_application_services, get_request_id


@pytest.mark.anyio  # fake_application_services is built on the async fake_kernel fixture
async def test_services_come_from_the_app_state(fake_application_services):
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(application_services=fake_application_services))
    )
    assert get_application_services(request) is fake_application_services


def test_client_request_id_header_is_used():
    assert get_request_id(SimpleNamespace(headers={"X-Request-ID": "abc"})) == "abc"


def test_request_id_is_generated_without_a_header():
    assert len(get_request_id(SimpleNamespace(headers={}))) == 12
