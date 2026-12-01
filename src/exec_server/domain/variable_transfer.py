"""Moving JSON variables into the kernel and back out.

Values go in as base64-encoded JSON (no quoting can break the code) and come
back as ``json.dumps`` output computed inside the kernel, with ``repr`` as the
fallback for objects that aren't JSON-serialisable.
"""

from __future__ import annotations

import ast
import base64
import json
from collections.abc import Mapping, Sequence
from typing import Any

from .constants import NOT_EVALUATED_AFTER_ERROR
from .errors import InvalidJobError
from .kernel_cell import ExpressionResult


def build_variable_injection_code(variables: Mapping[str, Any]) -> str:
    """Python code that puts ``variables`` into the kernel's globals.

    Raises ``InvalidJobError`` if a value is not JSON-serialisable.
    """
    try:
        payload = base64.b64encode(json.dumps(dict(variables)).encode()).decode()
    except (TypeError, ValueError) as exc:
        raise InvalidJobError(f"variables must be JSON-serialisable: {exc}") from None
    return f'globals().update(__import__("json").loads(__import__("base64").b64decode("{payload}")))'


def build_variable_readback_expressions(variable_names: Sequence[str]) -> dict[str, str]:
    """Expressions that JSON-encode each named variable inside the kernel."""
    return {name: f"__import__('json').dumps({name}, default=repr)" for name in variable_names}


def decode_returned_variables(
    expression_results: Mapping[str, ExpressionResult], variable_names: Sequence[str]
) -> tuple[dict[str, Any], dict[str, str]]:
    """Decode read-back results into (values, errors), both keyed by variable name."""
    values: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for name in variable_names:
        result = expression_results.get(name)
        if result is None:
            errors[name] = NOT_EVALUATED_AFTER_ERROR
        elif not result.succeeded or result.text is None:
            errors[name] = result.error_message or "unknown error"
        else:
            try:
                # ``text`` is the repr of a JSON string, e.g. "'[1, 2]'"
                values[name] = json.loads(ast.literal_eval(result.text))
            except (ValueError, SyntaxError, TypeError) as exc:
                errors[name] = f"could not decode value: {exc}"
    return values, errors
