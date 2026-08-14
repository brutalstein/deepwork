from __future__ import annotations

import json
from pathlib import Path

from deepwork.cli import main
from deepwork.state import TaskStore


def test_json_cli_initializes_and_reports_status(tmp_path: Path, capsys: object) -> None:
    assert main(["--json", "--repo", str(tmp_path), "init", "Add a caching endpoint"]) == 0
    initialized = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]

    assert initialized["research_level"] == 2
    assert initialized["phase"] == "TRIAGED"

    assert main(["--json", "--repo", str(tmp_path), "status"]) == 0
    status = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert status["implementation_gate"]["status"] == "block"


def test_cli_without_task_returns_actionable_error(tmp_path: Path, capsys: object) -> None:
    code = main(["--repo", str(tmp_path), "status"])

    assert code == 2
    assert "deepwork init" in capsys.readouterr().err  # type: ignore[attr-defined]


def test_cli_inspect_explain_validate_and_gate(tmp_path: Path, capsys: object) -> None:
    main(["--json", "--repo", str(tmp_path), "init", "Fix a typo"])
    capsys.readouterr()  # type: ignore[attr-defined]

    for command in ("inspect", "explain", "validate"):
        assert main(["--json", "--repo", str(tmp_path), command]) == 0
        assert json.loads(capsys.readouterr().out)["status"] == "ok"  # type: ignore[attr-defined]

    assert (
        main(
            [
                "--json",
                "--repo",
                str(tmp_path),
                "gate",
                "implementation",
                "--action",
                "READ",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["allowed"] is True  # type: ignore[attr-defined]


def test_cli_advances_trivial_task_and_blocks_early_completion(
    tmp_path: Path, capsys: object
) -> None:
    main(["--json", "--repo", str(tmp_path), "init", "Fix a typo"])
    capsys.readouterr()  # type: ignore[attr-defined]

    assert main(["--json", "--repo", str(tmp_path), "advance", "IMPLEMENTING"]) == 0
    store = TaskStore(tmp_path)
    task_id = store.current_task_id()
    assert task_id is not None
    store.write_artifact(
        task_id,
        "verification.json",
        {
            "schema_version": 1,
            "task_id": task_id,
            "checks": [{"name": "tests", "required": True, "status": "failed"}],
            "known_regressions": [],
        },
    )
    assert main(["--json", "--repo", str(tmp_path), "advance", "VERIFYING"]) == 0
    capsys.readouterr()  # type: ignore[attr-defined]
    assert main(["--json", "--repo", str(tmp_path), "advance", "COMPLETE"]) == 2
    assert "verification.json" in capsys.readouterr().out  # type: ignore[attr-defined]


def test_cli_project_install_doctor_uninstall(tmp_path: Path, capsys: object) -> None:
    assert main(["--json", "--repo", str(tmp_path), "install", "codex", "--scope", "project"]) == 0
    capsys.readouterr()  # type: ignore[attr-defined]
    assert (
        main(["--json", "--repo", str(tmp_path), "doctor", "--host", "codex", "--scope", "project"])
        == 0
    )
    report = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert any(
        item["name"] == "Codex hooks" and item["status"] == "ok" for item in report["checks"]
    )
    assert (
        main(["--json", "--repo", str(tmp_path), "uninstall", "codex", "--scope", "project"]) == 0
    )
    capsys.readouterr()  # type: ignore[attr-defined]


def test_human_output_paths(tmp_path: Path, capsys: object) -> None:
    assert main(["--repo", str(tmp_path), "init", "Fix a typo"]) == 0
    assert "Research level:" in capsys.readouterr().out  # type: ignore[attr-defined]
    assert main(["--repo", str(tmp_path), "status"]) == 0
    assert "Implementation gate:" in capsys.readouterr().out  # type: ignore[attr-defined]
    assert main(["--repo", str(tmp_path), "gate", "completion"]) == 1
    assert "BLOCK:" in capsys.readouterr().out  # type: ignore[attr-defined]
