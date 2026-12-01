from pathlib import Path

import pytest

from exec_server.domain.errors import ConfigError
from exec_server.settings import SETTING_VALUE_TYPES, Settings, merge_settings_sources

# --- success --------------------------------------------------------------------


def test_defaults_run_all_three_servers():
    settings = Settings()
    assert settings.enabled_servers == ("http", "tcp", "udp")
    assert (settings.http_port, settings.tcp_port, settings.udp_port) == (8000, 8001, 8002)


def test_later_sources_override_earlier_ones(make_settings_source):
    settings = merge_settings_sources(
        [make_settings_source({"tcp_port": 1, "udp_port": 2}), make_settings_source({"tcp_port": 3})]
    )
    assert (settings.tcp_port, settings.udp_port) == (3, 2)


def test_no_sources_gives_the_defaults():
    assert merge_settings_sources([]) == Settings()


def test_server_names_and_log_level_are_normalised():
    settings = Settings(enabled_servers=(" TCP ", "Udp"), log_level="DEBUG")
    assert (settings.enabled_servers, settings.log_level) == (("tcp", "udp"), "debug")


def test_workspace_becomes_an_absolute_path():
    assert Settings(workspace_dir=Path("ws")).workspace_dir.is_absolute()


def test_execution_limits_come_from_the_settings():
    limits = Settings(exec_timeout_default=7, exec_timeout_max=9, max_code_chars=11).build_execution_limits()
    assert (limits.default_timeout_seconds, limits.maximum_timeout_seconds, limits.maximum_code_characters) == (
        7,
        9,
        11,
    )


def test_public_dict_hides_the_api_key_and_is_json_friendly():
    data = Settings(api_key="secret", kernel_preload_modules=("my_library",)).to_public_dict()
    assert data["api_key"] == "***"
    assert (data["enabled_servers"], data["kernel_preload_modules"]) == (["http", "tcp", "udp"], ["my_library"])
    assert isinstance(data["workspace_dir"], str)


def test_preload_modules_accept_dotted_names():
    assert Settings(kernel_preload_modules=("my_library", "pkg.sub")).kernel_preload_modules == (
        "my_library",
        "pkg.sub",
    )


def test_every_setting_has_a_known_value_type():
    assert set(SETTING_VALUE_TYPES.values()) <= {str, int, float, bool, Path, tuple}


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"http_port": 70000}, "http_port must be 0-65535"),
        ({"tcp_port": -1}, "tcp_port must be 0-65535"),
        ({"enabled_servers": ()}, "enabled_servers must name at least one server"),
        ({"log_level": "loud"}, "log_level must be one of"),
        ({"exec_timeout_default": 100, "exec_timeout_max": 10}, "must not exceed exec_timeout_max"),
        ({"max_queue_size": 0}, "max_queue_size must be >= 1"),
        ({"queue_timeout": 0}, "queue_timeout must be > 0"),
        ({"interrupt_grace": -1}, "interrupt_grace must be >= 0"),
        ({"kernel_preload_modules": ("not a module",)}, "kernel_preload_modules must be module names"),
    ],
    ids=[
        "http-port",
        "tcp-port",
        "no-servers",
        "log-level",
        "timeouts",
        "queue-size",
        "queue-timeout",
        "grace",
        "preload",
    ],
)
def test_invalid_value_is_rejected(overrides, message):
    with pytest.raises(ConfigError, match=message):
        Settings(**overrides)


def test_all_problems_are_reported_together():
    with pytest.raises(ConfigError, match=r"(?s)http_port.*max_queue_size"):
        Settings(http_port=99999, max_queue_size=0)


def test_failing_source_stops_the_merge(make_settings_source):
    with pytest.raises(ConfigError, match="broken: bad value"):
        merge_settings_sources(
            [
                make_settings_source({"tcp_port": 1}),
                make_settings_source(error_message="bad value", source_name="broken"),
            ]
        )
