"""Implementation and completion gates shared by every host."""

from __future__ import annotations

import hashlib
import json

from .artifacts import validate_phases
from .models import ActionKind, GateDecision, Phase, TaskProfile, TaskState
from .phases import required_path
from .state import TaskStore

_ALWAYS_ALLOWED = {
    ActionKind.READ,
    ActionKind.RESEARCH,
    ActionKind.STATE_WRITE,
    ActionKind.COMMAND_SAFE,
}


def implementation_gate(
    store: TaskStore,
    profile: TaskProfile,
    state: TaskState,
    action: ActionKind,
    *,
    enabled: bool = True,
) -> GateDecision:
    if not enabled:
        return GateDecision(True, "allow", "DW_GATE_DISABLED", "Implementation gate is disabled.")
    if action in _ALWAYS_ALLOWED:
        return GateDecision(
            True,
            "allow",
            "DW_ACTION_ALLOWED",
            f"{action.value} remains available during preparation.",
        )
    path = required_path(profile)
    implementation_index = path.index(Phase.IMPLEMENTING)
    prerequisites = path[:implementation_index]
    missing_phases = [phase.value for phase in prerequisites if phase not in state.completed_phases]
    missing_artifacts = validate_phases(store, profile, prerequisites)
    missing = tuple((*missing_phases, *missing_artifacts))
    if missing:
        return GateDecision(
            False,
            "block",
            "DW_IMPLEMENTATION_PREREQUISITES",
            "Implementation prerequisites are incomplete.",
            missing=missing,
            remediation=("deepwork status", "deepwork validate"),
            details={
                "research_level": int(profile.research_level),
                "phase": state.phase.value,
                "action": action.value,
            },
        )
    return GateDecision(
        True,
        "allow",
        "DW_IMPLEMENTATION_READY",
        "Required preparation is complete.",
        details={"action": action.value},
    )


def completion_gate(
    store: TaskStore,
    profile: TaskProfile,
    state: TaskState,
    *,
    enabled: bool = True,
    max_stop_blocks: int = 2,
) -> GateDecision:
    if not enabled:
        return GateDecision(True, "allow", "DW_GATE_DISABLED", "Completion gate is disabled.")
    path = required_path(profile)
    complete_index = path.index(Phase.COMPLETE)
    prerequisites = path[:complete_index]
    missing_phases = [phase.value for phase in prerequisites if phase not in state.completed_phases]
    missing_artifacts = validate_phases(store, profile, prerequisites, completion=True)
    missing = tuple((*missing_phases, *missing_artifacts))
    if not missing:
        return GateDecision(
            True,
            "allow",
            "DW_COMPLETION_READY",
            "Required scope and verification are complete.",
        )
    fingerprint = hashlib.sha256(json.dumps(missing, sort_keys=True).encode()).hexdigest()[:16]
    count = state.stop_fingerprints.get(fingerprint, 0)
    if count >= max_stop_blocks:
        return GateDecision(
            True,
            "incomplete",
            "DW_STOP_LOOP_PROTECTED",
            "Turn may end to prevent an infinite hook loop; the task remains INCOMPLETE.",
            missing=missing,
            remediation=("deepwork status", "Resume the task and resolve the listed work."),
            details={"fingerprint": fingerprint, "block_count": count},
        )
    return GateDecision(
        False,
        "block",
        "DW_COMPLETION_INCOMPLETE",
        "Completion denied because required work is unresolved.",
        missing=missing,
        remediation=("deepwork status", "deepwork validate"),
        details={"fingerprint": fingerprint, "block_count": count},
    )


def record_stop_block(store: TaskStore, state: TaskState, decision: GateDecision) -> TaskState:
    fingerprint = decision.details.get("fingerprint")
    if not isinstance(fingerprint, str) or decision.allowed:
        return state
    fingerprints = dict(state.stop_fingerprints)
    fingerprints[fingerprint] = fingerprints.get(fingerprint, 0) + 1
    updated = TaskState(
        task_id=state.task_id,
        phase=state.phase,
        completed_phases=state.completed_phases,
        revision=state.revision,
        session_id=state.session_id,
        stop_fingerprints=fingerprints,
        updated_at=state.updated_at,
    )
    return store.write_state(updated, expected_revision=state.revision)
