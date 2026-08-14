from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from deepwork.artifacts import artifacts_for_phase, validate_artifact, validate_phases
from deepwork.gates import completion_gate, implementation_gate, record_stop_block
from deepwork.models import ActionKind, Phase, ResearchLevel, TaskProfile, TaskState
from deepwork.state import TaskStore


def _base(profile: TaskProfile) -> dict[str, object]:
    return {"schema_version": 1, "task_id": profile.task_id}


def _write_feature_artifacts(store: TaskStore, profile: TaskProfile) -> None:
    store.write_artifact(
        profile.task_id,
        "repo-model.json",
        _base(profile)
        | {
            "purpose": "Test package",
            "languages": ["Python"],
            "build_system": "setuptools",
            "test_system": "pytest",
            "affected_areas": ["core"],
        },
    )
    store.write_artifact(
        profile.task_id,
        "knowledge-gaps.json",
        _base(profile)
        | {"gaps": [{"id": "G1", "question": "Known?", "critical": True, "status": "resolved"}]},
    )
    store.write_artifact(
        profile.task_id,
        "plan.json",
        _base(profile)
        | {
            "design_summary": "Implement narrowly",
            "interfaces": ["CLI"],
            "tests": ["unit"],
            "failure_modes": ["invalid input"],
        },
    )
    store.write_artifact(
        profile.task_id,
        "coverage.json",
        _base(profile)
        | {
            "requirements": [
                {
                    "id": "R1",
                    "requirement": "Works",
                    "scope": "required",
                    "status": "verified",
                }
            ]
        },
    )


def test_artifact_validation_reports_critical_gap(
    profile_factory: Callable[..., TaskProfile],
) -> None:
    profile = profile_factory()
    issues = validate_artifact(
        "knowledge-gaps.json",
        _base(profile)
        | {"gaps": [{"id": "G1", "question": "Unknown?", "critical": True, "status": "open"}]},
        profile,
    )

    assert any("critical knowledge gap" in issue.message for issue in issues)


def test_all_artifact_contracts_accept_complete_examples(
    profile_factory: Callable[..., TaskProfile],
) -> None:
    profile = profile_factory(level=ResearchLevel.ARCHITECTURE)
    examples: dict[str, dict[str, object]] = {
        "repo-model.json": {
            "purpose": "package",
            "languages": ["Python"],
            "build_system": "setuptools",
            "test_system": "pytest",
            "affected_areas": ["core"],
        },
        "domain-map.json": {
            "domains": [{"name": "security", "scope": "required_now", "rationale": "hooks"}]
        },
        "knowledge-gaps.json": {
            "gaps": [{"id": "G1", "question": "Known?", "critical": False, "status": "known"}]
        },
        "research-manifest.json": {
            "sources": [],
            "stopping_condition": {
                "critical_gaps_resolved": True,
                "required_domains_supported": True,
                "remaining_uncertainty_material": False,
            },
        },
        "evidence-map.json": {
            "claims": [
                {
                    "claim": "Contract is current",
                    "importance": "critical",
                    "evidence": [{"url": "https://example.test"}],
                    "implication": "render exact fields",
                }
            ]
        },
        "coverage.json": {
            "requirements": [
                {"id": "R1", "requirement": "works", "scope": "required", "status": "verified"}
            ]
        },
        "plan.json": {
            "design_summary": "small core",
            "interfaces": [],
            "tests": [],
            "failure_modes": [],
        },
        "assumptions.json": {
            "assumptions": [{"assumption": "host contract", "impact": "high", "status": "verified"}]
        },
        "risk-analysis.json": {
            "risks": [
                {
                    "risk": "schema drift",
                    "severity": "critical",
                    "mitigation": "fixtures",
                    "verification": "passed",
                }
            ]
        },
        "verification.json": {
            "checks": [{"name": "tests", "required": True, "status": "passed"}],
            "known_regressions": [],
        },
    }

    for name, body in examples.items():
        assert validate_artifact(name, _base(profile) | body, profile, completion=True) == []


