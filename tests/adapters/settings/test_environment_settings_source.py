from pathlib import Path

import pytest

from exec_server.adapters.settings.environment_settings_source import EnvironmentVariablesSettingsSource
from exec_server.domain.errors import ConfigError

# --- success --------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw_value, expected", [("1", True), ("TRUE", True), ("yes", True), ("off", False), ("0", False)], ids=str
)
def test_true_false_words_are_understood(raw_value, expected):
    source = EnvironmentVariablesSettingsSource({"KERNEL_AUTORELOAD": raw_value})
    assert source.load_setting_values() == {"kernel_autoreload": expected}


def test_numbers_and_paths_are_converted():
    environment = {"TCP_PORT": " 9000 ", "QUEUE_TIMEOUT": "2.5", "WORKSPACE_DIR": "/ws"}
    values = EnvironmentVariablesSettingsSource(environment).load_setting_values()
    assert values == {"tcp_port": 9000, "queue_timeout": 2.5, "workspace_dir": Path("/ws")}


def test_comma_separated_lists_become_tuples():
    environment = {"ENABLED_SERVERS": "http, tcp,,udp", "KERNEL_PRELOAD_MODULES": "my_library"}
    values = EnvironmentVariablesSettingsSource(environment).load_setting_values()
    assert values == {"enabled_servers": ("http", "tcp", "udp"), "kernel_preload_modules": ("my_library",)}


def test_text_is_kept_exactly():
    code = "import math\nimport json"
    source = EnvironmentVariablesSettingsSource({"KERNEL_STARTUP_CODE": code})
    assert source.load_setting_values() == {"kernel_startup_code": code}


def test_empty_variables_count_as_unset():
    assert EnvironmentVariablesSettingsSource({"API_KEY": "", "HTTP_PORT": "  "}).load_setting_values() == {}


def test_lower_case_and_unrelated_variables_are_ignored():
    assert EnvironmentVariablesSettingsSource({"http_port": "1", "PATH": "/bin"}).load_setting_values() == {}


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize(
    "environment, message",
    [
        ({"MAX_QUEUE_SIZE": "lots"}, "MAX_QUEUE_SIZE must be an integer"),
        ({"INTERRUPT_GRACE": "soon"}, "INTERRUPT_GRACE must be a number"),
        ({"KERNEL_AUTORELOAD": "maybe"}, "KERNEL_AUTORELOAD must be true/false"),
    ],
    ids=["int", "float", "bool"],
)
def test_badly_written_value_raises(environment, message):
    with pytest.raises(ConfigError, match=message):
        EnvironmentVariablesSettingsSource(environment).load_setting_values()
