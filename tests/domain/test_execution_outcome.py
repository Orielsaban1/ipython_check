from exec_server.domain.constants import NOT_EVALUATED_UNFINISHED_RUN
from exec_server.domain.execution_outcome import ExecutionOutcome
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.execution_result import ExecutionStatus, ExecutionTiming, OutputStream
from exec_server.domain.kernel_cell import ExpressionResult, KernelCellReply

TIMING = ExecutionTiming(queued_milliseconds=1, run_milliseconds=2)


def collector_with_output():
    collector = ExecutionOutputCollector(1000)
    collector.add_stream_text(OutputStream.STDOUT, "hi\n")
    return collector


def test_finished_run_becomes_a_full_result(make_job):
    reply = KernelCellReply(True, 3, {"x": ExpressionResult(True, text=repr("[1]"))})
    outcome = ExecutionOutcome(ExecutionStatus.OK, collector_with_output(), reply)
    result = outcome.to_result("r1", make_job(returned_variable_names=("x",)), TIMING)
    assert (result.request_id, result.status, result.execution_count, result.stdout_text) == ("r1", "ok", 3, "hi\n")
    assert (result.returned_variables, result.timing) == ({"x": [1]}, TIMING)


def test_unfinished_run_reports_every_returned_variable_as_not_evaluated(make_job):
    outcome = ExecutionOutcome(ExecutionStatus.TIMEOUT, collector_with_output())
    result = outcome.to_result("r1", make_job(returned_variable_names=("a", "b")), TIMING)
    assert result.returned_variables == {}
    assert result.returned_variable_errors == {"a": NOT_EVALUATED_UNFINISHED_RUN, "b": NOT_EVALUATED_UNFINISHED_RUN}
    assert result.execution_count is None
