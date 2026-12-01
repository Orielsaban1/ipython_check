"""SettingsSource that returns fixed values (or fails), for tests."""

from __future__ import annotations

from typing import Any

from exec_server.domain.errors import ConfigError


class FakeSettingsSource:
    def __init__(
        self, values: dict[str, Any] | None = None, error_message: str | None = None, source_name: str = "fake"
    ) -> None:
        self._values = values or {}
        self._error_message = error_message
        self._source_name = source_name

    def describe_source(self) -> str:
        return self._source_name

    def load_setting_values(self) -> dict[str, Any]:
        if self._error_message is not None:
            raise ConfigError(f"{self._source_name}: {self._error_message}")
        return dict(self._values)
