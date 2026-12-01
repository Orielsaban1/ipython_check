"""Settings from environment variables: each setting name in UPPER case.

Examples: ``EXEC_TIMEOUT_DEFAULT=60``, ``KERNEL_AUTORELOAD=false``,
``ENABLED_SERVERS=http,tcp`` (comma-separated list).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from exec_server.adapters.settings.constants import ENVIRONMENT_SOURCE_NAME
from exec_server.adapters.settings.utils import convert_environment_text
from exec_server.settings import SETTING_VALUE_TYPES


class EnvironmentVariablesSettingsSource:
    def __init__(self, environment: Mapping[str, str]) -> None:
        self._environment = environment

    def describe_source(self) -> str:
        return ENVIRONMENT_SOURCE_NAME

    def load_setting_values(self) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for setting_name, expected_type in SETTING_VALUE_TYPES.items():
            raw_value = self._environment.get(setting_name.upper())
            if raw_value is not None and raw_value.strip():  # empty variables count as unset
                values[setting_name] = convert_environment_text(setting_name.upper(), raw_value, expected_type)
        return values
