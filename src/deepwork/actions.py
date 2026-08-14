"""Conservative action classification without executing inspected input."""

from __future__ import annotations

import re
import shlex
from pathlib import Path, PurePosixPath
from typing import Any

from .models import ActionKind, NormalizedEvent

_READ_TOOLS = {"read", "glob", "grep", "ls", "view", "view_image", "codegraph_explore"}
_RESEARCH_MARKERS = ("websearch", "webfetch", "browser", "docs", "search", "fetch", "github_fetch")
_WRITE_TOOLS = {"write", "edit", "apply_patch", "multiedit", "notebookedit"}
_MUTATING_MARKERS = ("create", "update", "delete", "remove", "send", "post", "merge", "push")
_TEST_DIRS = {"test", "tests", "spec", "specs", "__tests__"}
_CONFIG_NAMES = {"pyproject.toml", "package.json", "cargo.toml", "go.mod", "dockerfile", "makefile"}
_CONFIG_SUFFIXES = {".toml", ".yaml", ".yml", ".ini", ".cfg", ".lock"}
_DANGEROUS_PROGRAMS = {
    "rm",
    "rmdir",
    "del",
    "erase",
    "remove-item",
    "format",
    "mkfs",
    "dd",
    "shutdown",
    "reboot",
    "kill",
    "taskkill",
    "git-clean",
    "git-reset",
}


def _path_from_input(tool_name: str, tool_input: dict[str, Any]) -> str | None:
    for key in ("file_path", "path", "notebook_path"):
        value = tool_input.get(key)
        if isinstance(value, str) and value:
            return value
    if tool_name.casefold() == "apply_patch":
        command = tool_input.get("command")
        if isinstance(command, str):
            match = re.search(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", command, re.MULTILINE)
            if match:
                return match.group(1).strip()
    return None


def classify_path(path_value: str, cwd: Path) -> ActionKind:
    normalized = path_value.replace("\\", "/")
    path = PurePosixPath(normalized)
    lowered_parts = {part.casefold() for part in path.parts}
    if ".deepwork" in lowered_parts:
        return ActionKind.STATE_WRITE
    if lowered_parts & _TEST_DIRS:
        return ActionKind.TEST_WRITE
    name = path.name.casefold()
    if (
        name in _CONFIG_NAMES
        or path.suffix.casefold() in _CONFIG_SUFFIXES
        or ".github" in lowered_parts
    ):
        return ActionKind.CONFIG_WRITE
    try:
        resolved = (
            (cwd / path_value).resolve(strict=False)
            if not Path(path_value).is_absolute()
            else Path(path_value).resolve(strict=False)
        )
        state_root = (cwd / ".deepwork").resolve(strict=False)
        if resolved.is_relative_to(state_root):
            return ActionKind.STATE_WRITE
    except (OSError, ValueError):
        return ActionKind.UNKNOWN
    return ActionKind.SOURCE_CODE_WRITE


def _tokens(segment: str) -> list[str]:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return []


def _safe_segment(segment: str) -> bool:
    tokens = _tokens(segment.strip())
    if not tokens:
        return False
    while tokens and tokens[0].casefold() in {"rtk", "command", "env"}:
        tokens.pop(0)
    if not tokens:
        return False
    program = Path(tokens[0]).name.casefold().removesuffix(".exe")
    args = [item.casefold() for item in tokens[1:]]
    if program in {
        "rg",
        "grep",
        "ls",
        "dir",
        "cat",
        "type",
        "get-content",
        "get-childitem",
        "pwd",
        "where",
        "which",
    }:
        return True
    if program == "git":
        return bool(
            args and args[0] in {"status", "diff", "log", "show", "branch", "rev-parse", "ls-files"}
        )
    if program in {"pytest", "ruff", "mypy"}:
        return True
    if program in {"npm", "pnpm", "yarn"}:
        return bool(args and args[0] in {"test", "lint", "check"})
    if program == "cargo":
        return bool(args and args[0] in {"test", "check", "clippy", "build"})
    if program in {"python", "python3", "py"}:
        return args == ["--version"] or (
            len(args) >= 2 and args[0] == "-m" and args[1] in {"pytest", "ruff", "mypy"}
        )
    if program == "uv":
        return bool(
            args
            and args[0] in {"run", "tree", "version"}
            and not any(item in {"add", "remove", "sync"} for item in args)
        )
    if program == "deepwork":
        return bool(
            args and args[0] in {"status", "validate", "explain", "gate", "advance", "init"}
        )
    return False


def classify_command(command: str) -> ActionKind:
    lowered = command.casefold()
    if any(
        marker in lowered
        for marker in ("git reset --hard", "git clean -", "remove-item", "rm -rf", "del /")
    ):
        return ActionKind.COMMAND_MUTATING
    if re.search(r"(?:>>?|<|`|\$\()", command):
        return ActionKind.COMMAND_MUTATING
    segments = [item for item in re.split(r"(?:&&|\|\||\||;|\r?\n)", command) if item.strip()]
    if segments and all(_safe_segment(item) for item in segments):
        return ActionKind.COMMAND_SAFE
    first = _tokens(segments[0] if segments else command)
    if first:
        program = Path(first[0]).name.casefold().removesuffix(".exe")
        if program in _DANGEROUS_PROGRAMS:
            return ActionKind.COMMAND_MUTATING
    return ActionKind.COMMAND_MUTATING


def classify_action(event: NormalizedEvent) -> ActionKind:
    name = (event.tool_name or "").casefold()
    compact_name = name.replace("_", "")
    if name in _READ_TOOLS or any(name.endswith(f"__{item}") for item in _READ_TOOLS):
        return ActionKind.READ
    if any(marker in compact_name for marker in _RESEARCH_MARKERS):
        return ActionKind.RESEARCH
    if name in {"bash", "powershell", "shell", "exec_command"}:
        command = event.tool_input.get("command", event.tool_input.get("cmd", ""))
        return classify_command(command) if isinstance(command, str) else ActionKind.UNKNOWN
    if name in _WRITE_TOOLS:
        path = _path_from_input(name, event.tool_input)
        return classify_path(path, event.cwd) if path else ActionKind.UNKNOWN
    if name.startswith("mcp__") and any(marker in name for marker in _MUTATING_MARKERS):
        return ActionKind.COMMAND_MUTATING
    return ActionKind.UNKNOWN
