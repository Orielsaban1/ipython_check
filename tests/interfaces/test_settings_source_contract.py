import pytest

from exec_server.domain.errors import ConfigError


def test_loaded_values_have_the_right_types(any_settings_source):
    values = any_settings_source.load_setting_values()
    assert values == {"http_port": 9000, "kernel_autoreload": False, "enabled_servers": ("tcp",)}
    assert type(values["http_port"]) is int


def test_source_describes_itself(any_settings_source):
    assert any_settings_source.describe_source()


def test_wrongly_typed_value_raises(any_invalid_settings_source):
    with pytest.raises(ConfigError, match=r"(?i)http_port"):
        any_invalid_settings_source.load_setting_values()
