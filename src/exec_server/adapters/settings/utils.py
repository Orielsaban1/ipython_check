"""Stateless conversion of raw settings values (JSON values, environment text) into typed values."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from exec_server.adapters.settings.constants import (
    EXPECTED_VALUE_DESCRIPTION,
    FALSE_WORDS,
    LIST_SEPARATOR,
    TRUE_WORDS,
)
from exec_server.domain.errors import ConfigError


def has_expected_json_type(value: Any, expected_type: type) -> bool:
    """Whether a decoded JSON value may be used for a setting of ``expected_type``."""
    if isinstance(value, bool):
        return expected_type is bool  # JSON true/false is never accepted as a number
    if expected_type is float:
        return isinstance(value, (int, float))
    if expected_type is Path:
        return isinstance(value, str)
    if expected_type is tuple:
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    return isinstance(value, expected_type)


def convert_json_value(value: Any, expected_type: type) -> Any:
    """A JSON value (already type-checked) as the Python type the setting uses."""
    if expected_type is Path:
        return Path(value)
    if expected_type is tuple:
        return tuple(value)
    return float(value) if expected_type is float else value


def convert_environment_text(variable_name: str, raw_value: str, expected_type: type) -> Any:
    """An environment variable's text as a typed value. Raises ``ConfigError`` naming the variable."""
    if expected_type is str:
        return raw_value
    text = raw_value.strip()
    if expected_type is Path:
        return Path(text)
    if expected_type is tuple:
        return tuple(item.strip() for item in text.split(LIST_SEPARATOR) if item.strip())
    if expected_type is bool:
        word = text.lower()
        if word not in TRUE_WORDS | FALSE_WORDS:
            raise ConfigError(f"Environment variable {variable_name} must be true/false, got {raw_value!r}")
        return word in TRUE_WORDS
    try:
        return int(text) if expected_type is int else float(text)
    except ValueError:
        description = EXPECTED_VALUE_DESCRIPTION[expected_type]
        raise ConfigError(f"Environment variable {variable_name} must be {description}, got {raw_value!r}") from None


def describe_expected_type(expected_type: type) -> str:
    return EXPECTED_VALUE_DESCRIPTION[expected_type]
