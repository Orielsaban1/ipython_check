"""What a fresh kernel runs every time it starts or restarts."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class KernelStartupPlan:
    """How to prepare a fresh kernel.

    * ``workspace_directory`` goes on ``sys.path`` so uploaded modules can be imported.
    * ``enable_autoreload`` turns on IPython's ``%autoreload 2`` so edited modules reload.
    * ``preloaded_module_names`` are imported once per kernel, so every request can use them
      (e.g. ``my_library`` -> requests can call ``my_library.run()``).
    * ``extra_startup_code`` is the user's own code (e.g. common imports).
    """

    workspace_directory: str
    enable_autoreload: bool = True
    preloaded_module_names: tuple[str, ...] = ()
    extra_startup_code: str = ""
    timeout_seconds: float = 60.0

    def build_startup_code(self) -> str:
        lines = [
            "import sys as _sys",
            f"if {self.workspace_directory!r} not in _sys.path:",
            f"    _sys.path.insert(0, {self.workspace_directory!r})",
            "del _sys",
        ]
        if self.enable_autoreload:
            lines += ["%load_ext autoreload", "%autoreload 2"]
        lines += [f"import {module_name}" for module_name in self.preloaded_module_names]
        if self.extra_startup_code.strip():
            lines.append(self.extra_startup_code)
        return "\n".join(lines)
