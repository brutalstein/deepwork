from __future__ import annotations

from collections.abc import Callable

import pytest

from deepwork.models import Phase, ResearchLevel, TaskProfile, TaskState
from deepwork.phases import advance_state, required_path
from deepwork.triage import classify_task, is_engineering_prompt


def test_risk_floor_cannot_be_lowered_by_user_override() -> None:
    profile = classify_task(
        "Change the payment ledger transaction flow",
        requested_level=0,
        task_id="task-risk",
    )

    assert profile.research_level is ResearchLevel.ARCHITECTURE
    assert "risk-floor:level-4" in profile.reason_codes


def test_current_integration_requires_external_research() -> None:
    profile = classify_task("Add a current Codex API integration", task_id="task-current")

    assert profile.research_level is ResearchLevel.FEATURE
    assert profile.requires_external_research is True
    assert profile.semantic_review_required is True


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [("Explain the weather", False), ("Implement a CLI hook", True), ("```py\npass\n```", True)],
)
def test_engineering_prompt_detection(prompt: str, expected: bool) -> None:
    assert is_engineering_prompt(prompt) is expected


def test_required_path_scales_with_level(
    profile_factory: Callable[..., TaskProfile],
) -> None:
    trivial = required_path(profile_factory(level=ResearchLevel.TRIVIAL))
    architecture = required_path(profile_factory(level=ResearchLevel.ARCHITECTURE))

    assert trivial == (Phase.TRIAGED, Phase.IMPLEMENTING, Phase.VERIFYING, Phase.COMPLETE)
    assert Phase.DOMAINS_MAPPED in architecture
    assert Phase.RESEARCHED in architecture
    assert Phase.DESIGNED in architecture


def test_advance_rejects_skipped_phase(profile_factory: Callable[..., TaskProfile]) -> None:
    profile = profile_factory(level=ResearchLevel.FEATURE)
    state = TaskState("task-test", Phase.TRIAGED, (Phase.TRIAGED,))

    with pytest.raises(ValueError, match="next required phase is REPO_UNDERSTOOD"):
        advance_state(profile, state, Phase.DESIGNED)


def test_semantic_level_risk_override_and_config_cap() -> None:
    semantic = classify_task("Implement a module", semantic_level=3, max_level=2)
    privacy = classify_task(
        "Implement a module",
        requested_level=0,
        risk_overrides={"privacy": "high"},
    )

    assert semantic.research_level is ResearchLevel.FEATURE
    assert "config:max-level-2" in semantic.reason_codes
    assert privacy.research_level is ResearchLevel.SUBSYSTEM
    assert "risk:privacy-high" in privacy.reason_codes


def test_advance_through_trivial_path(profile_factory: Callable[..., TaskProfile]) -> None:
    profile = profile_factory(level=ResearchLevel.TRIVIAL)
    state = TaskState("task-test", Phase.TRIAGED, (Phase.TRIAGED,))

    implementing = advance_state(profile, state, Phase.IMPLEMENTING)
    verifying = advance_state(profile, implementing, Phase.VERIFYING)
    complete = advance_state(profile, verifying, Phase.COMPLETE)

    assert complete.phase is Phase.COMPLETE
    assert complete.completed_phases[-1] is Phase.COMPLETE
