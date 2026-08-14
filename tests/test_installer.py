from __future__ import annotations

import json
from pathlib import Path

import pytest

from deepwork.errors import InvalidStateError
from deepwork.installer import install, installation_status, resolve_paths, uninstall


def test_install_reinstall_uninstall_preserves_unrelated_config(tmp_path: Path) -> None:
    paths = resolve_paths("codex", "project", tmp_path)
    paths.config.parent.mkdir(parents=True)
    paths.config.write_text(
        json.dumps(
            {
                "custom": {"keep": True},
                "hooks": {"PreToolUse": [{"matcher": "Read", "hooks": [{"command": "other"}]}]},
            }
        ),
        encoding="utf-8",
    )

    first = install("codex", "project", tmp_path)
    second = install("codex", "project", tmp_path)
    configured = json.loads(paths.config.read_text(encoding="utf-8"))

    assert first["status"] == second["status"] == "installed"
    assert configured["custom"] == {"keep": True}
    assert len(configured["hooks"]["SessionStart"]) == 1
    assert len(configured["hooks"]["PreToolUse"]) == 2
    assert (paths.skill / "SKILL.md").is_file()

    result = uninstall("codex", "project", tmp_path)
    remaining = json.loads(paths.config.read_text(encoding="utf-8"))

    assert result["warnings"] == []
    assert remaining == {
        "custom": {"keep": True},
        "hooks": {"PreToolUse": [{"hooks": [{"command": "other"}], "matcher": "Read"}]},
    }
    assert not paths.skill.exists()
    assert not paths.receipt.exists()


def test_uninstall_preserves_modified_skill(tmp_path: Path) -> None:
    paths = resolve_paths("claude", "project", tmp_path)
    install("claude", "project", tmp_path)
    (paths.skill / "local-note.md").write_text("keep me", encoding="utf-8")

    result = uninstall("claude", "project", tmp_path)

    assert result["warnings"]
    assert paths.skill.is_dir()
    assert paths.receipt.is_file()


def test_uninstall_preserves_modified_handler(tmp_path: Path) -> None:
    paths = resolve_paths("claude", "project", tmp_path)
    install("claude", "project", tmp_path)
    config = json.loads(paths.config.read_text(encoding="utf-8"))
    config["hooks"]["Stop"][0]["hooks"][0]["command"] += " --changed"
    paths.config.write_text(json.dumps(config), encoding="utf-8")

    result = uninstall("claude", "project", tmp_path)
    remaining = json.loads(paths.config.read_text(encoding="utf-8"))

    assert result["warnings"]
    assert remaining["hooks"]["Stop"]


def test_status_and_not_installed_uninstall(tmp_path: Path) -> None:
    before = installation_status("codex", "project", tmp_path)
    result = uninstall("codex", "project", tmp_path)

    assert before["installed"] is False
    assert result["status"] == "not_installed"


def test_install_rejects_malformed_hook_table(tmp_path: Path) -> None:
    paths = resolve_paths("codex", "project", tmp_path)
    paths.config.parent.mkdir(parents=True)
    paths.config.write_text('{"hooks": []}', encoding="utf-8")

    with pytest.raises(InvalidStateError, match=r"\$\.hooks"):
        install("codex", "project", tmp_path)


def test_install_rejects_user_modified_skill(tmp_path: Path) -> None:
    paths = resolve_paths("codex", "project", tmp_path)
    install("codex", "project", tmp_path)
    (paths.skill / "SKILL.md").write_text("changed", encoding="utf-8")

    with pytest.raises(InvalidStateError, match="Refusing to overwrite"):
        install("codex", "project", tmp_path)


@pytest.mark.parametrize(("host", "scope"), [("other", "user"), ("codex", "global")])
def test_resolve_paths_rejects_unknown_values(tmp_path: Path, host: str, scope: str) -> None:
    with pytest.raises(ValueError):
        resolve_paths(host, scope, tmp_path)
