"""Explainable hybrid task triage and risk escalation."""

from __future__ import annotations

import re
import uuid
from collections.abc import Mapping

from .models import ResearchLevel, RiskLevel, TaskProfile

_SIGNALS: tuple[tuple[ResearchLevel, str, tuple[str, ...]], ...] = (
    (
        ResearchLevel.SAFETY_CRITICAL,
        "complexity:safety-critical",
        (
            "autonomous driving",
            "medical device",
            "safety-critical",
            "flight control",
            "robotics safety",
        ),
    ),
    (
        ResearchLevel.ARCHITECTURE,
        "complexity:architecture",
        (
            "production platform",
            "multi-tenant",
            "high availability",
            "distributed orchestration",
            "transaction system",
            "architecture",
        ),
    ),
    (
        ResearchLevel.SUBSYSTEM,
        "complexity:subsystem",
        (
            "subsystem",
            "distributed",
            "scheduler",
            "workflow engine",
            "payment orchestration",
            "telemetry layer",
            "job retries",
        ),
    ),
    (
        ResearchLevel.FEATURE,
        "complexity:feature",
        (
            "add authentication",
            "integration",
            "endpoint",
            "rate limiting",
            "caching",
            "database feature",
            "migration",
        ),
    ),
    (
        ResearchLevel.LOCALIZED,
        "complexity:localized",
        ("fix bug", "localized bug", "small refactor", "unit test", "regression"),
    ),
    (
        ResearchLevel.TRIVIAL,
        "complexity:trivial",
        ("typo", "rename variable", "change color", "copyright year", "formatting"),
    ),
)

_ENGINEERING_TERMS = re.compile(
    r"\b(build|design|implement|add|fix|debug|refactor|test|deploy|code|api|database|"
    r"architecture|system|service|integration|payment|transaction|function|class|module|"
    r"package|cli|hook|plugin|skill)\b",
    re.IGNORECASE,
)


def is_engineering_prompt(prompt: str) -> bool:
    return bool(_ENGINEERING_TERMS.search(prompt) or "```" in prompt)


def _default_risk(prompt: str) -> dict[str, RiskLevel]:
    lowered = prompt.casefold()
    risk = {
        "security": RiskLevel.LOW,
        "safety": RiskLevel.LOW,
        "financial": RiskLevel.LOW,
        "privacy": RiskLevel.LOW,
        "data_loss": RiskLevel.LOW,
    }
    if any(
        term in lowered
        for term in ("authentication", "authorization", "api key", "secret", "security")
    ):
        risk["security"] = RiskLevel.MEDIUM
    if any(term in lowered for term in ("payment", "financial", "ledger", "transaction")):
        risk["financial"] = RiskLevel.HIGH
    if any(term in lowered for term in ("personal data", "pii", "health data", "privacy")):
        risk["privacy"] = RiskLevel.HIGH
    if any(term in lowered for term in ("delete data", "destructive migration", "data loss")):
        risk["data_loss"] = RiskLevel.HIGH
    if any(
        term in lowered
        for term in ("autonomous driving", "medical device", "safety-critical", "flight control")
    ):
        risk["safety"] = RiskLevel.HIGH
    return risk


def _risk_floor(risk: Mapping[str, RiskLevel]) -> tuple[ResearchLevel, list[str]]:
    floor = ResearchLevel.TRIVIAL
    reasons: list[str] = []
    if risk.get("safety") == RiskLevel.HIGH:
        floor = ResearchLevel.SAFETY_CRITICAL
        reasons.append("risk:safety-high")
    for name in ("financial", "data_loss"):
        if risk.get(name) == RiskLevel.HIGH and floor < ResearchLevel.ARCHITECTURE:
            floor = ResearchLevel.ARCHITECTURE
            reasons.append(f"risk:{name}-high")
    for name in ("security", "privacy"):
        if risk.get(name) == RiskLevel.HIGH and floor < ResearchLevel.SUBSYSTEM:
            floor = ResearchLevel.SUBSYSTEM
            reasons.append(f"risk:{name}-high")
        elif risk.get(name) == RiskLevel.MEDIUM and floor < ResearchLevel.FEATURE:
            floor = ResearchLevel.FEATURE
            reasons.append(f"risk:{name}-medium")
    return floor, reasons


def classify_task(
    prompt: str,
    *,
    requested_level: int | None = None,
    semantic_level: int | None = None,
    risk_overrides: Mapping[str, str] | None = None,
    max_level: int = 5,
    task_id: str | None = None,
) -> TaskProfile:
    lowered = prompt.casefold()
    heuristic = ResearchLevel.LOCALIZED
    reasons: list[str] = []
    for level, reason, terms in _SIGNALS:
        if any(term in lowered for term in terms):
            heuristic = level
            reasons.append(reason)
            break
    risk = _default_risk(prompt)
    if risk_overrides:
        for name, value in risk_overrides.items():
            risk[name] = RiskLevel(value)
    floor, risk_reasons = _risk_floor(risk)
    reasons.extend(risk_reasons)

    if requested_level is not None:
        selected = ResearchLevel(requested_level)
        reasons.append(f"user:level-{requested_level}")
    else:
        selected = heuristic
        if semantic_level is not None:
            semantic = ResearchLevel(semantic_level)
            if semantic > selected:
                selected = semantic
            reasons.append(f"semantic:level-{semantic_level}")
    if floor > selected:
        selected = floor
        reasons.append(f"risk-floor:level-{int(floor)}")
    if selected > max_level and floor <= ResearchLevel(max_level):
        selected = ResearchLevel(max_level)
        reasons.append(f"config:max-level-{max_level}")

    requires_repo = selected >= ResearchLevel.LOCALIZED
    temporal = (
        "high"
        if any(term in lowered for term in ("current", "latest", "api", "cloud", "codex", "claude"))
        else "low"
    )
    requires_external = selected >= ResearchLevel.SUBSYSTEM or (
        selected >= ResearchLevel.FEATURE and temporal == "high"
    )
    summary = " ".join(prompt.strip().split())[:160] or "Engineering task"
    return TaskProfile(
        task_id=task_id or f"task-{uuid.uuid4().hex[:12]}",
        summary=summary,
        intent=prompt.strip(),
        research_level=selected,
        reason_codes=tuple(dict.fromkeys(reasons or [f"default:level-{int(selected)}"])),
        risk=risk,
        uncertainty="high"
        if selected >= ResearchLevel.SUBSYSTEM
        else "medium"
        if selected >= ResearchLevel.FEATURE
        else "low",
        blast_radius=(
            "system"
            if selected >= ResearchLevel.ARCHITECTURE
            else "subsystem"
            if selected >= ResearchLevel.SUBSYSTEM
            else "feature"
            if selected >= ResearchLevel.FEATURE
            else "local"
        ),
        temporal_sensitivity=temporal,
        requires_external_research=requires_external,
        requires_repo_reconnaissance=requires_repo,
        semantic_review_required=selected >= ResearchLevel.FEATURE and semantic_level is None,
    )
