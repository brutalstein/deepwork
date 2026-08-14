"""Predictable TOML configuration with explicit precedence."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from .errors import InvalidStateError


@dataclass(frozen=True, slots=True)
class DeepWorkConfig:
    mode: str = "auto"
    max_research_level: int = 5
    external_sources: str = "auto"
    implementation_gate: bool = True
    completion_gate: bool = True
    state_dir: str = ".deepwork"
    persist_artifacts: bool = False
    log_level: str = "normal"
    max_stop_blocks: int = 2

    def with_overrides(self, **values: Any) -> DeepWorkConfig:
        known = {key: value for key, value in values.items() if value is not None}
        return replace(self, **known)


def _flatten_config(data: dict[str, Any]) -> dict[str, Any]:
    tables: dict[str, dict[str, Any]] = {}
    for name in ("research", "gates", "artifacts", "logging"):
        value = data.get(name, {})
        if not isinstance(value, dict):
            raise InvalidStateError(f"DeepWork config [{name}] must be a TOML table")
        tables[name] = value
    research = tables["research"]
    gates = tables["gates"]
    artifacts = tables["artifacts"]
    logging = tables["logging"]
    return {
        "mode": data.get("mode"),
        "max_research_level": research.get("max_level"),
        "external_sources": research.get("external_sources"),
        "implementation_gate": gates.get("implementation"),
        "completion_gate": gates.get("completion"),
        "state_dir": data.get("state_dir"),
        "persist_artifacts": artifacts.get("persist"),
        "log_level": logging.get("level"),
        "max_stop_blocks": gates.get("max_stop_blocks"),
    }


def _read_toml(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as handle:
            value = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise InvalidStateError(f"Cannot read DeepWork config {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise InvalidStateError(f"DeepWork config {path} must contain a TOML table")
    return value


def load_config(repo_root: Path, explicit: Path | None = None) -> DeepWorkConfig:
    config = DeepWorkConfig()
    paths = [Path.home() / ".config" / "deepwork" / "config.toml"]
    paths.append(repo_root / ".deepwork.toml")
    if explicit is not None:
        paths.append(explicit)
    for path in paths:
        if path.is_file():
            values = {
                key: value
                for key, value in _flatten_config(_read_toml(path)).items()
                if value is not None
            }
            config = config.with_overrides(**values)
    if not isinstance(config.mode, str):
        raise InvalidStateError("DeepWork config mode must be a string")
    if config.mode not in {"auto", "light", "standard", "strict", "off"}:
        raise InvalidStateError(
            "DeepWork config mode must be auto, light, standard, strict, or off; "
            f"got {config.mode!r}"
        )
    if isinstance(config.max_research_level, bool) or not isinstance(
        config.max_research_level, int
    ):
        raise InvalidStateError("DeepWork config research.max_level must be an integer")
    if not 0 <= config.max_research_level <= 5:
        raise InvalidStateError("DeepWork config research.max_level must be between 0 and 5")
    if config.external_sources not in {"auto", "required", "off"}:
        raise InvalidStateError(
            "DeepWork config research.external_sources must be auto, required, or off"
        )
    if not isinstance(config.state_dir, str) or not config.state_dir.strip():
        raise InvalidStateError("DeepWork config state_dir must be a non-empty string")
    if not isinstance(config.implementation_gate, bool) or not isinstance(
        config.completion_gate, bool
    ):
        raise InvalidStateError("DeepWork config gate settings must be booleans")
    if not isinstance(config.persist_artifacts, bool):
        raise InvalidStateError("DeepWork config artifacts.persist must be a boolean")
    if config.log_level not in {"quiet", "normal", "debug"}:
        raise InvalidStateError("DeepWork config logging.level must be quiet, normal, or debug")
    if isinstance(config.max_stop_blocks, bool) or not isinstance(config.max_stop_blocks, int):
        raise InvalidStateError("DeepWork config gates.max_stop_blocks must be an integer")
    if config.max_stop_blocks < 0:
        raise InvalidStateError("DeepWork config gates.max_stop_blocks must be non-negative")
    return config