def test_completion_validation_exposes_every_material_failure(
    profile_factory: Callable[..., TaskProfile],
) -> None:
    profile = profile_factory(level=ResearchLevel.ARCHITECTURE)
    cases: dict[str, dict[str, object]] = {
        "domain-map.json": {"domains": ["bad"]},
        "research-manifest.json": {
            "sources": [],
            "stopping_condition": {
                "critical_gaps_resolved": False,
                "required_domains_supported": False,
                "remaining_uncertainty_material": True,
            },
            "budget_exhausted": True,
            "unresolved_critical_gaps": ["G1"],
        },
        "evidence-map.json": {
            "claims": [
                {
                    "claim": "unsupported",
                    "importance": "critical",
                    "evidence": [],
                    "implication": "none",
                }
            ]
        },
        "coverage.json": {
            "requirements": [
                {"id": "R1", "requirement": "one", "scope": "required", "status": "excluded"},
                {"id": "R1", "requirement": "two", "scope": "required", "status": "planned"},
            ]
        },
        "assumptions.json": {"assumptions": [{"impact": "high", "status": "unverified"}, "bad"]},
        "risk-analysis.json": {
            "risks": [
                {
                    "risk": "loss",
                    "severity": "critical",
                    "mitigation": "backup",
                    "verification": "failed",
                },
                "bad",
            ]
        },
        "verification.json": {
            "checks": [
                {"name": "tests", "required": True, "status": "failed"},
                "bad",
            ],
            "known_regressions": ["R1"],
        },
    }

    messages: list[str] = []
    for name, body in cases.items():
        messages.extend(
            issue.message
            for issue in validate_artifact(name, _base(profile) | body, profile, completion=True)
        )

    assert "must be object" in messages
    assert "critical claim needs evidence" in messages
    assert "must be unique" in messages
    assert "required requirement must be verified" in messages
    assert "high-impact assumption must be verified" in messages
    assert "critical mitigation must be verified" in messages
    assert "required verification check must pass" in messages


def test_unknown_and_mismatched_artifact_is_rejected(
    profile_factory: Callable[..., TaskProfile],
) -> None:
    profile = profile_factory()
    issues = validate_artifact(
        "mystery.json",
        {"schema_version": 2, "task_id": "other"},
        profile,
    )

    assert len(issues) == 3


def test_architecture_phase_artifacts_scale(
    profile_factory: Callable[..., TaskProfile],
) -> None:
    profile = profile_factory(level=ResearchLevel.ARCHITECTURE)

    assert "evidence-map.json" in artifacts_for_phase(Phase.RESEARCHED, profile)
    assert "assumptions.json" in artifacts_for_phase(Phase.DESIGNED, profile)
    assert "risk-analysis.json" in artifacts_for_phase(Phase.DESIGNED, profile)


def test_validate_phases_reports_corrupt_artifact(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    profile = profile_factory(task_id="task-corrupt", level=ResearchLevel.LOCALIZED)
    store = TaskStore(tmp_path)
    store.create_task(profile)
    path = store.task_dir(profile.task_id) / "repo-model.json"
    path.write_text("{", encoding="utf-8")

    issues = validate_phases(store, profile, (Phase.REPO_UNDERSTOOD,))

    assert issues and "invalid" in issues[0]


def test_implementation_gate_allows_research_but_blocks_source_write(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    profile = profile_factory(task_id="task-gate")
    store = TaskStore(tmp_path)
    state = store.create_task(profile)

    assert implementation_gate(store, profile, state, ActionKind.RESEARCH).allowed is True
    blocked = implementation_gate(store, profile, state, ActionKind.SOURCE_CODE_WRITE)
    assert blocked.allowed is False
    assert "REPO_UNDERSTOOD" in blocked.missing


def test_complete_feature_flow_and_stop_loop_protection(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    profile = profile_factory(task_id="task-complete", level=ResearchLevel.FEATURE)
    store = TaskStore(tmp_path)
    created = store.create_task(profile)
    _write_feature_artifacts(store, profile)
    ready_state = TaskState(
        task_id=profile.task_id,
        phase=Phase.IMPLEMENTING,
        completed_phases=(
            Phase.TRIAGED,
            Phase.REPO_UNDERSTOOD,
            Phase.GAPS_IDENTIFIED,
            Phase.DESIGNED,
        ),
        revision=created.revision,
    )

    assert implementation_gate(
        store,
        profile,
        ready_state,
        ActionKind.SOURCE_CODE_WRITE,
    ).allowed

    incomplete = completion_gate(store, profile, ready_state, max_stop_blocks=1)
    assert not incomplete.allowed
    recorded = record_stop_block(store, ready_state, incomplete)
    protected = completion_gate(store, profile, recorded, max_stop_blocks=1)
    assert protected.allowed
    assert protected.status == "incomplete"
    assert protected.code == "DW_STOP_LOOP_PROTECTED"
