import pytest

from exec_server.domain.errors import InvalidJobError
from exec_server.domain.kernel_cell import ExpressionResult
from exec_server.domain.variable_transfer import (
    build_variable_injection_code,
    build_variable_readback_expressions,
    decode_returned_variables,
)


def test_injection_code_sets_globals_when_executed():
    namespace: dict = {}
    exec(build_variable_injection_code({"name": "héllo wörld", "numbers": [1, 2], "quote": 'it\'s "fine"'}), namespace)
    assert (namespace["name"], namespace["numbers"], namespace["quote"]) == ("héllo wörld", [1, 2], 'it\'s "fine"')


def test_injecting_an_unserialisable_value_raises():
    with pytest.raises(InvalidJobError, match="JSON-serialisable"):
        build_variable_injection_code({"bad": object()})


def test_readback_expression_json_encodes_the_variable():
    assert eval(build_variable_readback_expressions(["x"])["x"], {"x": [1, 2]}) == "[1, 2]"


def test_readback_falls_back_to_repr_for_non_json_objects():
    assert eval(build_variable_readback_expressions(["x"])["x"], {"x": {1, 2}}) == '"{1, 2}"'


def test_returned_values_are_decoded():
    values, errors = decode_returned_variables({"x": ExpressionResult(True, text=repr("[1, 2]"))}, ["x"])
    assert (values, errors) == ({"x": [1, 2]}, {})


def test_failed_expression_is_reported_as_an_error():
    values, errors = decode_returned_variables({"x": ExpressionResult(False, error_message="NameError: x")}, ["x"])
    assert (values, errors) == ({}, {"x": "NameError: x"})


def test_missing_expression_is_reported_as_not_evaluated():
    values, errors = decode_returned_variables({}, ["x"])
    assert values == {}
    assert "not evaluated" in errors["x"]


def test_undecodable_text_is_reported_as_an_error():
    values, errors = decode_returned_variables({"x": ExpressionResult(True, text="not a repr")}, ["x"])
    assert values == {}
    assert errors["x"].startswith("could not decode value")
