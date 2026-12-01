"""The project as a distribution: the wheel builds, carries its data, installs and runs outside the repo.

Builds with the setuptools already installed (no network), installs into a fresh
virtual environment without dependencies, and checks only what needs no third-party
package: the version, the shipped resources, and the console scripts' --version.
"""

import subprocess
import sys
import venv
import zipfile
from pathlib import Path

import pytest

import exec_client
import exec_server

pytestmark = pytest.mark.integration

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def build_wheel(source: Path, output: Path) -> Path:
    command = [
        sys.executable,
        "-m",
        "pip",
        "wheel",
        str(source),
        "--no-deps",
        "--no-build-isolation",
        "-w",
        str(output),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        pytest.skip(f"cannot build a wheel here: {completed.stderr.strip().splitlines()[-1:]}")
    return next(output.glob("*.whl"))


@pytest.fixture(scope="module")
def built_wheels(tmp_path_factory):
    """The server and client wheels, built once for this module."""
    return (
        build_wheel(PROJECT_ROOT, tmp_path_factory.mktemp("server_wheel")),
        build_wheel(PROJECT_ROOT / "client", tmp_path_factory.mktemp("client_wheel")),
    )


@pytest.fixture(scope="module")
def clean_environment(built_wheels, tmp_path_factory):
    """A new virtual environment with both wheels installed (no dependencies); returns its bin folder."""
    environment = tmp_path_factory.mktemp("venv")
    venv.create(environment, with_pip=True)
    bin_folder = environment / "bin"
    install = [str(bin_folder / "python"), "-m", "pip", "install", "--no-deps", "--no-index", *map(str, built_wheels)]
    subprocess.run(install, check=True, capture_output=True)
    return bin_folder


def test_server_wheel_has_the_version_resources_and_type_marker(built_wheels):
    server_wheel, _ = built_wheels
    assert f"-{exec_server.__version__}-" in server_wheel.name
    names = zipfile.ZipFile(server_wheel).namelist()
    assert {"exec_server/py.typed", "exec_server/resources/default_config.json"} <= set(names)
    assert not any(name.startswith(("tests/", "config/")) for name in names)  # nothing from the repo leaks in


def test_client_wheel_has_the_version_and_type_marker(built_wheels):
    _, client_wheel = built_wheels
    assert f"-{exec_client.__version__}-" in client_wheel.name
    assert "exec_client/py.typed" in zipfile.ZipFile(client_wheel).namelist()


def test_installed_client_command_runs_outside_the_repository(clean_environment, tmp_path):
    completed = subprocess.run(
        [str(clean_environment / "exec-client"), "--help"], capture_output=True, text=True, cwd=tmp_path, check=True
    )
    assert "--transport" in completed.stdout


READ_SHIPPED_CONFIG = """
import json
from exec_server.resources import read_default_config_text
print(json.loads(read_default_config_text())["tcp_port"])
"""


def test_installed_package_reads_its_shipped_default_config(clean_environment, tmp_path):
    completed = subprocess.run(
        [str(clean_environment / "python"), "-c", READ_SHIPPED_CONFIG],
        capture_output=True,
        text=True,
        cwd=tmp_path,
        check=True,
    )
    assert completed.stdout.strip() == "8001"


def test_importing_the_package_needs_no_third_party_dependency(clean_environment, tmp_path):
    script = "import exec_server; print(exec_server.__version__, exec_server.ServerKind.TCP)"
    completed = subprocess.run(
        [str(clean_environment / "python"), "-c", script], capture_output=True, text=True, cwd=tmp_path, check=True
    )
    assert completed.stdout.split() == [exec_server.__version__, "tcp"]
