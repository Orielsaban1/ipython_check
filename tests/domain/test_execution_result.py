import dataclasses

import pytest

from exec_server.domain.execution_result import (
    CodeExecutionResult,
    ExecutionStatus,
    ExecutionTiming,
    KernelStatusReport,
)


def test_execution_status_values_are_the_wire_strings():
    assert [status.value for status in ExecutionStatus] == ["ok", "error", "timeout", "kernel_died"]


def test_execution_result_defaults_are_empty():
    result = CodeExecutionResult("r1", ExecutionStatus.OK, ExecutionTiming(0, 1))
    assert (result.stdout_text, result.stderr_text, result.last_expression_value, result.rich_outputs) == (
        "",
        "",
        None,
        (),
    )
    assert result.error is None and result.output_was_truncated is False


def test_kernel_status_report_has_no_startup_error_by_default():
    report = KernelStatusReport(True, False, 0, None, 0, 0)
    assert report.startup_error is None


def test_execution_result_cannot_be_changed_after_creation():
    result = CodeExecutionResult("r1", ExecutionStatus.OK, ExecutionTiming(0, 0))
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.stdout_text = "changed"  # type: ignore[misc]
    assert result.stdout_text == ""
