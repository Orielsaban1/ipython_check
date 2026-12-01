"""The package's public API: what users may import, and how it behaves as a library."""

import logging
import re

import pytest

import exec_server


def test_version_is_semantic():
    assert re.fullmatch(r"\d+\.\d+\.\d+", exec_server.__version__)


def test_all_lists_exactly_the_lazy_public_names():
    assert set(exec_server.__all__) == {"__version__", *exec_server.PUBLIC_API}


def test_unknown_attribute_raises():
    with pytest.raises(AttributeError, match="no attribute 'nope'"):
        exec_server.nope  # noqa: B018


def test_everything_in_all_is_importable():
    missing = [name for name in exec_server.__all__ if not hasattr(exec_server, name)]
    assert missing == []


def test_public_api_offers_the_entry_points():
    entry_points = {
        "ExecServer",
        "run",
        "serve",
        "Settings",
        "SocketServer",
        "ServerKind",
        "load_settings_from_all_sources",
    }
    assert entry_points <= set(exec_server.__all__)


def test_importing_the_library_does_not_configure_logging():
    package_logger = logging.getLogger("exec_server")
    assert any(isinstance(handler, logging.NullHandler) for handler in package_logger.handlers)
    assert not any(
        isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.NullHandler)
        for handler in package_logger.handlers
    )


def test_errors_share_one_base_class():
    assert issubclass(exec_server.ServerBindError, exec_server.ExecServerError)
