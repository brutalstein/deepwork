from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from deepwork.adapters import ClaudeAdapter, CodexAdapter
from deepwork.errors import AdapterError
from deepwork.hook import run
from deepwork.models import EventKind
from deepwork.runtime import process_hook

FIXTURES = Path(__file__).parent / "fixtures" / "hooks"


def _payload(tmp_path: Path, event: str, **values: object) -> dict[str, object]:
    return {
        "hook_event_name": event,
        "cwd": str(tmp_path),
        "session_id": "session-1",
        **values,
    }


@pytest.mark.parametrize("adapter", [CodexAdapter(), ClaudeAdapter()])
def test_current_contract_normalizes_and_preserves_unknown_fields(
    tmp_path: Path,
    adapter: CodexAdapter | ClaudeAdapter,
) -> None:
    event = adapter.normalize(
        _payload(
            tmp_path,
            "PreToolUse",
            tool_name="Read",
            tool_input={"file_path": "README.md"},
            tool_use_id="tool-1",
            future_field={"accepted": True},
        )
    )

    assert event.kind is EventKind.TOOL_REQUESTED
    assert event.tool_name == "Read"
    assert event.raw_extra == {"future_field": {"accepted": True}}


def test_missing_contract_field_is_actionable(tmp_path: Path) -> None:
    payload = _payload(tmp_path, "PreToolUse", tool_name="Read", tool_input={})
    payload.pop("session_id")

    with pytest.raises(AdapterError, match=r"\$\.session_id"):
        CodexAdapter().normalize(payload)


@pytest.mark.parametrize("adapter", [CodexAdapter(), ClaudeAdapter()])
def test_pretool_gate_renders_documented_deny_shape(
    tmp_path: Path,
    adapter: CodexAdapter | ClaudeAdapter,
) -> None:
    process_hook(adapter, _payload(tmp_path, "UserPromptSubmit", prompt="Add a caching endpoint"))

    blocked = process_hook(
        adapter,
        _payload(
            tmp_path,
            "PreToolUse",
            tool_name="apply_patch",
            tool_input={"command": "*** Update File: src/api.py"},
            tool_use_id="tool-2",
        ),
    )
    allowed = process_hook(
        adapter,
        _payload(
            tmp_path,
            "PreToolUse",
            tool_name="Read",
            tool_input={"file_path": "src/api.py"},
            tool_use_id="tool-3",
        ),
    )

    specific = blocked["hookSpecificOutput"]
    assert specific["hookEventName"] == "PreToolUse"
    assert specific["permissionDecision"] == "deny"
    assert "DW_IMPLEMENTATION_PREREQUISITES" in specific["permissionDecisionReason"]
    assert allowed == {}


def test_stop_loop_ends_turn_without_marking_complete(tmp_path: Path) -> None:
    adapter = CodexAdapter()
    process_hook(adapter, _payload(tmp_path, "UserPromptSubmit", prompt="Add an API integration"))
    stop = _payload(tmp_path, "Stop", stop_hook_active=False, last_assistant_message="Done")

    first = process_hook(adapter, stop)
    second = process_hook(adapter, stop)
    protected = process_hook(adapter, stop)

    assert first["decision"] == "block"
    assert second["decision"] == "block"
    assert "DW_STOP_LOOP_PROTECTED" in protected["systemMessage"]


def test_hook_entrypoint_reports_malformed_json() -> None:
    stdout = io.StringIO()

    code = run("codex", io.StringIO("{"), stdout)
    response = json.loads(stdout.getvalue())

    assert code == 1
    assert response["systemMessage"].startswith("DeepWork hook error:")


def test_pretool_state_failure_is_fail_closed(tmp_path: Path) -> None:
    adapter = CodexAdapter()
    process_hook(adapter, _payload(tmp_path, "UserPromptSubmit", prompt="Add an API integration"))
    task_file = next((tmp_path / ".deepwork" / "tasks").glob("*/task.json"))
    task_file.write_text("{", encoding="utf-8")
    request = _payload(
        tmp_path,
        "PreToolUse",
        tool_name="apply_patch",
        tool_input={"command": "*** Update File: src/api.py"},
    )
    stdout = io.StringIO()

    code = run("codex", io.StringIO(json.dumps(request)), stdout)
    response = json.loads(stdout.getvalue())

    assert code == 0
    assert response["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "DW_HOOK_ERROR" in response["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.parametrize(
    ("host", "adapter"),
    [("codex", CodexAdapter()), ("claude", ClaudeAdapter())],
)
def test_golden_hook_contract_fixtures(
    host: str,
    adapter: CodexAdapter | ClaudeAdapter,
    tmp_path: Path,
) -> None:
    expected_events = {
        "session_start.json": EventKind.SESSION_STARTED,
        "user_prompt_submit.json": EventKind.TASK_SUBMITTED,
        "pre_tool_use.json": EventKind.TOOL_REQUESTED,
        "post_tool_use.json": EventKind.TOOL_COMPLETED,
        "stop.json": EventKind.AGENT_STOPPING,
    }
    for filename, expected in expected_events.items():
        payload = json.loads((FIXTURES / host / filename).read_text(encoding="utf-8"))
        payload["cwd"] = str(tmp_path)
        assert adapter.normalize(payload).kind is expected
