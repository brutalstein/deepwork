"""Capture comparable external-agent runs without inventing model results."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

VARIANTS = ("baseline", "skill-only", "skill-hooks", "full")


def run_variant(variant: str, command: str | None, cases_path: Path) -> dict[str, Any]:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))["cases"]
    if command is None:
        return {
            "schema_version": 1,
            "variant": variant,
            "status": "NOT RUN",
            "reason": "external model command was not provided",
            "runs": [],
        }
    argv = shlex.split(command, posix=os.name != "nt")
    if not argv:
        raise ValueError("--command must contain an executable")
    runs = []
    for case in cases:
        started = time.perf_counter()
        environment = os.environ.copy()
        environment["DEEPWORK_EVAL_VARIANT"] = variant
        # The executable is an explicit evaluator input; shell execution is disabled.
        completed = subprocess.run(  # noqa: S603
            argv,
            input=case["prompt"],
            text=True,
            capture_output=True,
            check=False,
            timeout=900,
            env=environment,
        )
        runs.append(
            {
                "case_id": case["id"],
                "exit_code": completed.returncode,
                "duration_seconds": round(time.perf_counter() - started, 3),
                "output_characters": len(completed.stdout),
                "stdout": completed.stdout,
                "stderr": completed.stderr,
            }
        )
    return {
        "schema_version": 1,
        "variant": variant,
        "status": "CAPTURED_UNGRADED",
        "captured_at": datetime.now(UTC).isoformat(),
        "runs": runs,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=VARIANTS, required=True)
    parser.add_argument(
        "--command", help="Agent executable and fixed arguments; prompt is sent on stdin"
    )
    parser.add_argument("--cases", type=Path, default=Path(__file__).parent / "cases.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run_variant(args.variant, args.command, args.cases)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
