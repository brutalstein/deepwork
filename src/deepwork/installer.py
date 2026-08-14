"""Idempotent, ownership-aware host installation."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import __version__
from .errors import InvalidStateError, UnsafePathError

_EVENTS = ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop")


@dataclass(frozen=True, slots=True)
class InstallPaths:
    host: str
    scope: str
    root: Path
    skill: Path
    config: Path
    receipt: Path


def resolve_paths(host: str, scope: str, repo_root: Path) -> InstallPaths:
    if host not in {"codex", "claude"}:
        raise ValueError(f"Unsupported host: {host}")
    if scope not in {"user", "project"}:
        raise ValueError(f"Unsupported installation scope: {scope}")
    if scope == "user":
        root = (Path.home() / (".codex" if host == "codex" else ".claude")).resolve()
        skill = (
            Path.home() / ".agents" / "skills" / "deepwork"
            if host == "codex"
            else root / "skills" / "deepwork"
        )
    else:
        root = (repo_root / (".codex" if host == "codex" else ".claude")).resolve()
        skill = (
            repo_root / ".agents" / "skills" / "deepwork"
            if host == "codex"
            else root / "skills" / "deepwork"
        )
    config = root / ("hooks.json" if host == "codex" else "settings.json")
    return InstallPaths(
        host=host,
        scope=scope,
        root=root,
        skill=skill.resolve(strict=False),
        config=config,
        receipt=root / "deepwork-install.json",
    )


def install(host: str, scope: str, repo_root: Path, *, repair: bool = False) -> dict[str, Any]:
    paths = resolve_paths(host, scope, repo_root)
    source = Path(__file__).parent / "resources" / "portable-skill"
    if not (source / "SKILL.md").is_file():
        raise InvalidStateError(f"Packaged DeepWork skill is missing: {source}")
    config = _read_optional_json(paths.config) or {}
    handler = _handler(host)
    handlers = _merge_handlers(config, handler)
    paths.root.mkdir(parents=True, exist_ok=True)
    paths.skill.parent.mkdir(parents=True, exist_ok=True)

    source_hash = _tree_hash(source)
    existing_receipt = _read_optional_json(paths.receipt)
    if paths.skill.exists():
        existing_hash = _tree_hash(paths.skill)
        owned_hash = existing_receipt.get("skill_hash") if existing_receipt else None
        if existing_hash != source_hash and not (repair and existing_hash == owned_hash):
            raise InvalidStateError(
                f"Refusing to overwrite modified skill at {paths.skill}. "
                "Move it aside or remove it explicitly before reinstalling."
            )
        if existing_hash != source_hash:
            _remove_owned_tree(paths.skill, paths.skill.parent)
            shutil.copytree(source, paths.skill)
    else:
        shutil.copytree(source, paths.skill)

    _atomic_json(paths.config, config)
    receipt = {
        "schema_version": 1,
        "deepwork_version": __version__,
        "host": host,
        "scope": scope,
        "installed_at": datetime.now(UTC).isoformat(),
        "skill_path": str(paths.skill),
        "skill_hash": source_hash,
        "hook_config_path": str(paths.config),
        "handlers": handlers,
    }
    _atomic_json(paths.receipt, receipt)
    return {
        "status": "installed",
        "host": host,
        "scope": scope,
        "skill": str(paths.skill),
        "hooks": str(paths.config),
        "receipt": str(paths.receipt),
    }


def uninstall(host: str, scope: str, repo_root: Path) -> dict[str, Any]:
    paths = resolve_paths(host, scope, repo_root)
    receipt = _read_optional_json(paths.receipt)
    if receipt is None:
        return {"status": "not_installed", "host": host, "scope": scope, "warnings": []}
    warnings: list[str] = []
    config = _read_optional_json(paths.config)
    if config is not None:
        removed, changed = _remove_handlers(config, receipt.get("handlers", []))
        if changed:
            _atomic_json(paths.config, config)
        expected = len(receipt.get("handlers", []))
        if removed != expected:
            warnings.append("One or more hook handlers changed; modified entries were preserved.")

    expected_skill_hash = receipt.get("skill_hash")
    if paths.skill.is_dir() and _tree_hash(paths.skill) == expected_skill_hash:
        _remove_owned_tree(paths.skill, paths.skill.parent)
    elif paths.skill.exists():
        warnings.append(f"Modified skill was preserved at {paths.skill}.")

    if warnings:
        _atomic_json(paths.receipt, receipt | {"uninstall_warnings": warnings})
    else:
        paths.receipt.unlink(missing_ok=True)
    return {"status": "uninstalled", "host": host, "scope": scope, "warnings": warnings}


def installation_status(host: str, scope: str, repo_root: Path) -> dict[str, Any]:
    paths = resolve_paths(host, scope, repo_root)
    receipt = _read_optional_json(paths.receipt)
    skill_ok = bool(
        receipt and paths.skill.is_dir() and _tree_hash(paths.skill) == receipt.get("skill_hash")
    )
    config = _read_optional_json(paths.config)
    installed_handlers = receipt.get("handlers", []) if receipt else []
    present = _count_handlers(config or {}, installed_handlers)
    return {
        "host": host,
        "scope": scope,
        "installed": receipt is not None,
        "skill": "ok" if skill_ok else "missing_or_modified",
        "hooks": "ok" if present == len(installed_handlers) and present else "missing_or_modified",
        "config": str(paths.config),
        "receipt": str(paths.receipt),
    }


def _handler(host: str) -> dict[str, Any]:
    posix = f"{shlex.quote(sys.executable)} -m deepwork.hook --host {host}"
    windows = subprocess.list2cmdline([sys.executable, "-m", "deepwork.hook", "--host", host])
    handler: dict[str, Any] = {"type": "command", "command": posix}
    if host == "codex":
        handler["commandWindows"] = windows
    elif os.name == "nt":
        handler["command"] = windows
    return handler


def _merge_handlers(config: dict[str, Any], handler: dict[str, Any]) -> list[dict[str, Any]]:
    hooks = config.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise InvalidStateError("Host config $.hooks must be an object")
    owned: list[dict[str, Any]] = []
    for event in _EVENTS:
        groups = hooks.setdefault(event, [])
        if not isinstance(groups, list):
            raise InvalidStateError(f"Host config $.hooks.{event} must be an array")
        entry = {"hooks": [dict(handler)]}
        signature = _json_hash(entry)
        if not any(isinstance(item, dict) and _json_hash(item) == signature for item in groups):
            groups.append(entry)
        owned.append({"event": event, "hash": signature})
    return owned


def _remove_handlers(
    config: dict[str, Any],
    handlers: list[dict[str, Any]],
) -> tuple[int, bool]:
    hooks = config.get("hooks")
    if not isinstance(hooks, dict):
        return 0, False
    removed = 0
    changed = False
    for owned in handlers:
        event, expected_hash = owned.get("event"), owned.get("hash")
        groups = hooks.get(event)
        if not isinstance(groups, list):
            continue
        kept = []
        for group in groups:
            if isinstance(group, dict) and _json_hash(group) == expected_hash:
                removed += 1
                changed = True
            else:
                kept.append(group)
        if kept:
            hooks[event] = kept
        else:
            hooks.pop(event, None)
    if not hooks:
        config.pop("hooks", None)
    return removed, changed


def _count_handlers(config: dict[str, Any], handlers: list[dict[str, Any]]) -> int:
    hooks = config.get("hooks")
    if not isinstance(hooks, dict):
        return 0
    count = 0
    for owned in handlers:
        groups = hooks.get(owned.get("event"), [])
        if isinstance(groups, list) and any(
            isinstance(group, dict) and _json_hash(group) == owned.get("hash") for group in groups
        ):
            count += 1
    return count


def _remove_owned_tree(path: Path, allowed_parent: Path) -> None:
    resolved = path.resolve(strict=False)
    parent = allowed_parent.resolve(strict=False)
    if resolved.parent != parent or resolved.name != "deepwork":
        raise UnsafePathError(f"Refusing to remove unexpected installation path: {resolved}")
    shutil.rmtree(resolved)


def _tree_hash(path: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted(candidate for candidate in path.rglob("*") if candidate.is_file()):
        digest.update(item.relative_to(path).as_posix().encode())
        digest.update(b"\0")
        digest.update(item.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _json_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def _read_optional_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidStateError(f"Cannot read host JSON config {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise InvalidStateError(f"Host JSON config root must be an object: {path}")
    return value


def _atomic_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.deepwork-{os.getpid()}.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    try:
        temporary.write_text(payload, encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
