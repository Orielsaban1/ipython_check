"""Real-resource fixtures for adapter tests (temp folders, a real kernel)."""

from __future__ import annotations

import json

import pytest

from exec_server.adapters.storage.local_disk_workspace_storage import LocalDiskWorkspaceStorage


@pytest.fixture
def workspace_root(tmp_path):
    """An empty workspace folder on disk."""
    root = tmp_path / "workspace"
    root.mkdir()
    return root


@pytest.fixture
def local_disk_storage(workspace_root):
    """LocalDiskWorkspaceStorage over workspace_root."""
    return LocalDiskWorkspaceStorage(workspace_root)


@pytest.fixture
def write_config_file(tmp_path):
    """Write a JSON value (or raw text) to a config file and return its path."""

    def _write(content, file_name="config.json"):
        path = tmp_path / file_name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path

    return _write


@pytest.fixture
async def jupyter_kernel(workspace_root):
    """A started real IPython kernel; skipped when jupyter_client/ipykernel are not installed."""
    pytest.importorskip("jupyter_client", reason="jupyter_client not installed")
    pytest.importorskip("ipykernel", reason="ipykernel not installed")
    from exec_server.adapters.kernel.jupyter_ipython_kernel import JupyterIPythonKernel

    kernel = JupyterIPythonKernel("python3", workspace_root, startup_timeout_seconds=60, alive_check_seconds=0.2)
    await kernel.start_kernel()
    yield kernel
    # Teardown runs after the test finishes
    await kernel.stop_kernel()
