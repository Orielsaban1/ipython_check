"""Port: a place settings come from."""

from __future__ import annotations

from typing import Any, Protocol


class SettingsSource(Protocol):
    """Supplies some settings.

    Contract:
    * ``load_setting_values`` returns only the settings this source sets,
      keyed by setting name, with values already of the right Python type (see
      ``exec_server.settings.SETTING_VALUE_TYPES``). An empty dict is valid.
    * Unknown names and wrongly typed values raise ``ConfigError`` whose
      message names the setting.
    """

    def describe_source(self) -> str: ...

    def load_setting_values(self) -> dict[str, Any]: ...
