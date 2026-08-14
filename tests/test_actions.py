from __future__ import annotations

from pathlib import Path

import pytest

from deepwork.actions import classify_action, classify_command, classify_path
from deepwork.models import ActionKind, EventKind, NormalizedEvent


@pytest.mark.parametrize(
    "command",
    [
        "rtk git status --short",
        "git diff && ruff check .",
        "python -m pytest tests",
        "uv run pytest",
    ],
)
def test_read_only_and_verification_commands_are_safe(command: str) -> None:
    assert classify_command(command) is ActionKind.COMMAND_SAFE


@pytest.mark.parametrize(
    "command",
    [
        "git status | rm -rf .",
        "cat source > output",
        "git status $(touch marker)",
        "git reset --hard HEAD",
        "python deploy.py",
        "npm install package",
    ],
)
def test_shell_mutation_and_injection_are_never_safe(command: str) -> None:
    assert classify_command(command) is ActionKind.COMMAND_MUTATING


def test_write_paths_are_classified_by_scope(tmp_path: Path) -> None:
    assert classify_path("tests/test_api.py", tmp_path) is ActionKind.TEST_WRITE
    assert classify_path("pyproject.toml", tmp_path) is ActionKind.CONFIG_WRITE
    assert classify_path(".deepwork/tasks/a/task.json", tmp_path) is ActionKind.STATE_WRITE
    assert classify_path("src/deepwork/api.py", tmp_path) is ActionKind.SOURCE_CODE_WRITE


def test_unknown_mutating_mcp_tool_is_conservative(tmp_path: Path) -> None:
    event = NormalizedEvent(
        kind=EventKind.TOOL_REQUESTED,
        host="codex",
        session_id="s1",
        cwd=tmp_path,
        hook_event_name="PreToolUse",
        tool_name="mcp__github__create_issue",
    )

    assert classify_action(event) is ActionKind.COMMAND_MUTATING


@pytest.mark.parametrize(
    ("tool_name", "tool_input", "expected"),
    [
        ("mcp__docs__search", {}, ActionKind.RESEARCH),
        ("exec_command", {"cmd": "git status"}, ActionKind.COMMAND_SAFE),
        ("exec_command", {"cmd": 3}, ActionKind.UNKNOWN),
        ("write", {"file_path": "tests/new.py"}, ActionKind.TEST_WRITE),
        ("write", {}, ActionKind.UNKNOWN),
        ("unknown", {}, ActionKind.UNKNOWN),
    ],
)
def test_tool_action_variants(
    tmp_path: Path,
    tool_name: str,
    tool_input: dict[str, object],
    expected: ActionKind,
) -> None:
    event = NormalizedEvent(
        kind=EventKind.TOOL_REQUESTED,
        host="codex",
        session_id="s1",
        cwd=tmp_path,
        hook_event_name="PreToolUse",
        tool_name=tool_name,
        tool_input=tool_input,
    )

    assert classify_action(event) is expected


@pytest.mark.parametrize(
    "command",
    [
        "git show HEAD",
        "cargo test",
        "npm lint",
        "python --version",
        "deepwork status",
        "uv tree",
    ],
)
def test_supported_safe_command_families(command: str) -> None:
    assert classify_command(command) is ActionKind.COMMAND_SAFE
