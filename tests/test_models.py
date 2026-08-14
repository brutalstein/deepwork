from __future__ import annotations

from collections.abc import Callable

import pytest

from deepwork.models import Phase, ResearchLevel, TaskProfile, TaskState, ValidationIssue


def test_profile_and_state_round_trip(profile_factory: Callable[..., TaskProfile]) -> None:
    profile = profile_factory(level=ResearchLevel.SUBSYSTEM)
    state = TaskState(
        task_id=profile.task_id,
        phase=Phase.DESIGNED,
        completed_phases=(Phase.TRIAGED, Phase.DESIGNED),
        revision=3,
        session_id="session",
        stop_fingerprints={"abc": 2},
    )

    assert TaskProfile.from_dict(profile.to_dict()) == profile
    assert TaskState.from_dict(state.to_dict()) == state
    assert str(ValidationIssue("$.x", "is wrong")) == "$.x: is wrong"


@pytest.mark.parametrize(
    "document",
    [
        {"schema_version": 2},
        {"schema_version": 1, "task_id": "x"},
    ],
)
def test_invalid_profile_document_is_rejected(document: dict[str, object]) -> None:
    with pytest.raises(ValueError, match=r"task-profile\.json"):
        TaskProfile.from_dict(document)


@pytest.mark.parametrize(
    "document",
    [
        {"schema_version": 2},
        {"schema_version": 1, "task_id": "x"},
    ],
)
def test_invalid_state_document_is_rejected(document: dict[str, object]) -> None:
    with pytest.raises(ValueError, match=r"task\.json"):
        TaskState.from_dict(document)
