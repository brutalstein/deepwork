"""Artifact requirements and compact, actionable validation."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .errors import DeepWorkError
from .models import Phase, ResearchLevel, TaskProfile, ValidationIssue
from .state import TaskStore


def artifacts_for_phase(phase: Phase, profile: TaskProfile) -> tuple[str, ...]:
    mapping: dict[Phase, tuple[str, ...]] = {
        Phase.REPO_UNDERSTOOD: ("repo-model.json",),
        Phase.DOMAINS_MAPPED: ("domain-map.json",),
        Phase.GAPS_IDENTIFIED: ("knowledge-gaps.json",),
        Phase.RESEARCHED: ("research-manifest.json",),
        Phase.DESIGNED: ("plan.json", "coverage.json"),
        Phase.VERIFYING: ("verification.json",),
    }
    result = list(mapping.get(phase, ()))
    if phase == Phase.RESEARCHED and profile.research_level >= ResearchLevel.ARCHITECTURE:
        result.append("evidence-map.json")
    if phase == Phase.DESIGNED and profile.research_level >= ResearchLevel.SUBSYSTEM:
        result.append("assumptions.json")
    if phase == Phase.DESIGNED and profile.research_level >= ResearchLevel.ARCHITECTURE:
        result.append("risk-analysis.json")
    return tuple(result)


def _require(data: dict[str, Any], key: str, expected: type, issues: list[ValidationIssue]) -> Any:
    if key not in data:
        issues.append(ValidationIssue(f"$.{key}", "is required"))
        return None
    value = data[key]
    if not isinstance(value, expected):
        issues.append(ValidationIssue(f"$.{key}", f"must be {expected.__name__}"))
        return None
    return value


def _enum(value: Any, allowed: set[str], path: str, issues: list[ValidationIssue]) -> None:
    if value not in allowed:
        issues.append(ValidationIssue(path, f"must be one of: {', '.join(sorted(allowed))}"))


def validate_artifact(
    name: str,
    data: dict[str, Any],
    profile: TaskProfile,
    *,
    completion: bool = False,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if data.get("schema_version") != 1:
        issues.append(ValidationIssue("$.schema_version", "must be 1"))
    if data.get("task_id") != profile.task_id:
        issues.append(ValidationIssue("$.task_id", f"must equal {profile.task_id!r}"))

    validators = {
        "repo-model.json": _validate_repo_model,
        "domain-map.json": _validate_domain_map,
        "knowledge-gaps.json": _validate_gaps,
        "research-manifest.json": _validate_research,
        "evidence-map.json": _validate_evidence,
        "coverage.json": _validate_coverage,
        "plan.json": _validate_plan,
        "assumptions.json": _validate_assumptions,
        "risk-analysis.json": _validate_risks,
        "verification.json": _validate_verification,
    }
    validator = validators.get(name)
    if validator is None:
        issues.append(ValidationIssue("$", f"unknown DeepWork artifact: {name}"))
    else:
        validator(data, issues, completion)
    return issues


def validate_phases(
    store: TaskStore,
    profile: TaskProfile,
    phases: Iterable[Phase],
    *,
    completion: bool = False,
) -> list[str]:
    missing: list[str] = []
    for phase in phases:
        for name in artifacts_for_phase(phase, profile):
            if not store.artifact_exists(profile.task_id, name):
                missing.append(name)
                continue
            try:
                data = store.read_artifact(profile.task_id, name)
            except DeepWorkError as exc:
                missing.append(f"{name}: {exc}")
                continue
            for issue in validate_artifact(name, data, profile, completion=completion):
                missing.append(f"{name}{issue.path}: {issue.message}")
    return missing


def _validate_repo_model(data: dict[str, Any], issues: list[ValidationIssue], _: bool) -> None:
    for key in ("purpose", "languages", "build_system", "test_system", "affected_areas"):
        value = _require(data, key, list if key in {"languages", "affected_areas"} else str, issues)
        if value == "" or value == []:
            issues.append(ValidationIssue(f"$.{key}", "must not be empty"))


def _validate_domain_map(data: dict[str, Any], issues: list[ValidationIssue], _: bool) -> None:
    domains = _require(data, "domains", list, issues)
    for index, item in enumerate(domains or []):
        if not isinstance(item, dict):
            issues.append(ValidationIssue(f"$.domains[{index}]", "must be object"))
            continue
        _require(item, "name", str, issues)
        _enum(
            item.get("scope"),
            {"required_now", "required_architecture", "recommended_later", "not_relevant"},
            f"$.domains[{index}].scope",
            issues,
        )
        _require(item, "rationale", str, issues)


def _validate_gaps(data: dict[str, Any], issues: list[ValidationIssue], completion: bool) -> None:
    gaps = _require(data, "gaps", list, issues)
    for index, item in enumerate(gaps or []):
        path = f"$.gaps[{index}]"
        if not isinstance(item, dict):
            issues.append(ValidationIssue(path, "must be object"))
            continue
        _require(item, "id", str, issues)
        _require(item, "question", str, issues)
        _require(item, "critical", bool, issues)
        status = item.get("status")
        _enum(status, {"known", "open", "resolved", "irrelevant"}, f"{path}.status", issues)
        if item.get("critical") is True and status == "open":
            issues.append(ValidationIssue(path, "critical knowledge gap is unresolved"))
        if completion and status == "open":
            issues.append(ValidationIssue(path, "knowledge gap remains open at completion"))


def _validate_research(data: dict[str, Any], issues: list[ValidationIssue], _: bool) -> None:
    _require(data, "sources", list, issues)
    stopping = _require(data, "stopping_condition", dict, issues)
    for key in (
        "critical_gaps_resolved",
        "required_domains_supported",
        "remaining_uncertainty_material",
    ):
        _require(stopping or {}, key, bool, issues)
    if isinstance(stopping, dict):
        if stopping.get("critical_gaps_resolved") is not True:
            issues.append(
                ValidationIssue("$.stopping_condition.critical_gaps_resolved", "must be true")
            )
        if stopping.get("required_domains_supported") is not True:
            issues.append(
                ValidationIssue("$.stopping_condition.required_domains_supported", "must be true")
            )
        if stopping.get("remaining_uncertainty_material") is not False:
            issues.append(
                ValidationIssue(
                    "$.stopping_condition.remaining_uncertainty_material", "must be false"
                )
            )
    if data.get("budget_exhausted") is True and data.get("unresolved_critical_gaps"):
        issues.append(
            ValidationIssue(
                "$.budget_exhausted", "research budget exhausted with unresolved critical gaps"
            )
        )


def _validate_evidence(data: dict[str, Any], issues: list[ValidationIssue], _: bool) -> None:
    claims = _require(data, "claims", list, issues)
    for index, claim in enumerate(claims or []):
        path = f"$.claims[{index}]"
        if not isinstance(claim, dict):
            issues.append(ValidationIssue(path, "must be object"))
            continue
        _require(claim, "claim", str, issues)
        _enum(
            claim.get("importance"),
            {"critical", "important", "context"},
            f"{path}.importance",
            issues,
        )
        evidence = _require(claim, "evidence", list, issues)
        _require(claim, "implication", str, issues)
        if claim.get("importance") == "critical" and not evidence:
            issues.append(ValidationIssue(f"{path}.evidence", "critical claim needs evidence"))


def _validate_coverage(
    data: dict[str, Any], issues: list[ValidationIssue], completion: bool
) -> None:
    requirements = _require(data, "requirements", list, issues)
    seen: set[str] = set()
    for index, item in enumerate(requirements or []):
        path = f"$.requirements[{index}]"
        if not isinstance(item, dict):
            issues.append(ValidationIssue(path, "must be object"))
            continue
        requirement_id = _require(item, "id", str, issues)
        if requirement_id in seen:
            issues.append(ValidationIssue(f"{path}.id", "must be unique"))
        if isinstance(requirement_id, str):
            seen.add(requirement_id)
        _require(item, "requirement", str, issues)
        scope = item.get("scope")
        status = item.get("status")
        _enum(
            scope, {"required", "recommended", "optional", "out_of_scope"}, f"{path}.scope", issues
        )
        _enum(status, {"planned", "implemented", "verified", "excluded"}, f"{path}.status", issues)
        if scope == "required" and status == "excluded":
            issues.append(ValidationIssue(path, "required requirement cannot be excluded"))
        if completion and scope == "required" and status != "verified":
            issues.append(ValidationIssue(path, "required requirement must be verified"))


def _validate_plan(data: dict[str, Any], issues: list[ValidationIssue], _: bool) -> None:
    for key, expected in (
        ("design_summary", str),
        ("interfaces", list),
        ("tests", list),
        ("failure_modes", list),
    ):
        _require(data, key, expected, issues)


def _validate_assumptions(
    data: dict[str, Any], issues: list[ValidationIssue], completion: bool
) -> None:
    assumptions = _require(data, "assumptions", list, issues)
    for index, item in enumerate(assumptions or []):
        if not isinstance(item, dict):
            issues.append(ValidationIssue(f"$.assumptions[{index}]", "must be object"))
            continue
        status = item.get("status")
        _enum(
            status,
            {"unverified", "verified", "invalidated"},
            f"$.assumptions[{index}].status",
            issues,
        )
        if completion and item.get("impact") == "high" and status != "verified":
            issues.append(
                ValidationIssue(
                    f"$.assumptions[{index}]", "high-impact assumption must be verified"
                )
            )


def _validate_risks(data: dict[str, Any], issues: list[ValidationIssue], completion: bool) -> None:
    risks = _require(data, "risks", list, issues)
    for index, item in enumerate(risks or []):
        if not isinstance(item, dict):
            issues.append(ValidationIssue(f"$.risks[{index}]", "must be object"))
            continue
        _require(item, "risk", str, issues)
        _require(item, "mitigation", str, issues)
        if (
            completion
            and item.get("severity") == "critical"
            and item.get("verification") != "passed"
        ):
            issues.append(
                ValidationIssue(f"$.risks[{index}]", "critical mitigation must be verified")
            )


def _validate_verification(
    data: dict[str, Any], issues: list[ValidationIssue], completion: bool
) -> None:
    checks = _require(data, "checks", list, issues)
    for index, item in enumerate(checks or []):
        path = f"$.checks[{index}]"
        if not isinstance(item, dict):
            issues.append(ValidationIssue(path, "must be object"))
            continue
        _require(item, "name", str, issues)
        status = item.get("status")
        _enum(status, {"passed", "failed", "not_run", "not_applicable"}, f"{path}.status", issues)
        if completion and item.get("required", True) and status != "passed":
            issues.append(ValidationIssue(path, "required verification check must pass"))
    if completion and data.get("known_regressions"):
        issues.append(ValidationIssue("$.known_regressions", "must be empty at completion"))
