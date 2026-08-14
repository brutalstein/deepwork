"""JSON-on-stdin hook entry point used by Codex and Claude Code."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, TextIO

from .adapters import ClaudeAdapter, CodexAdapter, HostAdapter
from .errors import DeepWorkError
from .runtime import process_hook


def run(host: str, stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int:
    if host not in {"codex", "claude"}:
        raise ValueError(f"Unsupported hook host: {host}")
    adapter: HostAdapter = CodexAdapter() if host == "codex" else ClaudeAdapter()
    payload: Any = None
    try:
        payload = json.load(stdin)
        if not isinstance(payload, dict):
            raise ValueError("hook JSON root must be an object")
        response = process_hook(adapter, payload)
    except (DeepWorkError, OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        response, code = _error_response(payload, exc)
        json.dump(response, stdout, ensure_ascii=False)
        stdout.write("\n")
        return code
    json.dump(response, stdout, ensure_ascii=False, separators=(",", ":"))
    stdout.write("\n")
    return 0


def _error_response(payload: Any, error: Exception) -> tuple[dict[str, Any], int]:
    message = f"DeepWork hook error: {error}"
    event_name = payload.get("hook_event_name") if isinstance(payload, dict) else None
    if event_name == "PreToolUse":
        return (
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": f"[DW_HOOK_ERROR] {message}",
                }
            },
            0,
        )
    return {"systemMessage": message}, 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", choices=("codex", "claude"), required=True)
    args = parser.parse_args(argv)
    return run(args.host)


if __name__ == "__main__":
    raise SystemExit(main())
