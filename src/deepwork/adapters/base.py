"""Shared adapter validation with no host-policy decisions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from ..errors import AdapterError
from ..models import EventKind, GateDecision, NormalizedEvent

_EVENT_KINDS = {
    "SessionStart": EventKind.SESSION_STARTED,
    "UserPromptSubmit": EventKind.TASK_SUBMITTED,
    "PreToolUse": EventKind.TOOL_REQUESTED,
    "PostToolUse": EventKind.TOOL_COMPLETED,
    "Stop": EventKind.AGENT_STOPPING,
}


class HostAdapter(ABC):
    """Normalize one host contract and render portable gate decisions."""

    host: str

    def normalize(self, payload: dict[str, Any]) -> NormalizedEvent:
        event_name = self._required_string(payload, "hook_event_name")
        try:
            kind = _EVENT_KINDS[event_name]
        except KeyError as exc:
            supported = ", ".join(_EVENT_KINDS)
            raise AdapterError(
                f"Unsupported {self.host} hook event {event_name!r}; expected {supported}"
            ) from exc
        cwd_value = self._required_string(payload, "cwd")
        session_id = self._required_string(payload, "session_id")
        tool_input = payload.get("tool_input", {})
        if not isinstance(tool_input, dict):
            raise AdapterError(f"{self.host} payload $.tool_input must be an object")
        known = {
            "hook_event_name",
            "cwd",
            "session_id",
            "prompt",
            "permission_mode",
            "tool_name",
            "tool_use_id",
            "tool_input",
            "tool_response",
            "stop_hook_active",
            "last_assistant_message",
        }
        return NormalizedEvent(
            kind=kind,
            host=self.host,
            session_id=session_id,
            cwd=Path(cwd_value).resolve(strict=False),
            hook_event_name=event_name,
            prompt=self._optional_string(payload, "prompt"),
            permission_mode=self._optional_string(payload, "permission_mode"),
            tool_name=self._optional_string(payload, "tool_name"),
            tool_use_id=self._optional_string(payload, "tool_use_id"),
            tool_input=tool_input,
            tool_response=payload.get("tool_response"),
            stop_hook_active=payload.get("stop_hook_active") is True,
            last_assistant_message=self._optional_string(payload, "last_assistant_message"),
            raw_extra={key: value for key, value in payload.items() if key not in known},
        )

    @staticmethod
    def _required_string(payload: dict[str, Any], key: str) -> str:
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            raise AdapterError(f"Hook payload $.{key} must be a non-empty string")
        return value

    @staticmethod
    def _optional_string(payload: dict[str, Any], key: str) -> str | None:
        value = payload.get(key)
        if value is None:
            return None
        if not isinstance(value, str):
            raise AdapterError(f"Hook payload $.{key} must be a string when present")
        return value

    @abstractmethod
    def render_decision(self, event: NormalizedEvent, decision: GateDecision) -> dict[str, Any]:
        """Render a portable gate decision using the host's documented fields."""

    def render_context(self, event_name: str, context: str) -> dict[str, Any]:
        return {
            "hookSpecificOutput": {
                "hookEventName": event_name,
                "additionalContext": context,
            }
        }

    @staticmethod
    def reason(decision: GateDecision) -> str:
        details = ""
        if decision.missing:
            details = " Missing: " + "; ".join(decision.missing)
        remediation = ""
        if decision.remediation:
            remediation = " Next: " + "; ".join(decision.remediation)
        return f"[{decision.code}] {decision.summary}{details}{remediation}"
