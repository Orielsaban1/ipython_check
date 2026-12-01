"""Files shipped inside the package, read with ``importlib.resources`` (works from a wheel or a zip)."""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Final

DEFAULT_CONFIG_RESOURCE: Final = "default_config.json"


def read_default_config_text() -> str:
    """The default config.json, with every setting at its default value."""
    return resources.files(__package__).joinpath(DEFAULT_CONFIG_RESOURCE).read_text(encoding="utf-8")


def write_default_config(destination: Path, overwrite: bool = False) -> Path:
    """Write the default config.json to ``destination``. Raises ``FileExistsError`` unless ``overwrite``."""
    if destination.exists() and not overwrite:
        raise FileExistsError(f"{destination} already exists (use overwrite=True to replace it)")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(read_default_config_text(), encoding="utf-8")
    return destination
