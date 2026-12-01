from pathlib import Path

import pytest

from exec_server.adapters.settings.utils import (
    convert_environment_text,
    convert_json_value,
    describe_expected_type,
    has_expected_json_type,
)
from exec_server.domain.errors import ConfigError

# --- success --------------------------------------------------------------------


@pytest.mark.parametrize(
    "value, expected_type",
    [(True, bool), (3, int), (3, float), (2.5, float), ("x", str), ("/a", Path), (["a", "b"], tuple)],
    ids=["bool", "int", "int-as-float", "float", "str", "path", "list"],
)
def test_matching_json_values_are_accepted(value, expected_type):
    assert has_expected_json_type(value, expected_type)


def test_json_values_become_the_settings_types():
    assert convert_json_value(3, float) == 3.0 and type(convert_json_value(3, float)) is float
    assert convert_json_value(["a"], tuple) == ("a",)
    assert convert_json_value("/ws", Path) == Path("/ws")


@pytest.mark.parametrize(
    "text, expected_type, value",
    [
        ("7", int, 7),
        ("2.5", float, 2.5),
        ("yes", bool, True),
        ("off", bool, False),
        (" /ws ", Path, Path("/ws")),
        ("http, tcp,,", tuple, ("http", "tcp")),
        (" kept as is ", str, " kept as is "),
    ],
    ids=["int", "float", "true", "false", "path", "list", "str"],
)
def test_environment_text_becomes_the_settings_type(text, expected_type, value):
    assert convert_environment_text("NAME", text, expected_type) == value


def test_every_type_has_a_description():
    assert describe_expected_type(tuple) == "a list of strings"


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize(
    "value, expected_type",
    [(True, int), (False, float), ("8000", int), (1.5, int), (["a", 1], tuple), (5, Path)],
    ids=["bool-int", "bool-float", "str-int", "float-int", "mixed-list", "int-path"],
)
def test_mismatched_json_values_are_rejected(value, expected_type):
    assert not has_expected_json_type(value, expected_type)


@pytest.mark.parametrize(
    "text, expected_type, message",
    [("lots", int, "an integer"), ("soon", float, "a number"), ("maybe", bool, "true/false")],
    ids=["int", "float", "bool"],
)
def test_badly_written_environment_text_raises_naming_the_variable(text, expected_type, message):
    with pytest.raises(ConfigError, match=f"Environment variable NAME must be {message}"):
        convert_environment_text("NAME", text, expected_type)
