import pytest

from exec_server.domain.errors import InvalidJobError
from exec_server.domain.utils import remove_terminal_colors, require_python_identifiers, seconds_to_milliseconds


def test_terminal_colors_are_removed():
    assert remove_terminal_colors("\x1b[31mValueError\x1b[0m: bad") == "ValueError: bad"


def test_plain_text_is_unchanged():
    assert remove_terminal_colors("plain") == "plain"


def test_identifiers_are_accepted():
    require_python_identifiers("variables", ["x", "total_2", "_private"])


def test_non_identifier_is_rejected_naming_the_field():
    with pytest.raises(InvalidJobError, match=r"variables must be valid Python identifiers: \['a b'\]"):
        require_python_identifiers("variables", ["ok", "a b"])


@pytest.mark.parametrize("seconds, milliseconds", [(0, 0), (1.5, 1500), (0.0012345, 1.23)], ids=str)
def test_seconds_become_rounded_milliseconds(seconds, milliseconds):
    assert seconds_to_milliseconds(seconds) == pytest.approx(milliseconds)
