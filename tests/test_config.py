from __future__ import annotations

from pathlib import Path

import pytest

from deepwork.config import load_config
from deepwork.errors import InvalidStateError


def test_repository_config_and_explicit_override(tmp_path: Path) -> None:
    (tmp_path / ".deepwork.toml").write_text(
        'mode = "strict"\n[research]\nmax_level = 4\n[gates]\ncompletion = false\n',
        encoding="utf-8",
    )
    explicit = tmp_path / "override.toml"
    explicit.write_text("[research]\nmax_level = 2\n", encoding="utf-8")

    config = load_config(tmp_path, explicit)

    assert config.mode == "strict"
    assert config.max_research_level == 2
    assert config.completion_gate is False


def test_invalid_mode_is_rejected(tmp_path: Path) -> None:
    (tmp_path / ".deepwork.toml").write_text('mode = "reckless"\n', encoding="utf-8")

    with pytest.raises(InvalidStateError, match="config mode"):
        load_config(tmp_path)


@pytest.mark.parametrize(
    "body",
    [
        "[research]\nmax_level = 6\n",
        "[gates]\nmax_stop_blocks = -1\n",
        "not valid toml = [",
    ],
)
def test_invalid_config_values_are_rejected(tmp_path: Path, body: str) -> None:
    (tmp_path / ".deepwork.toml").write_text(body, encoding="utf-8")

    with pytest.raises(InvalidStateError):
        load_config(tmp_path)


@pytest.mark.parametrize(
    "body",
    [
        "mode = 1\n",
        "research = 1\n",
        "[research]\nmax_level = true\n",
        '[research]\nexternal_sources = "sometimes"\n',
        'state_dir = ""\n',
        '[gates]\nimplementation = "yes"\n',
        "[artifacts]\npersist = 1\n",
        '[logging]\nlevel = "noisy"\n',
        "[gates]\nmax_stop_blocks = true\n",
    ],
)
def test_invalid_config_types_are_rejected(tmp_path: Path, body: str) -> None:
    (tmp_path / ".deepwork.toml").write_text(body, encoding="utf-8")

    with pytest.raises(InvalidStateError):
        load_config(tmp_path)
