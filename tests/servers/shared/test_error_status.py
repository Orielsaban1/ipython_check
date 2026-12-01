from http import HTTPStatus

import pytest

from exec_server.domain import errors
from exec_server.servers.shared.error_status import STATUS_BY_ERROR_TYPE, should_retry_later, status_for_error


@pytest.mark.parametrize(
    "error, expected_status",
    [
        (errors.InvalidRequestMessageError("x"), HTTPStatus.BAD_REQUEST),
        (errors.UnsafePathError("x"), HTTPStatus.BAD_REQUEST),
        (errors.AuthenticationError("x"), HTTPStatus.UNAUTHORIZED),
        (errors.WorkspaceFileNotFoundError("x"), HTTPStatus.NOT_FOUND),
        (errors.FileTooLargeError("x"), HTTPStatus.REQUEST_ENTITY_TOO_LARGE),
        (errors.InvalidJobError("x"), HTTPStatus.UNPROCESSABLE_ENTITY),
        (errors.QueueFullError("x"), HTTPStatus.SERVICE_UNAVAILABLE),
        (errors.KernelUnavailableError("x"), HTTPStatus.SERVICE_UNAVAILABLE),
    ],
    ids=lambda value: type(value).__name__ if isinstance(value, Exception) else value.name,
)
def test_domain_error_gets_its_status(error, expected_status):
    assert status_for_error(error) is expected_status


def test_subclass_inherits_its_parents_status():
    class VeryFullQueueError(errors.QueueFullError):
        pass

    assert status_for_error(VeryFullQueueError("x")) is HTTPStatus.SERVICE_UNAVAILABLE


def test_unmapped_error_is_an_internal_server_error():
    assert status_for_error(errors.ExecServerError("x")) is HTTPStatus.INTERNAL_SERVER_ERROR


def test_only_client_errors_and_unavailability_are_mapped():
    assert all(status >= HTTPStatus.BAD_REQUEST for status in STATUS_BY_ERROR_TYPE.values())


@pytest.mark.parametrize("error", [errors.QueueFullError("x"), errors.QueueTimeoutError("x")], ids=["full", "timeout"])
def test_busy_errors_tell_the_client_to_retry_later(error):
    assert should_retry_later(error)


def test_other_errors_are_not_retried():
    assert not should_retry_later(errors.KernelUnavailableError("x"))
