from exec_server.domain.constants import (
    MILLISECONDS_PER_SECOND,
    NOT_EVALUATED_AFTER_ERROR,
    NOT_EVALUATED_UNFINISHED_RUN,
    TERMINAL_COLOR_CODES,
)


def test_color_pattern_matches_ansi_escape_sequences():
    assert TERMINAL_COLOR_CODES.findall("\x1b[1;31mred\x1b[0m") == ["\x1b[1;31m", "\x1b[0m"]


def test_not_evaluated_messages_explain_the_reason():
    assert "error" in NOT_EVALUATED_AFTER_ERROR and "did not finish" in NOT_EVALUATED_UNFINISHED_RUN


def test_milliseconds_per_second():
    assert MILLISECONDS_PER_SECOND == 1000
