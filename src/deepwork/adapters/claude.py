"""Claude Code hook contract adapter."""

from __future__ import annotations

from typing import Any

from ..models import GateDecision, NormalizedEvent
from .base import HostAdapter


class ClaudeAdapter(HostAdapter):
    host = "claude"

    def render_decision(self, event: NormalizedEvent, decision: GateDecision) -> dict[str, Any]:
        if decision.allowed:
            return (
                {"systemMessage": self.reason(decision)} if decision.status == "incomplete" else {}
            )
        reason = self.reason(decision)
        if event.hook_event_name == "PreToolUse":
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        if event.hook_event_name in {"Stop", "UserPromptSubmit"}:
            return {"decision": "block", "reason": reason}
        return {"systemMessage": reason}
