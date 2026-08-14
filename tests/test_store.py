from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from deepwork.errors import InvalidStateError, StateConflictError, UnsafePathError
from deepwork.models import Phase, ResearchLevel, TaskProfile, TaskState
from deepwork.state import TaskStore


def test_task_lifecycle_is_atomic_and_audited(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    store = TaskStore(tmp_path)
    profile = profile_factory(task_id="task-lifecycle", level=ResearchLevel.LOCALIZED)

    created = store.create_task(profile, session_id="session-secret")
    changed = TaskState(
        task_id=created.task_id,
        phase=Phase.REPO_UNDERSTOOD,
        completed_phases=(Phase.TRIAGED, Phase.REPO_UNDERSTOOD),
        revision=created.revision,
        session_id=created.session_id,
    )
    updated = store.write_state(changed, expected_revision=0)

    assert updated.revision == 1
    assert store.read_state(profile.task_id) == updated
    assert store.read_profile(profile.task_id) == profile
    assert store.current_task_id() == profile.task_id
    assert store.current_task_id("session-secret") == profile.task_id
    audit = (store.task_dir(profile.task_id) / "audit.jsonl").read_text(encoding="utf-8")
    assert "task_created" in audit
    assert "state_updated" in audit
    assert "session-secret" not in audit


def test_stale_revision_is_rejected(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    store = TaskStore(tmp_path)
    profile = profile_factory(task_id="task-conflict")
    state = store.create_task(profile)
    store.write_state(state, expected_revision=0)

    with pytest.raises(StateConflictError, match="changed concurrently"):
        store.write_state(state, expected_revision=0)


@pytest.mark.parametrize("task_id", ["../escape", "Uppercase", "", "a" * 65])
def test_unsafe_task_ids_are_rejected(tmp_path: Path, task_id: str) -> None:
    with pytest.raises(UnsafePathError):
        TaskStore(tmp_path).task_dir(task_id)


def test_relative_state_dir_cannot_escape_repo(tmp_path: Path) -> None:
    with pytest.raises(UnsafePathError, match="escapes repository root"):
        TaskStore(tmp_path, "../outside")


def test_malformed_state_is_actionable(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    store = TaskStore(tmp_path)
    profile = profile_factory(task_id="task-malformed")
    store.create_task(profile)
    path = store.task_dir(profile.task_id) / "task.json"
    path.write_text(json.dumps({"schema_version": 999}), encoding="utf-8")

    with pytest.raises(InvalidStateError, match="schema_version"):
        store.read_state(profile.task_id)


def test_artifact_round_trip_and_pointer_switch(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    store = TaskStore(tmp_path)
    first = profile_factory(task_id="task-first")
    second = profile_factory(task_id="task-second")
    store.create_task(first)
    store.create_task(second)
    store.write_artifact(second.task_id, "plan.json", {"schema_version": 1})
    store.set_current(first.task_id, "session-2")

    assert store.artifact_exists(second.task_id, "plan.json")
    assert store.read_artifact(second.task_id, "plan.json") == {"schema_version": 1}
    assert store.current_task_id() == first.task_id
    assert store.current_task_id("session-2") == first.task_id


def test_invalid_artifact_name_and_oversized_write_are_rejected(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    store = TaskStore(tmp_path)
    profile = profile_factory(task_id="task-size")
    store.create_task(profile)

    with pytest.raises(UnsafePathError, match="artifact name"):
        store.write_artifact(profile.task_id, "../escape.json", {})
    with pytest.raises(InvalidStateError, match="oversized"):
        store.write_artifact(profile.task_id, "large.json", {"value": "x" * (2 * 1024 * 1024)})


def test_stale_dead_process_lock_is_recovered(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    store = TaskStore(tmp_path)
    profile = profile_factory(task_id="task-stale")
    store.create_task(profile)
    lock = store.task_dir(profile.task_id) / ".lock"
    lock.write_text(
        json.dumps({"pid": 999_999_999, "created": time.time() - 100}),
        encoding="utf-8",
    )

    with store.lock(profile.task_id, stale_seconds=1):
        assert lock.exists()
    assert not lock.exists()


def test_live_lock_times_out(
    tmp_path: Path,
    profile_factory: Callable[..., TaskProfile],
) -> None:
    store = TaskStore(tmp_path)
    profile = profile_factory(task_id="task-locked")
    store.create_task(profile)
    lock = store.task_dir(profile.task_id) / ".lock"
    lock.write_text(json.dumps({"pid": os.getpid(), "created": time.time()}), encoding="utf-8")

    with pytest.raises(StateConflictError, match="Timed out"):
        with store.lock(profile.task_id, timeout_seconds=0.01):
            pass


def test_missing_current_task_is_none(tmp_path: Path) -> None:
    assert TaskStore(tmp_path).current_task_id() is None
