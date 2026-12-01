import pytest
from pydantic import ValidationError

from exec_server.domain.errors import InvalidJobError
from exec_server.domain.execution_result import (
    CodeExecutionResult,
    ErrorDetails,
    ExecutionStatus,
    ExecutionTiming,
    KernelStatusReport,
    RichOutput,
    RichOutputType,
)
from exec_server.domain.stored_workspace_file import StoredWorkspaceFile
from exec_server.servers.shared.json_schemas import (
    ExecuteRequestBody,
    ExecuteResponseBody,
    KernelStatusBody,
    WorkspaceFileBody,
)

# --- success --------------------------------------------------------------------


def test_request_body_becomes_a_job():
    body = ExecuteRequestBody(code="x", variables={"a": 1}, return_variables=["x", "x"], timeout=3)
    job = body.to_code_execution_job()
    assert (job.code, dict(job.injected_variables), job.returned_variable_names, job.timeout_seconds) == (
        "x",
        {"a": 1},
        ("x",),
        3,
    )


def test_result_becomes_the_wire_format():
    result = CodeExecutionResult(
        request_id="r1",
        status=ExecutionStatus.ERROR,
        timing=ExecutionTiming(1.5, 2.5),
        execution_count=4,
        stdout_text="out",
        last_expression_value="42",
        rich_outputs=(RichOutput(RichOutputType.DISPLAY_DATA, {"text/html": "<b>"}),),
        error=ErrorDetails("ValueError", "bad", ("line",)),
        returned_variables={"x": 1},
    )
    body = ExecuteResponseBody.from_execution_result(result).model_dump(mode="json")
    assert (body["status"], body["result"], body["stdout"], body["variables"]) == ("error", "42", "out", {"x": 1})
    assert body["error"] == {"ename": "ValueError", "evalue": "bad", "traceback": ["line"]}
    assert body["outputs"] == [{"type": "display_data", "data": {"text/html": "<b>"}, "metadata": {}}]
    assert body["timing"] == {"queued_ms": 1.5, "run_ms": 2.5}


def test_status_report_and_file_become_the_wire_format(fixed_now):
    status = KernelStatusBody.from_status_report(KernelStatusReport(True, True, 3, fixed_now, 7, 1, "boom"))
    assert (status.alive, status.busy, status.waiting_requests, status.restarts, status.startup_error) == (
        True,
        True,
        3,
        1,
        "boom",
    )
    stored = WorkspaceFileBody.from_stored_file(StoredWorkspaceFile("a.py", "/ws/a.py", 3, fixed_now))
    assert (stored.path, stored.location, stored.size) == ("a.py", "/ws/a.py", 3)


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize(
    "fields",
    [{}, {"code": ""}, {"code": "1", "extra": 1}, {"code": "1", "timeout": 0}],
    ids=["no-code", "empty-code", "extra-field", "zero-timeout"],
)
def test_invalid_request_body_is_rejected(fields):
    with pytest.raises(ValidationError):
        ExecuteRequestBody(**fields)


def test_bad_variable_name_is_rejected_when_building_the_job():
    with pytest.raises(InvalidJobError, match="identifiers"):
        ExecuteRequestBody(code="1", variables={"not valid": 1}).to_code_execution_job()
