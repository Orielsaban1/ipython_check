"""Settings from a JSON file.

The file is a flat object whose keys are setting names::

    {"http_port": 8000, "enabled_servers": ["http", "tcp"], "_comment": "keys starting with _ are ignored"}
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from exec_server.adapters.settings.constants import COMMENT_KEY_PREFIX, CONFIG_FILE_ENCODING, WORKSPACE_SETTING
from exec_server.adapters.settings.utils import convert_json_value, describe_expected_type, has_expected_json_type
from exec_server.domain.errors import ConfigError
from exec_server.settings import SETTING_VALUE_TYPES


class JsonFileSettingsSource:
    def __init__(self, config_file_path: Path, file_is_required: bool = True) -> None:
        self._config_file_path = config_file_path
        self._file_is_required = file_is_required

    def describe_source(self) -> str:
        return str(self._config_file_path)

    def load_setting_values(self) -> dict[str, Any]:
        if not self._config_file_path.is_file():
            if self._file_is_required:
                raise ConfigError(f"Config file not found: {self._config_file_path}")
            return {}
        raw_values = self._read_json_object()
        values = {
            name: self._convert_value(name, value)
            for name, value in raw_values.items()
            if not name.startswith(COMMENT_KEY_PREFIX)
        }
        # A relative workspace_dir is relative to the config file, not to the current directory.
        workspace = values.get(WORKSPACE_SETTING)
        if isinstance(workspace, Path) and not workspace.is_absolute():
            values[WORKSPACE_SETTING] = self._config_file_path.parent / workspace
        return values

    def _read_json_object(self) -> dict[str, Any]:
        path = self._config_file_path
        try:
            data = json.loads(path.read_text(encoding=CONFIG_FILE_ENCODING))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"{path}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from None
        except OSError as exc:
            raise ConfigError(f"Cannot read config file {path}: {exc}") from None
        if not isinstance(data, dict):
            raise ConfigError(f"{path}: the top level must be a JSON object {{...}}")
        unknown_names = sorted(
            name for name in data if not name.startswith(COMMENT_KEY_PREFIX) and name not in SETTING_VALUE_TYPES
        )
        if unknown_names:
            raise ConfigError(
                f"{path}: unknown setting(s) {unknown_names}. Valid settings: {sorted(SETTING_VALUE_TYPES)}"
            )
        return data

    def _convert_value(self, name: str, value: Any) -> Any:
        expected_type = SETTING_VALUE_TYPES[name]
        if not has_expected_json_type(value, expected_type):
            description = describe_expected_type(expected_type)
            raise ConfigError(f"{self._config_file_path}: '{name}' must be {description}, got {json.dumps(value)}")
        return convert_json_value(value, expected_type)
