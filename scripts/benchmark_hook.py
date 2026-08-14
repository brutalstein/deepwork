"""Measure the in-process local hook hot path on the current machine."""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from deepwork.adapters import CodexAdapter
from deepwork.runtime import process_hook


def payload(root: Path, event: str, **values: Any) -> dict[str, Any]:
    return {
        "hook_event_name": event,
        "session_id": "benchmark-session",
        "cwd": str(root),
        **values,
    }


def _summary(durations: list[float]) -> dict[str, float | int]:
    ordered = sorted(durations)
    iterations = len(ordered)
    return {
        "iterations": iterations,
        "median_ms": round(statistics.median(ordered), 3),
        "p95_ms": round(ordered[max(0, int(iterations * 0.95) - 1)], 3),
        "max_ms": round(max(ordered), 3),
    }


def benchmark(iterations: int, subprocess_iterations: int) -> dict[str, Any]:
    adapter = CodexAdapter()
    with tempfile.TemporaryDirectory(prefix="deepwork-hook-benchmark-") as directory:
        root = Path(directory)
        process_hook(
            adapter,
            payload(root, "UserPromptSubmit", prompt="Add a caching endpoint"),
        )
        request = payload(
            root,
            "PreToolUse",
            tool_name="Read",
            tool_use_id="benchmark-call",
            tool_input={"file_path": "src/api.py"},
        )
        in_process = []
        for _ in range(iterations):
            started = time.perf_counter_ns()
            process_hook(adapter, request)
            in_process.append((time.perf_counter_ns() - started) / 1_000_000)
        serialized = json.dumps(request)
        process_durations = []
        for _ in range(subprocess_iterations):
            started = time.perf_counter_ns()
            # Fixed interpreter/module command; stdin contains the measured hook payload.
            completed = subprocess.run(
                [sys.executable, "-m", "deepwork.hook", "--host", "codex"],
                input=serialized,
                text=True,
                capture_output=True,
                check=False,
                timeout=10,
            )
            if completed.returncode != 0:
                raise RuntimeError(completed.stderr or completed.stdout)
            process_durations.append((time.perf_counter_ns() - started) / 1_000_000)
    return {
        "schema_version": 1,
        "in_process": _summary(in_process),
        "fresh_process": _summary(process_durations),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "scope": "Codex PreToolUse read path with local state; no network access",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=500)
    parser.add_argument("--subprocess-iterations", type=int, default=50)
    args = parser.parse_args()
    if args.iterations < 1 or args.subprocess_iterations < 1:
        parser.error("iteration counts must be positive")
    print(json.dumps(benchmark(args.iterations, args.subprocess_iterations), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
