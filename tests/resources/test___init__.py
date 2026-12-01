"""The default config file shipped inside the package."""

import json
from pathlib import Path

import pytest

from exec_server.adapters.settings.json_file_settings_source import JsonFileSettingsSource
from exec_server.resources import read_default_config_text, write_default_config
from exec_server.settings import Settings, merge_settings_sources

REPOSITORY_CONFIG = Path(__file__).resolve().parents[2] / "config" / "config.json"


def test_default_config_sets_every_setting_to_its_default(tmp_path):
    path = write_default_config(tmp_path / "config.json")
    settings = merge_settings_sources([JsonFileSettingsSource(path)])
    assert settings == Settings(workspace_dir=settings.workspace_dir)


def test_default_config_names_every_setting():
    keys = {key for key in json.loads(read_default_config_text()) if not key.startswith("_")}
    assert keys == set(Settings.__dataclass_fields__)


def test_repository_config_matches_the_shipped_default():
    assert json.loads(REPOSITORY_CONFIG.read_text()) == json.loads(read_default_config_text())


def test_writing_creates_missing_folders(tmp_path):
    assert write_default_config(tmp_path / "a" / "b" / "config.json").is_file()


def test_existing_file_is_not_overwritten(tmp_path):
    existing = tmp_path / "config.json"
    existing.write_text("mine")
    with pytest.raises(FileExistsError, match="already exists"):
        write_default_config(existing)
    assert existing.read_text() == "mine"


def test_existing_file_is_replaced_when_asked(tmp_path):
    existing = tmp_path / "config.json"
    existing.write_text("mine")
    write_default_config(existing, overwrite=True)
    assert json.loads(existing.read_text())["http_port"] == 8000
