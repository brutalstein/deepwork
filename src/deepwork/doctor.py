"""Installation and runtime diagnostics."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .config import load_config
from .errors import DeepWorkError
from .installer import installation_status
from .state import TaskStore

_SUPPORTED = {
    "codex": ((0, 146, 0), (0, 200, 0)),
    "claude": ((2, 1, 157), (3, 0, 0)),
}


def run_doctor(repo_root: Path, host: str = "all", scope: str = "user") -> dict[str, Any]:
    checks: list[dict[str, str]] = [
        {"name": "Core package", "status": "ok", "detail": f"DeepWork {__version__}"},
        {"name": "Python", "status": "ok", "detail": sys.version.split()[0]},
    ]
    try:
        config = load_config(repo_root)
        store = TaskStore(repo_root, config.state_dir)
        store.ensure_base()
        checks.append({"name": "Config", "status": "ok", "detail": config.mode})
        checks.append({"name": "State directory", "status": "ok", "detail": str(store.root)})
    except DeepWorkError as exc:
        checks.append({"name": "Config/state", "status": "error", "detail": str(exc)})

    hosts = ("codex", "claude") if host == "all" else (host,)
    for name in hosts:
        executable = shutil.which(name)
        version = _version(executable) if executable else "not found on PATH"
        supported = executable is not None and _supported(name, version)
        checks.append(
            {
                "name": f"{name.title()} host",
                "status": "ok" if supported else "warning",
                "detail": version if not executable else f"{version} ({_range_label(name)})",
            }
        )
        status = installation_status(name, scope, repo_root)
        checks.append(
            {
                "name": f"{name.title()} skill",
                "status": "ok" if status["skill"] == "ok" else "warning",
                "detail": status["skill"],
            }
        )
        checks.append(
            {
                "name": f"{name.title()} hooks",
                "status": "ok" if status["hooks"] == "ok" else "warning",
                "detail": status["hooks"],
            }
        )
    return {
        "status": "error" if any(item["status"] == "error" for item in checks) else "ok",
        "checks": checks,
    }


def _version(executable: str) -> str:
    try:
        # `executable` comes from shutil.which for a fixed host name, never user input.
        result = subprocess.run(  # noqa: S603
            [executable, "--version"],
            capture_output=True,
            check=False,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"version check failed: {exc}"
    return (result.stdout or result.stderr).strip().splitlines()[0]


def _supported(host: str, value: str) -> bool:
    match = re.search(r"\b(\d+)\.(\d+)\.(\d+)\b", value)
    if match is None:
        return False
    version = tuple(int(item) for item in match.groups())
    minimum, maximum = _SUPPORTED[host]
    return minimum <= version < maximum


def _range_label(host: str) -> str:
    minimum, maximum = _SUPPORTED[host]
    lower = ".".join(str(item) for item in minimum)
    upper = ".".join(str(item) for item in maximum)
    return f"tested contract: >={lower}, <{upper}"
