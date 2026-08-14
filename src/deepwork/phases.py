"""Level-aware workflow paths and transition checks."""

from __future__ import annotations

from .models import Phase, ResearchLevel, TaskProfile, TaskState, utc_now


def required_path(profile: TaskProfile) -> tuple[Phase, ...]:
    level = profile.research_level
    path: list[Phase] = [Phase.TRIAGED]
    if level >= ResearchLevel.LOCALIZED:
        path.append(Phase.REPO_UNDERSTOOD)
    if level >= ResearchLevel.SUBSYSTEM:
        path.extend((Phase.DOMAINS_MAPPED, Phase.GAPS_IDENTIFIED, Phase.RESEARCHED))
    elif level >= ResearchLevel.FEATURE:
        path.append(Phase.GAPS_IDENTIFIED)
        if profile.requires_external_research:
            path.append(Phase.RESEARCHED)
    if level >= ResearchLevel.FEATURE:
        path.append(Phase.DESIGNED)
    path.extend((Phase.IMPLEMENTING, Phase.VERIFYING, Phase.COMPLETE))
    return tuple(path)


def next_phase(profile: TaskProfile, state: TaskState) -> Phase | None:
    path = required_path(profile)
    try:
        index = path.index(state.phase)
    except ValueError:
        return path[0]
    return path[index + 1] if index + 1 < len(path) else None


def advance_state(profile: TaskProfile, state: TaskState, target: Phase) -> TaskState:
    expected = next_phase(profile, state)
    if expected != target:
        raise ValueError(
            f"Invalid phase transition {state.phase.value} -> {target.value}; "
            f"next required phase is {expected.value if expected else 'none'}"
        )
    completed = tuple(dict.fromkeys((*state.completed_phases, target)))
    return TaskState(
        task_id=state.task_id,
        phase=target,
        completed_phases=completed,
        revision=state.revision,
        session_id=state.session_id,
        stop_fingerprints=state.stop_fingerprints,
        updated_at=utc_now(),
    )
