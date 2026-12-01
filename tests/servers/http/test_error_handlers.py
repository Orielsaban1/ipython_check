import json

import pytest

from exec_server.domain.errors import KernelUnavailableError, QueueFullError
from exec_server.servers.http.error_handlers import respond_to_domain_error

pytestmark = pytest.mark.anyio


async def test_domain_error_becomes_json_with_its_status_code():
    response = await respond_to_domain_error(None, KernelUnavailableError("kernel down"))
    assert response.status_code == 503
    assert json.loads(response.body) == {"detail": "kernel down"}


async def test_busy_error_tells_the_client_when_to_retry():
    response = await respond_to_domain_error(None, QueueFullError("full"))
    assert response.headers["Retry-After"] == "5"


async def test_other_errors_have_no_retry_header():
    response = await respond_to_domain_error(None, KernelUnavailableError("down"))
    assert "Retry-After" not in response.headers
