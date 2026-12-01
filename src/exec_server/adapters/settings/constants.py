"""Constants for reading settings from files and the environment."""

from __future__ import annotations

from pathlib import Path
from typing import Final

TRUE_WORDS: Final = frozenset({"1", "true", "yes", "on"})
FALSE_WORDS: Final = frozenset({"0", "false", "no", "off"})
LIST_SEPARATOR: Final = ","  # ENABLED_SERVERS=http,tcp

#: Keys starting with this are comments in a JSON config file.
COMMENT_KEY_PREFIX: Final = "_"
CONFIG_FILE_ENCODING: Final = "utf-8"
ENVIRONMENT_SOURCE_NAME: Final = "environment variables"
#: The one setting whose relative value is resolved against the config file's folder.
WORKSPACE_SETTING: Final = "workspace_dir"

#: How each setting type is described in error messages.
EXPECTED_VALUE_DESCRIPTION: Final[dict[type, str]] = {
    bool: "true/false",
    int: "an integer",
    float: "a number",
    str: "a string",
    Path: "a path string",
    tuple: "a list of strings",
}
