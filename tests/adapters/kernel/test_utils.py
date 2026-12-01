"""Translating Jupyter messages into domain objects (no kernel needed)."""

from exec_server.adapters.kernel.utils import (
    copy_output_to_collector,
    is_idle_status,
    no_reply_content,
    parent_message_id,
    to_cell_reply,
    to_expression_result,
)
from exec_server.domain.execution_output_collector import ExecutionOutputCollector

# --- success --------------------------------------------------------------------


def test_parent_message_id_is_read_from_the_parent_header():
    assert parent_message_id({"parent_header": {"msg_id": "m1"}}) == "m1"


def test_idle_status_marks_the_end_of_a_cell():
    assert is_idle_status("status", {"execution_state": "idle"})
    assert not is_idle_status("status", {"execution_state": "busy"})
    assert not is_idle_status("stream", {"execution_state": "idle"})


def test_stream_rich_output_and_error_are_copied():
    collector = ExecutionOutputCollector(10_000)
    copy_output_to_collector("stream", {"name": "stderr", "text": "warn\n"}, collector)
    copy_output_to_collector("execute_result", {"data": {"text/plain": "42"}, "metadata": {}}, collector)
    copy_output_to_collector("error", {"ename": "ValueError", "evalue": "bad", "traceback": ["tb"]}, collector)
    assert (collector.stderr_text, collector.last_expression_value) == ("warn\n", "42")
    assert collector.error.exception_name == "ValueError"


def test_update_display_data_counts_as_display_data():
    collector = ExecutionOutputCollector(1000)
    copy_output_to_collector("update_display_data", {"data": {"text/html": "<b>"}}, collector)
    assert collector.rich_outputs[0].output_type == "display_data"


def test_ok_reply_carries_count_and_expressions():
    reply = to_cell_reply(
        {
            "status": "ok",
            "execution_count": 4,
            "user_expressions": {"x": {"status": "ok", "data": {"text/plain": "'1'"}}},
        }
    )
    assert (reply.succeeded, reply.execution_count, reply.expression_results["x"].text) == (True, 4, "'1'")


# --- failure --------------------------------------------------------------------


def test_other_messages_are_ignored():
    collector = ExecutionOutputCollector(1000)
    copy_output_to_collector("execute_input", {"code": "1"}, collector)
    assert (collector.stdout_text, collector.rich_outputs, collector.error) == ("", (), None)


def test_error_reply_carries_the_exception():
    reply = to_cell_reply({"status": "error", "ename": "ZeroDivisionError", "evalue": "division by zero"})
    assert not reply.succeeded
    assert (reply.error.exception_name, reply.error.exception_message) == ("ZeroDivisionError", "division by zero")


def test_aborted_reply_is_named_aborted():
    assert to_cell_reply({"status": "aborted"}).error.exception_name == "Aborted"


def test_failed_expression_explains_why():
    result = to_expression_result({"status": "error", "ename": "NameError", "evalue": "x"})
    assert (result.succeeded, result.error_message) == (False, "NameError: x")


def test_missing_reply_is_reported_as_an_error():
    assert to_cell_reply(no_reply_content()).error.exception_name == "NoReply"
