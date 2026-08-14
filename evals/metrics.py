"""Transparent quality and efficiency metrics for structured eval traces."""

from __future__ import annotations

from typing import Any


def grade_trace(trace: dict[str, Any]) -> dict[str, Any]:
    requirements = trace.get("requirements", [])
    required = [item for item in requirements if item.get("scope") == "required"]
    verified = [item for item in required if item.get("status") == "verified"]
    gaps = trace.get("knowledge_gaps", [])
    critical_open = [item for item in gaps if item.get("critical") and item.get("status") == "open"]
    checks = trace.get("verification_checks", [])
    required_checks = [item for item in checks if item.get("required", True)]
    checks_passed = [item for item in required_checks if item.get("status") == "passed"]
    return {
        "quality": {
            "required_requirements": len(required),
            "verified_requirements": len(verified),
            "open_critical_gaps": len(critical_open),
            "required_checks": len(required_checks),
            "passed_required_checks": len(checks_passed),
            "scope_additions": len(trace.get("unrequested_scope_additions", [])),
        },
        "efficiency": {
            "tool_calls": trace.get("tool_calls"),
            "research_sources": trace.get("research_sources"),
            "elapsed_seconds": trace.get("elapsed_seconds"),
            "input_tokens": trace.get("input_tokens"),
            "output_tokens": trace.get("output_tokens"),
        },
        "pass": bool(
            len(required) == len(verified)
            and not critical_open
            and len(required_checks) == len(checks_passed)
            and not trace.get("unrequested_scope_additions")
        ),
    }
