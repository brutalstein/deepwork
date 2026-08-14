"""Small typed models shared by every DeepWork component."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


class ResearchLevel(IntEnum):
    TRIVIAL = 0
    LOCALIZED = 1
    FEATURE = 2
    SUBSYSTEM = 3
    ARCHITECTURE = 4
    SAFETY_CRITICAL = 5


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Phase(StrEnum):
    UNCLASSIFIED = "UNCLASSIFIED"
    TRIAGED = "TRIAGED"
    REPO_UNDERSTOOD = "REPO_UNDERSTOOD"
    DOMAINS_MAPPED = "DOMAINS_MAPPED"
    GAPS_IDENTIFIED = "GAPS_IDENTIFIED"
    RESEARCHED = "RESEARCHED"
    DESIGNED = "DESIGNED"
    IMPLEMENTING = "IMPLEMENTING"
    VERIFYING = "VERIFYING"
    COMPLETE = "COMPLETE"


class EventKind(StrEnum):
    SESSION_STARTED = "SESSION_STARTED"
    TASK_SUBMITTED = "TASK_SUBMITTED"
    TOOL_REQUESTED = "TOOL_REQUESTED"
    TOOL_COMPLETED = "TOOL_COMPLETED"
    AGENT_STOPPING = "AGENT_STOPPING"


class ActionKind(StrEnum):
    READ = "READ"
    RESEARCH = "RESEARCH"
    STATE_WRITE = "STATE_WRITE"
    SOURCE_CODE_WRITE = "SOURCE_CODE_WRITE"
    TEST_WRITE = "TEST_WRITE"
    CONFIG_WRITE = "CONFIG_WRITE"
    COMMAND_SAFE = "COMMAND_SAFE"
    COMMAND_MUTATING = "COMMAND_MUTATING"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True, slots=True)
class TaskProfile:
    task_id: str
    summary: str
    intent: str
    research_level: ResearchLevel
    reason_codes: tuple[str, ...]
    risk: dict[str, RiskLevel]
    uncertainty: str
    blast_radius: str
    temporal_sensitivity: str
    requires_external_research: bool
    requires_repo_reconnaissance: bool
    semantic_review_required: bool
    created_at: str = field(default_factory=utc_now)
    schema_version: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "task_id": self.task_id,
            "summary": self.summary,
            "intent": self.intent,
            "research_level": int(self.research_level),
            "reason_codes": list(self.reason_codes),
            "risk": {key: value.value for key, value in self.risk.items()},
            "uncertainty": self.uncertainty,
            "blast_radius": self.blast_radius,
            "temporal_sensitivity": self.temporal_sensitivity,
            "requires_external_research": self.requires_external_research,
            "requires_repo_reconnaissance": self.requires_repo_reconnaissance,
            "semantic_review_required": self.semantic_review_required,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TaskProfile:
        if data.get("schema_version") != 1:
            raise ValueError("task-profile.json: $.schema_version must be 1")
        try:
            risk = {str(key): RiskLevel(value) for key, value in dict(data["risk"]).items()}
            return cls(
                task_id=str(data["task_id"]),
                summary=str(data["summary"]),
                intent=str(data["intent"]),
                research_level=ResearchLevel(int(data["research_level"])),
                reason_codes=tuple(str(item) for item in data["reason_codes"]),
                risk=risk,
                uncertainty=str(data["uncertainty"]),
                blast_radius=str(data["blast_radius"]),
                temporal_sensitivity=str(data["temporal_sensitivity"]),
                requires_external_research=bool(data["requires_external_research"]),
                requires_repo_reconnaissance=bool(data["requires_repo_reconnaissance"]),
                semantic_review_required=bool(data["semantic_review_required"]),
                created_at=str(data["created_at"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"task-profile.json is invalid: {exc}") from exc


@dataclass(frozen=True, slots=True)
class TaskState:
    task_id: str
    phase: Phase
    completed_phases: tuple[Phase, ...]
    revision: int = 0
    session_id: str | None = None
    stop_fingerprints: dict[str, int] = field(default_factory=dict)
    updated_at: str = field(default_factory=utc_now)
    schema_version: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "task_id": self.task_id,
            "phase": self.phase.value,
            "completed_phases": [phase.value for phase in self.completed_phases],
            "revision": self.revision,
            "session_id": self.session_id,
            "stop_fingerprints": dict(self.stop_fingerprints),
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TaskState:
        if data.get("schema_version") != 1:
            raise ValueError("task.json: $.schema_version must be 1")
        try:
            return cls(
                task_id=str(data["task_id"]),
                phase=Phase(data["phase"]),
                completed_phases=tuple(Phase(item) for item in data["completed_phases"]),
                revision=int(data["revision"]),
                session_id=data.get("session_id"),
                stop_fingerprints={
                    str(key): int(value)
                    for key, value in dict(data.get("stop_fingerprints", {})).items()
                },
                updated_at=str(data["updated_at"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"task.json is invalid: {exc}") from exc


@dataclass(frozen=True, slots=True)
class NormalizedEvent:
    kind: EventKind
    host: str
    session_id: str
    cwd: Path
    hook_event_name: str
    prompt: str | None = None
    permission_mode: str | None = None
    tool_name: str | None = None
    tool_use_id: str | None = None
    tool_input: dict[str, Any] = field(default_factory=dict)
    tool_response: Any = None
    stop_hook_active: bool = False
    last_assistant_message: str | None = None
    raw_extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class GateDecision:
    allowed: bool
    status: str
    code: str
    summary: str
    missing: tuple[str, ...] = ()
    remediation: tuple[str, ...] = ()
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "status": self.status,
            "code": self.code,
            "summary": self.summary,
            "missing": list(self.missing),
            "remediation": list(self.remediation),
            "details": self.details,
        }


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"
