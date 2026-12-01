import pytest

from exec_server.domain.execution_output_collector import ExecutionOutputCollector, remove_terminal_colors
from exec_server.domain.execution_result import OutputStream, RichOutputType


@pytest.fixture
def collector():
    """A collector with room for 20 characters."""
    return ExecutionOutputCollector(maximum_characters=20)


def test_streams_are_collected_separately(collector):
    collector.add_stream_text(OutputStream.STDOUT, "out\n")
    collector.add_stream_text(OutputStream.STDERR, "err\n")
    collector.add_stream_text(OutputStream.STDOUT, "more\n")
    assert (collector.stdout_text, collector.stderr_text) == ("out\nmore\n", "err\n")


def test_execute_result_becomes_the_last_expression_value(collector):
    collector.add_rich_output(RichOutputType.EXECUTE_RESULT, {"text/plain": "42"})
    assert collector.last_expression_value == "42"
    assert collector.rich_outputs[0].output_type == "execute_result"


def test_display_data_is_not_the_last_expression_value(collector):
    collector.add_rich_output(RichOutputType.DISPLAY_DATA, {"text/html": "<b>"})
    assert collector.last_expression_value is None
    assert len(collector.rich_outputs) == 1


def test_recorded_error_has_terminal_colors_removed(collector):
    collector.record_error("ValueError", "bad", ["\x1b[31mValueError\x1b[0m: bad"])
    assert collector.error.traceback_lines == ("ValueError: bad",)


def test_plain_text_is_unchanged_by_color_removal():
    assert remove_terminal_colors("plain") == "plain"


def test_output_exactly_at_the_cap_is_not_truncated(collector):
    collector.add_stream_text(OutputStream.STDOUT, "x" * 20)
    assert collector.output_was_truncated is False


def test_stream_over_the_cap_is_cut_and_flagged(collector):
    collector.add_stream_text(OutputStream.STDOUT, "x" * 25)
    assert collector.stdout_text == "x" * 20
    assert collector.output_was_truncated is True


def test_stream_after_the_cap_is_dropped(collector):
    collector.add_stream_text(OutputStream.STDOUT, "x" * 20)
    collector.add_stream_text(OutputStream.STDERR, "lost")
    assert collector.stderr_text == ""
    assert collector.output_was_truncated is True


def test_rich_output_over_the_cap_is_dropped_whole(collector):
    collector.add_rich_output(RichOutputType.DISPLAY_DATA, {"text/plain": "y" * 50})
    assert collector.rich_outputs == ()
    assert collector.output_was_truncated is True
