"""Typed, validated settings, and how settings sources are merged into them.

Sources are applied in order and later ones win. The usual order (built in
``container.build_settings_sources``) is::

    built-in defaults  <  JSON config file  <  environment variables
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any, Final

from exec_server.domain.errors import ConfigError
from exec_server.domain.execution_limits import ExecutionLimits
from exec_server.domain.server_kind import ServerKind
from exec_server.interfaces.settings_source import SettingsSource

VALID_LOG_LEVELS: Final = frozenset({"critical", "error", "warning", "info", "debug", "trace"})
LOWEST_PORT: Final = 0  # 0 = let the operating system pick a free port
HIGHEST_PORT: Final = 65_535
BYTES_PER_MEGABYTE: Final = 1024 * 1024
#: A TCP request line or JSON job file may hold the code plus this much room for variables.
SOCKET_MESSAGE_SIZE_PER_CODE_CHARACTER: Final = 4
SOCKET_MESSAGE_ENVELOPE_BYTES: Final = 64 * 1024


@dataclass(frozen=True, slots=True)
class Settings:
    # Servers: which ones run, and where they listen
    enabled_servers: tuple[str, ...] = tuple(ServerKind)
    bind_host: str = "127.0.0.1"
    http_port: int = 8000
    tcp_port: int = 8001
    udp_port: int = 8002
    log_level: str = "info"
    api_key: str = ""  # if set, every request must carry it

    # Kernel
    kernel_name: str = "python3"
    workspace_dir: Path = Path("./workspace")
    kernel_startup_timeout: float = 60.0
    kernel_autoreload: bool = True
    kernel_preload_modules: tuple[str, ...] = ()  # imported in every fresh kernel, e.g. ("my_library",)
    kernel_startup_code: str = ""

    # Execution limits
    exec_timeout_default: float = 30.0
    exec_timeout_max: float = 600.0
    interrupt_grace: float = 5.0
    max_queue_size: int = 100
    queue_timeout: float = 300.0
    max_output_chars: int = 1_000_000
    max_code_chars: int = 1_000_000

    # Uploads
    max_upload_mb: int = 100

    def __post_init__(self) -> None:
        object.__setattr__(self, "workspace_dir", Path(self.workspace_dir).expanduser().resolve())
        object.__setattr__(self, "log_level", self.log_level.lower())
        object.__setattr__(self, "enabled_servers", tuple(name.strip().lower() for name in self.enabled_servers))
        problems = find_settings_problems(self)
        if problems:
            raise ConfigError("Invalid settings:\n  - " + "\n  - ".join(problems))

    @property
    def maximum_upload_bytes(self) -> int:
        return self.max_upload_mb * BYTES_PER_MEGABYTE

    @property
    def maximum_socket_message_bytes(self) -> int:
        """Largest TCP request line (or JSON job file) accepted: the code plus room for variables."""
        return self.max_code_chars * SOCKET_MESSAGE_SIZE_PER_CODE_CHARACTER + SOCKET_MESSAGE_ENVELOPE_BYTES

    def build_execution_limits(self) -> ExecutionLimits:
        return ExecutionLimits(
            default_timeout_seconds=self.exec_timeout_default,
            maximum_timeout_seconds=self.exec_timeout_max,
            interrupt_grace_seconds=self.interrupt_grace,
            maximum_output_characters=self.max_output_chars,
            maximum_code_characters=self.max_code_chars,
        )

    def to_public_dict(self) -> dict[str, Any]:
        """JSON-friendly copy for display, with the API key hidden."""
        data = asdict(self)
        data["workspace_dir"] = str(self.workspace_dir)
        data["enabled_servers"] = list(self.enabled_servers)
        data["kernel_preload_modules"] = list(self.kernel_preload_modules)
        data["api_key"] = "***" if self.api_key else ""
        return data


PYTHON_TYPE_BY_ANNOTATION: dict[str, type] = {
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "Path": Path,
    "tuple[str, ...]": tuple,
}

#: Setting name -> the Python type its value must have (tuple means a tuple of strings).
SETTING_VALUE_TYPES: dict[str, type] = {f.name: PYTHON_TYPE_BY_ANNOTATION[str(f.type)] for f in fields(Settings)}


def merge_settings_sources(sources: Sequence[SettingsSource]) -> Settings:
    """Apply ``sources`` in order (later wins) on top of the defaults. Raises ``ConfigError``."""
    values: dict[str, Any] = {}
    for source in sources:
        values.update(source.load_setting_values())
    return Settings(**values)


def find_settings_problems(s: Settings) -> list[str]:
    """Every reason ``s`` is invalid (empty when it is fine)."""
    problems: list[str] = []
    for name in ("http_port", "tcp_port", "udp_port"):
        if not LOWEST_PORT <= getattr(s, name) <= HIGHEST_PORT:
            problems.append(f"{name} must be {LOWEST_PORT}-{HIGHEST_PORT}, got {getattr(s, name)}")
    unknown_servers = [name for name in s.enabled_servers if name not in set(ServerKind)]
    if unknown_servers:
        problems.append(
            f"enabled_servers has unknown server(s) {unknown_servers}; available: {[k.value for k in ServerKind]}"
        )
    bad_modules = [m for m in s.kernel_preload_modules if not all(part.isidentifier() for part in m.split("."))]
    if bad_modules:
        problems.append(f"kernel_preload_modules must be module names like 'pkg.module', got {bad_modules}")
    if not s.enabled_servers:
        problems.append("enabled_servers must name at least one server")
    if s.log_level not in VALID_LOG_LEVELS:
        problems.append(f"log_level must be one of {sorted(VALID_LOG_LEVELS)}, got {s.log_level!r}")
    for name in ("kernel_startup_timeout", "exec_timeout_default", "exec_timeout_max", "queue_timeout"):
        if getattr(s, name) <= 0:
            problems.append(f"{name} must be > 0")
    for name in ("max_queue_size", "max_output_chars", "max_code_chars", "max_upload_mb"):
        if getattr(s, name) < 1:
            problems.append(f"{name} must be >= 1")
    if s.interrupt_grace < 0:
        problems.append("interrupt_grace must be >= 0")
    if s.exec_timeout_default > s.exec_timeout_max:
        problems.append(
            f"exec_timeout_default ({s.exec_timeout_default}) must not exceed exec_timeout_max ({s.exec_timeout_max})"
        )
    return problems
