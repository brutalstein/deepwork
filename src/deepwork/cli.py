"""DeepWork command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .artifacts import artifacts_for_phase, validate_phases
from .config import DeepWorkConfig, load_config
from .doctor import run_doctor
from .errors import DeepWorkError, InvalidStateError
from .gates import completion_gate, implementation_gate
from .installer import install, uninstall
from .models import ActionKind, Phase, TaskProfile, TaskState
from .phases import advance_state, required_path
from .state import TaskStore
from .triage import classify_task


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deepwork",
        description="Adaptive research-first engineering gates for coding agents.",
    )
    parser.add_argument("--version", action="version", version=f"DeepWork {__version__}")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Repository root")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Classify and initialize a task")
    init_parser.add_argument("prompt", help="Engineering task to classify")
    init_parser.add_argument("--level", type=int, choices=range(6))
    init_parser.add_argument("--session-id")

    for name in ("status", "inspect", "validate", "explain"):
        command = subparsers.add_parser(name)
        command.add_argument("--task")

    advance_parser = subparsers.add_parser("advance", help="Advance to the next valid phase")
    advance_parser.add_argument("phase", choices=[phase.value for phase in Phase])
    advance_parser.add_argument("--task")

    gate_parser = subparsers.add_parser("gate", help="Evaluate a workflow gate")
    gate_parser.add_argument("gate", choices=("implementation", "completion"))
    gate_parser.add_argument("--action", choices=[action.value for action in ActionKind])
    gate_parser.add_argument("--task")

    doctor_parser = subparsers.add_parser("doctor", help="Check package and host installation")
    doctor_parser.add_argument("--host", choices=("all", "codex", "claude"), default="all")
    doctor_parser.add_argument("--scope", choices=("user", "project"), default="user")

    install_parser = subparsers.add_parser("install", help="Install a host skill and hooks")
    install_parser.add_argument("host", choices=("codex", "claude"))
    install_parser.add_argument("--scope", choices=("user", "project"), default="user")
    install_parser.add_argument("--repair", action="store_true")

    uninstall_parser = subparsers.add_parser(
        "uninstall",
        help="Remove unchanged DeepWork-owned host files",
    )
    uninstall_parser.add_argument("host", choices=("codex", "claude"))
    uninstall_parser.add_argument("--scope", choices=("user", "project"), default="user")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    repo_root = args.repo.resolve()
    try:
        result = _dispatch(args, repo_root)
    except (DeepWorkError, ValueError) as exc:
        if args.json:
            _print_json({"status": "error", "error": str(exc)})
        else:
            print(f"DeepWork error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        _print_json(result)
    else:
        _print_human(args.command, result)
    return 1 if result.get("status") in {"error", "block"} else 0


def _dispatch(args: argparse.Namespace, repo_root: Path) -> dict[str, Any]:
    if args.command == "doctor":
        return run_doctor(repo_root, args.host, args.scope)
    if args.command == "install":
        return install(args.host, args.scope, repo_root, repair=args.repair)
    if args.command == "uninstall":
        return uninstall(args.host, args.scope, repo_root)

    config = load_config(repo_root)
    store = TaskStore(repo_root, config.state_dir)
    if args.command == "init":
        profile = classify_task(
            args.prompt,
            requested_level=args.level,
            max_level=config.max_research_level,
        )
        state = store.create_task(profile, args.session_id)
        return _task_payload(profile, state)

    profile, state = _current(store, args.task)
    if args.command == "inspect":
        return {"status": "ok", "profile": profile.to_dict(), "state": state.to_dict()}
    if args.command == "status":
        return _status(store, profile, state, config)
    if args.command == "validate":
        issues = validate_phases(store, profile, state.completed_phases, completion=False)
        return {"status": "ok" if not issues else "error", "issues": issues}
    if args.command == "explain":
        return {
            "status": "ok",
            "task_id": profile.task_id,
            "research_level": int(profile.research_level),
            "reason_codes": list(profile.reason_codes),
            "risk": {key: value.value for key, value in profile.risk.items()},
            "phase": state.phase.value,
            "required_path": [phase.value for phase in required_path(profile)],
        }
    if args.command == "gate":
        if args.gate == "implementation":
            action = ActionKind(args.action or ActionKind.SOURCE_CODE_WRITE.value)
            decision = implementation_gate(
                store,
                profile,
                state,
                action,
                enabled=config.implementation_gate,
            )
        else:
            decision = completion_gate(
                store,
                profile,
                state,
                enabled=config.completion_gate,
                max_stop_blocks=config.max_stop_blocks,
            )
        return decision.to_dict()
    if args.command == "advance":
        target = Phase(args.phase)
        _validate_advance(store, profile, state, target, config)
        changed = advance_state(profile, state, target)
        written = store.write_state(changed, expected_revision=state.revision)
        return _task_payload(profile, written)
    raise ValueError(f"Unsupported command: {args.command}")


def _current(store: TaskStore, requested_task: str | None) -> tuple[TaskProfile, TaskState]:
    task_id = requested_task or store.current_task_id()
    if task_id is None:
        raise InvalidStateError('No active DeepWork task. Run `deepwork init "your task"`.')
    return store.read_profile(task_id), store.read_state(task_id)


def _validate_advance(
    store: TaskStore,
    profile: TaskProfile,
    state: TaskState,
    target: Phase,
    config: DeepWorkConfig,
) -> None:
    if target is Phase.IMPLEMENTING:
        decision = implementation_gate(
            store,
            profile,
            state,
            ActionKind.SOURCE_CODE_WRITE,
            enabled=config.implementation_gate,
        )
        if not decision.allowed:
            raise InvalidStateError(_decision_error(decision.to_dict()))
    elif target is Phase.COMPLETE:
        decision = completion_gate(
            store,
            profile,
            state,
            enabled=config.completion_gate,
            max_stop_blocks=config.max_stop_blocks,
        )
        if decision.status != "allow":
            raise InvalidStateError(_decision_error(decision.to_dict()))
    else:
        issues = validate_phases(store, profile, (target,))
        if issues:
            raise InvalidStateError("Cannot advance: " + "; ".join(issues))


def _decision_error(data: dict[str, Any]) -> str:
    missing = data.get("missing") or []
    suffix = f" Missing: {'; '.join(missing)}" if missing else ""
    return f"[{data['code']}] {data['summary']}{suffix}"


def _task_payload(profile: TaskProfile, state: TaskState) -> dict[str, Any]:
    return {
        "status": "ok",
        "task_id": profile.task_id,
        "research_level": int(profile.research_level),
        "phase": state.phase.value,
        "revision": state.revision,
        "reason_codes": list(profile.reason_codes),
    }


def _status(
    store: TaskStore,
    profile: TaskProfile,
    state: TaskState,
    config: DeepWorkConfig,
) -> dict[str, Any]:
    implementation = implementation_gate(
        store,
        profile,
        state,
        ActionKind.SOURCE_CODE_WRITE,
        enabled=config.implementation_gate,
    )
    completion = completion_gate(
        store,
        profile,
        state,
        enabled=config.completion_gate,
        max_stop_blocks=config.max_stop_blocks,
    )
    artifacts = {
        phase.value: list(artifacts_for_phase(phase, profile)) for phase in required_path(profile)
    }
    return {
        **_task_payload(profile, state),
        "required_path": [phase.value for phase in required_path(profile)],
        "completed_phases": [phase.value for phase in state.completed_phases],
        "artifacts": artifacts,
        "implementation_gate": implementation.to_dict(),
        "completion_gate": completion.to_dict(),
    }


def _print_json(value: dict[str, Any]) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def _print_human(command: str, result: dict[str, Any]) -> None:
    if command == "doctor":
        print("DeepWork Doctor")
        for item in result["checks"]:
            print(f"{item['name']:<24} {item['status'].upper():<7} {item['detail']}")
        return
    if command in {"status", "init", "advance", "explain"}:
        labels = {
            "task_id": "Task",
            "research_level": "Research level",
            "phase": "Current phase",
            "required_path": "Required phases",
            "reason_codes": "Reasons",
        }
        for key, label in labels.items():
            if key in result:
                value = result[key]
                rendered = " -> ".join(value) if key == "required_path" else value
                print(f"{label}: {rendered}")
        if command == "status":
            print(f"Implementation gate: {result['implementation_gate']['status']}")
            print(f"Completion gate: {result['completion_gate']['status']}")
        return
    if command == "validate":
        if result["issues"]:
            print("Validation failed:")
            for issue in result["issues"]:
                print(f"- {issue}")
        else:
            print("All current DeepWork artifacts are valid.")
        return
    if command == "gate":
        print(f"{result['status'].upper()}: [{result['code']}] {result['summary']}")
        for missing in result.get("missing", []):
            print(f"- {missing}")
        return
    if command in {"install", "uninstall"}:
        print(f"DeepWork {result['status']} for {result['host']} ({result['scope']}).")
        for warning in result.get("warnings", []):
            print(f"Warning: {warning}")
        return
    _print_json(result)
