"""Crash-safe, task-scoped JSON persistence."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from ..errors import InvalidStateError, StateConflictError, UnsafePathError
from ..models import Phase, TaskProfile, TaskState, utc_now

_TASK_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_MAX_JSON_BYTES = 2 * 1024 * 1024


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


class TaskStore:
    def __init__(self, repo_root: Path, state_dir: str = ".deepwork") -> None:
        self.repo_root = repo_root.resolve()
        configured = Path(state_dir).expanduser()
        self.root = (
            configured.resolve(strict=False)
            if configured.is_absolute()
            else (self.repo_root / configured).resolve(strict=False)
        )
        if not configured.is_absolute() and not self.root.is_relative_to(self.repo_root):
            raise UnsafePathError(
                f"Relative DeepWork state directory escapes repository root: {state_dir}"
            )

    def ensure_base(self) -> None:
        self._reject_symlink_path(self.root)
        (self.root / "tasks").mkdir(parents=True, exist_ok=True)
        (self.root / "sessions").mkdir(parents=True, exist_ok=True)

    def task_dir(self, task_id: str) -> Path:
        if not _TASK_ID.fullmatch(task_id):
            raise UnsafePathError(
                "Task id must use lowercase letters, digits, and hyphens (max 64 characters)"
            )
        path = (self.root / "tasks" / task_id).resolve(strict=False)
        if not path.is_relative_to(self.root):
            raise UnsafePathError(f"Task path escapes DeepWork state root: {task_id}")
        return path

    def create_task(self, profile: TaskProfile, session_id: str | None = None) -> TaskState:
        self.ensure_base()
        task_dir = self.task_dir(profile.task_id)
        if task_dir.exists():
            raise StateConflictError(f"DeepWork task already exists: {profile.task_id}")
        task_dir.mkdir(parents=True)
        state = TaskState(
            task_id=profile.task_id,
            phase=profile_to_initial_phase(profile),
            completed_phases=(profile_to_initial_phase(profile),),
            session_id=session_id,
        )
        with self.lock(profile.task_id):
            self._atomic_json(task_dir / "task-profile.json", profile.to_dict())
            self._atomic_json(task_dir / "task.json", state.to_dict())
            self._append_audit(
                task_dir,
                {"at": utc_now(), "event": "task_created", "revision": 0},
            )
        self._write_pointer(self.root / "current.json", profile.task_id)
        if session_id:
            self._write_pointer(self._session_path(session_id), profile.task_id)
        return state

    def read_state(self, task_id: str) -> TaskState:
        path = self.task_dir(task_id) / "task.json"
        try:
            return TaskState.from_dict(self._read_json(path))
        except (ValueError, TypeError) as exc:
            raise InvalidStateError(f"Cannot load {path}: {exc}") from exc

    def read_profile(self, task_id: str) -> TaskProfile:
        path = self.task_dir(task_id) / "task-profile.json"
        try:
            return TaskProfile.from_dict(self._read_json(path))
        except (ValueError, TypeError) as exc:
            raise InvalidStateError(f"Cannot load {path}: {exc}") from exc

    def write_state(self, state: TaskState, *, expected_revision: int) -> TaskState:
        task_dir = self.task_dir(state.task_id)
        with self.lock(state.task_id):
            current = self.read_state(state.task_id)
            if current.revision != expected_revision:
                raise StateConflictError(
                    f"Task {state.task_id} changed concurrently: expected revision "
                    f"{expected_revision}, found {current.revision}"
                )
            updated = TaskState(
                task_id=state.task_id,
                phase=state.phase,
                completed_phases=state.completed_phases,
                revision=expected_revision + 1,
                session_id=state.session_id,
                stop_fingerprints=state.stop_fingerprints,
                updated_at=utc_now(),
            )
            self._atomic_json(task_dir / "task.json", updated.to_dict())
            self._append_audit(
                task_dir,
                {
                    "at": updated.updated_at,
                    "event": "state_updated",
                    "phase": updated.phase.value,
                    "revision": updated.revision,
                },
            )
            return updated

    def write_artifact(self, task_id: str, name: str, data: dict[str, Any]) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9-]*\.json", name):
            raise UnsafePathError(f"Invalid DeepWork artifact name: {name}")
        task_dir = self.task_dir(task_id)
        with self.lock(task_id):
            self._atomic_json(task_dir / name, data)
            self._append_audit(
                task_dir,
                {"at": utc_now(), "event": "artifact_written", "artifact": name},
            )

    def read_artifact(self, task_id: str, name: str) -> dict[str, Any]:
        return self._read_json(self.task_dir(task_id) / name)

    def artifact_exists(self, task_id: str, name: str) -> bool:
        return (self.task_dir(task_id) / name).is_file()

    def current_task_id(self, session_id: str | None = None) -> str | None:
        path = self._session_path(session_id) if session_id else self.root / "current.json"
        if not path.is_file():
            return None
        data = self._read_json(path)
        task_id = data.get("task_id")
        return str(task_id) if isinstance(task_id, str) else None

    def set_current(self, task_id: str, session_id: str | None = None) -> None:
        self.task_dir(task_id)
        self.ensure_base()
        self._write_pointer(self.root / "current.json", task_id)
        if session_id:
            self._write_pointer(self._session_path(session_id), task_id)

    @contextmanager
    def lock(
        self,
        task_id: str,
        *,
        timeout_seconds: float = 2.0,
        stale_seconds: float = 30.0,
    ) -> Iterator[None]:
        task_dir = self.task_dir(task_id)
        task_dir.mkdir(parents=True, exist_ok=True)
        lock_path = task_dir / ".lock"
        deadline = time.monotonic() + timeout_seconds
        acquired = False
        while not acquired:
            try:
                descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                    json.dump({"pid": os.getpid(), "created": time.time()}, handle)
                    handle.flush()
                    os.fsync(handle.fileno())
                acquired = True
            except FileExistsError:
                self._recover_stale_lock(lock_path, stale_seconds)
                if time.monotonic() >= deadline:
                    raise StateConflictError(
                        f"Timed out waiting for DeepWork task lock: {task_id}"
                    ) from None
                time.sleep(0.025)
        try:
            yield
        finally:
            try:
                lock_path.unlink()
            except FileNotFoundError:
                pass

    def _recover_stale_lock(self, path: Path, stale_seconds: float) -> None:
        try:
            data = self._read_json(path)
            created = float(data.get("created", 0))
            pid = int(data.get("pid", -1))
        except (InvalidStateError, TypeError, ValueError):
            created, pid = 0.0, -1
        if time.time() - created > stale_seconds and not _pid_alive(pid):
            try:
                path.unlink()
            except FileNotFoundError:
                pass

    def _session_path(self, session_id: str | None) -> Path:
        if not session_id:
            return self.root / "sessions" / "none.json"
        digest = hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:24]
        return self.root / "sessions" / f"{digest}.json"

    def _write_pointer(self, path: Path, task_id: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._atomic_json(path, {"schema_version": 1, "task_id": task_id})

    def _read_json(self, path: Path) -> dict[str, Any]:
        try:
            if path.stat().st_size > _MAX_JSON_BYTES:
                raise InvalidStateError(f"JSON file exceeds {_MAX_JSON_BYTES} bytes: {path}")
            value = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise InvalidStateError(f"Required DeepWork file is missing: {path}") from exc
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise InvalidStateError(f"DeepWork JSON is invalid at {path}: {exc}") from exc
        if not isinstance(value, dict):
            raise InvalidStateError(f"DeepWork JSON root must be an object: {path}")
        return value

    def _atomic_json(self, path: Path, data: dict[str, Any]) -> None:
        self._reject_symlink_path(path.parent)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if len(payload.encode("utf-8")) > _MAX_JSON_BYTES:
            raise InvalidStateError(f"Refusing to write oversized DeepWork JSON: {path}")
        descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        temp_path = Path(temporary)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, path)
        finally:
            temp_path.unlink(missing_ok=True)

    def _append_audit(self, task_dir: Path, entry: dict[str, Any]) -> None:
        path = task_dir / "audit.jsonl"
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    def _reject_symlink_path(self, path: Path) -> None:
        current = path
        while current != current.parent:
            if current.exists() and current.is_symlink():
                raise UnsafePathError(f"DeepWork state path cannot traverse a symlink: {current}")
            if current == self.root.parent:
                break
            current = current.parent


def profile_to_initial_phase(profile: TaskProfile) -> Phase:
    del profile
    return Phase.TRIAGED
