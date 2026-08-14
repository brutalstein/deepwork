"""Platform-neutral hook orchestration."""

from __future__ import annotations

from typing import Any

from .actions import classify_action
from .adapters import HostAdapter
from .config import load_config
from .gates import completion_gate, implementation_gate, record_stop_block
from .models import EventKind, NormalizedEvent, Phase
from .state import TaskStore
from .triage import classify_task, is_engineering_prompt

_START_CONTEXT = (
    "DeepWork is active. Classify engineering work before implementation, preserve explicit scope, "
    "use read/research tools while preparing, and run `deepwork status` for the current gate."
)


def process_hook(adapter: HostAdapter, payload: dict[str, Any]) -> dict[str, Any]:
    event = adapter.normalize(payload)
    config = load_config(event.cwd)
    if config.mode == "off":
        return {}
    store = TaskStore(event.cwd, config.state_dir)

    if event.kind is EventKind.SESSION_STARTED:
        return adapter.render_context(event.hook_event_name, _START_CONTEXT)
    if event.kind is EventKind.TASK_SUBMITTED:
        return _process_prompt(adapter, event, store, config.max_research_level)

    task_id = store.current_task_id(event.session_id) or store.current_task_id()
    if task_id is None:
        return {}
    profile = store.read_profile(task_id)
    state = store.read_state(task_id)

    if event.kind is EventKind.TOOL_REQUESTED:
        decision = implementation_gate(
            store,
            profile,
            state,
            classify_action(event),
            enabled=config.implementation_gate,
        )
        return adapter.render_decision(event, decision)
    if event.kind is EventKind.AGENT_STOPPING:
        decision = completion_gate(
            store,
            profile,
            state,
            enabled=config.completion_gate,
            max_stop_blocks=config.max_stop_blocks,
        )
        if not decision.allowed:
            record_stop_block(store, state, decision)
        return adapter.render_decision(event, decision)
    return {}


def _process_prompt(
    adapter: HostAdapter,
    event: NormalizedEvent,
    store: TaskStore,
    max_level: int,
) -> dict[str, Any]:
    prompt = event.prompt or ""
    if not is_engineering_prompt(prompt):
        return {}
    current_id = store.current_task_id(event.session_id)
    if current_id is not None:
        current = store.read_state(current_id)
        if current.phase is not Phase.COMPLETE:
            profile = store.read_profile(current_id)
            context = _profile_context(profile.research_level, current.phase, profile.reason_codes)
            return adapter.render_context(event.hook_event_name, context)
    profile = classify_task(prompt, max_level=max_level)
    state = store.create_task(profile, event.session_id)
    context = _profile_context(profile.research_level, state.phase, profile.reason_codes)
    return adapter.render_context(event.hook_event_name, context)


def _profile_context(level: int, phase: Phase, reasons: tuple[str, ...]) -> str:
    return (
        f"DeepWork task classified at research level {int(level)}; phase {phase.value}. "
        f"Reasons: {', '.join(reasons)}. Run `deepwork status` before implementation."
    )
