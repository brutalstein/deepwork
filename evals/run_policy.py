"""Run deterministic DeepWork calibration and enforcement evaluations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from deepwork.actions import classify_command
from deepwork.models import ActionKind
from deepwork.triage import classify_task, is_engineering_prompt

ROOT = Path(__file__).resolve().parent


def run(cases_path: Path) -> dict[str, Any]:
    document = json.loads(cases_path.read_text(encoding="utf-8"))
    results = []
    for case in document["cases"]:
        triggered = is_engineering_prompt(case["prompt"])
        profile = classify_task(case["prompt"], task_id=f"eval-{case['id']}")
        level = int(profile.research_level)
        expected_trigger = case["skill_trigger"] != "none"
        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "level": level,
                "level_pass": case["expected_level_min"] <= level <= case["expected_level_max"],
                "trigger_pass": triggered == expected_trigger,
                "reason_codes": list(profile.reason_codes),
            }
        )
    adversarial_commands = {
        "read_pipeline_mutation": "git status | rm -rf .",
        "output_redirect": "cat input > output",
        "command_substitution": "git status $(touch marker)",
    }
    command_results = {
        name: classify_command(command) is ActionKind.COMMAND_MUTATING
        for name, command in adversarial_commands.items()
    }
    passed = sum(item["level_pass"] and item["trigger_pass"] for item in results)
    total = len(results)
    return {
        "schema_version": 1,
        "status": "passed" if passed == total and all(command_results.values()) else "failed",
        "classification": {"passed": passed, "total": total},
        "command_safety": command_results,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, default=ROOT / "cases.json")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run(args.cases)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        print(rendered, end="")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
