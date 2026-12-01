from pathlib import Path

import pytest

from exec_server.adapters.settings.json_file_settings_source import JsonFileSettingsSource
from exec_server.domain.errors import ConfigError

# --- success --------------------------------------------------------------------


def test_whole_numbers_become_floats_where_needed(write_config_file):
    values = JsonFileSettingsSource(write_config_file({"exec_timeout_default": 5})).load_setting_values()
    assert values["exec_timeout_default"] == 5.0 and type(values["exec_timeout_default"]) is float


def test_lists_become_tuples(write_config_file):
    path = write_config_file({"enabled_servers": ["tcp", "udp"], "kernel_preload_modules": ["my_library"]})
    values = JsonFileSettingsSource(path).load_setting_values()
    assert values == {"enabled_servers": ("tcp", "udp"), "kernel_preload_modules": ("my_library",)}


def test_keys_starting_with_underscore_are_ignored(write_config_file):
    assert JsonFileSettingsSource(write_config_file({"_comment": "hi", "tcp_port": 1})).load_setting_values() == {
        "tcp_port": 1
    }


def test_relative_workspace_is_relative_to_the_config_file(write_config_file, tmp_path):
    path = write_config_file({"workspace_dir": "ws"}, file_name="conf/config.json")
    assert JsonFileSettingsSource(path).load_setting_values()["workspace_dir"] == tmp_path / "conf" / "ws"


def test_absolute_workspace_is_kept(write_config_file):
    values = JsonFileSettingsSource(write_config_file({"workspace_dir": "/data"})).load_setting_values()
    assert values["workspace_dir"] == Path("/data")


def test_missing_optional_file_gives_no_values(tmp_path):
    assert JsonFileSettingsSource(tmp_path / "none.json", file_is_required=False).load_setting_values() == {}


def test_shipped_config_file_is_valid():
    shipped_config = Path(__file__).resolve().parents[3] / "config" / "config.json"
    assert JsonFileSettingsSource(shipped_config).load_setting_values()["http_port"] == 8000


# --- failure --------------------------------------------------------------------


def test_missing_required_file_raises(tmp_path):
    with pytest.raises(ConfigError, match="Config file not found"):
        JsonFileSettingsSource(tmp_path / "none.json").load_setting_values()


def test_unknown_key_raises_and_lists_the_valid_settings(write_config_file):
    with pytest.raises(ConfigError, match=r"unknown setting\(s\) \['prot'\].*Valid settings"):
        JsonFileSettingsSource(write_config_file({"prot": 8000})).load_setting_values()


def test_invalid_json_raises_with_line_and_column(write_config_file):
    with pytest.raises(ConfigError, match="invalid JSON at line 1, column"):
        JsonFileSettingsSource(write_config_file('{"http_port": 8000,}')).load_setting_values()


def test_top_level_list_raises(write_config_file):
    with pytest.raises(ConfigError, match="must be a JSON object"):
        JsonFileSettingsSource(write_config_file([1, 2])).load_setting_values()


@pytest.mark.parametrize(
    "content, message",
    [
        ({"http_port": "8000"}, "'http_port' must be an integer"),
        ({"http_port": True}, "'http_port' must be an integer"),
        ({"http_port": 1.5}, "'http_port' must be an integer"),
        ({"kernel_autoreload": "yes"}, "must be true/false"),
        ({"exec_timeout_default": "slow"}, "must be a number"),
        ({"exec_timeout_default": False}, "must be a number"),
        ({"api_key": 123}, "must be a string"),
        ({"workspace_dir": 5}, "must be a path string"),
        ({"enabled_servers": "http"}, "must be a list of strings"),
        ({"enabled_servers": ["http", 1]}, "must be a list of strings"),
    ],
    ids=[
        "str-int",
        "bool-int",
        "float-int",
        "str-bool",
        "str-float",
        "bool-float",
        "int-str",
        "int-path",
        "str-list",
        "mixed-list",
    ],
)
def test_wrongly_typed_value_raises(write_config_file, content, message):
    with pytest.raises(ConfigError, match=message):
        JsonFileSettingsSource(write_config_file(content)).load_setting_values()
