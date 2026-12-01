import pytest

from exec_server.domain.code_execution_job import CodeExecutionJob
from exec_server.domain.errors import InvalidJobError


def test_job_keeps_code_variables_and_names(make_job):
    job = make_job(code="x", injected_variables={"a": 1}, returned_variable_names=("x",), timeout_seconds=3)
    assert (job.code, dict(job.injected_variables), job.returned_variable_names, job.timeout_seconds) == (
        "x",
        {"a": 1},
        ("x",),
        3,
    )


def test_duplicate_returned_names_are_removed_in_order(make_job):
    assert make_job(returned_variable_names=("b", "a", "b")).returned_variable_names == ("b", "a")


def test_resolved_timeout_uses_default_when_unset(make_job):
    assert make_job().resolve_timeout_seconds(default_seconds=30, maximum_seconds=600) == 30


def test_resolved_timeout_is_capped_at_maximum(make_job):
    assert make_job(timeout_seconds=9999).resolve_timeout_seconds(default_seconds=30, maximum_seconds=600) == 600


@pytest.mark.parametrize("code", ["", "   ", "\n\t"], ids=["empty", "spaces", "whitespace"])
def test_job_with_empty_code_is_rejected(code):
    with pytest.raises(InvalidJobError, match="code must not be empty"):
        CodeExecutionJob(code=code)


@pytest.mark.parametrize("name", ["not valid", "1abc", "a-b", ""], ids=["space", "digit", "dash", "empty"])
def test_job_with_bad_variable_name_is_rejected(name):
    with pytest.raises(InvalidJobError, match="variables must be valid Python identifiers"):
        CodeExecutionJob(code="1", injected_variables={name: 1})


def test_job_with_bad_returned_name_is_rejected():
    with pytest.raises(InvalidJobError, match="return_variables"):
        CodeExecutionJob(code="1", returned_variable_names=("x y",))


@pytest.mark.parametrize("timeout", [0, -1], ids=["zero", "negative"])
def test_job_with_non_positive_timeout_is_rejected(timeout):
    with pytest.raises(InvalidJobError, match="timeout must be > 0"):
        CodeExecutionJob(code="1", timeout_seconds=timeout)
