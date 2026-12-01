import sys

import pytest

from exec_server.domain.kernel_startup_plan import KernelStartupPlan


def test_startup_code_adds_the_workspace_to_sys_path_once():
    code = KernelStartupPlan(workspace_directory="/ws-test", enable_autoreload=False).build_startup_code()
    original_sys_path = list(sys.path)
    try:
        exec(code, {})
        exec(code, {})
        assert sys.path.count("/ws-test") == 1
    finally:
        sys.path[:] = original_sys_path


def test_startup_code_imports_preloaded_modules():
    code = KernelStartupPlan(
        "/ws", enable_autoreload=False, preloaded_module_names=("json", "os.path")
    ).build_startup_code()
    namespace: dict = {}
    original_sys_path = list(sys.path)
    try:
        exec(code, namespace)
    finally:
        sys.path[:] = original_sys_path
    assert "json" in namespace and "os" in namespace


def test_startup_code_enables_autoreload_when_asked():
    assert "%autoreload 2" in KernelStartupPlan("/ws", enable_autoreload=True).build_startup_code()


def test_startup_code_skips_autoreload_when_off():
    assert "%autoreload" not in KernelStartupPlan("/ws", enable_autoreload=False).build_startup_code()


def test_startup_code_ends_with_the_users_code():
    assert KernelStartupPlan("/ws", extra_startup_code="x = 1").build_startup_code().endswith("x = 1")


def test_blank_user_code_is_ignored():
    code = KernelStartupPlan("/ws", enable_autoreload=False, extra_startup_code="  \n").build_startup_code()
    assert code.endswith("del _sys")


def test_preloading_a_missing_module_raises_when_run():
    code = KernelStartupPlan("/ws", enable_autoreload=False, preloaded_module_names=("no_such_module_xyz",))
    original_sys_path = list(sys.path)
    try:
        with pytest.raises(ModuleNotFoundError, match="no_such_module_xyz"):
            exec(code.build_startup_code(), {})
    finally:
        sys.path[:] = original_sys_path
