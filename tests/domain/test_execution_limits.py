import pytest

from exec_server.domain.errors import InvalidJobError
from exec_server.domain.execution_limits import ExecutionLimits


def test_job_timeout_within_limits_is_kept(make_job):
    limits = ExecutionLimits(default_timeout_seconds=30, maximum_timeout_seconds=60)
    assert limits.validate_job_and_get_timeout(make_job(timeout_seconds=12)) == 12


def test_job_without_timeout_gets_the_default(make_job):
    limits = ExecutionLimits(default_timeout_seconds=30, maximum_timeout_seconds=60)
    assert limits.validate_job_and_get_timeout(make_job()) == 30


def test_code_exactly_at_the_limit_is_accepted(make_job):
    assert ExecutionLimits(maximum_code_characters=5).validate_job_and_get_timeout(make_job(code="12345")) > 0


def test_code_over_the_limit_is_rejected(make_job):
    with pytest.raises(InvalidJobError, match="longer than the limit of 5"):
        ExecutionLimits(maximum_code_characters=5).validate_job_and_get_timeout(make_job(code="123456"))
