"""Install one built artifact into a clean venv and exercise both hosts."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import venv
from pathlib import Path


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    # All commands are fixed Python/DeepWork entry points inside a fresh temporary venv.
    completed = subprocess.run(  # noqa: S603
        command,
        capture_output=True,
        check=False,
        text=True,
        timeout=180,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"command failed ({completed.returncode}): {command}\n"
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )
    return completed


def smoke(artifact: Path) -> None:
    artifact = artifact.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="deepwork-package-smoke-") as directory:
        root = Path(directory)
        environment = root / "venv"
        venv.EnvBuilder(with_pip=True, clear=True).create(environment)
        scripts = environment / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        deepwork = scripts / ("deepwork.exe" if os.name == "nt" else "deepwork")
        repo = root / "repo"
        repo.mkdir()

        run([str(python), "-m", "pip", "install", str(artifact)])
        version = run([str(deepwork), "--version"]).stdout.strip()
        if not version.startswith("DeepWork "):
            raise RuntimeError(f"unexpected version output: {version}")

        for host in ("codex", "claude"):
            base = [str(deepwork), "--json", "--repo", str(repo)]
            run([*base, "install", host, "--scope", "project"])
            run([*base, "install", host, "--scope", "project"])
            doctor = json.loads(run([*base, "doctor", "--host", host, "--scope", "project"]).stdout)
            if not any(
                item["name"] == f"{host.title()} hooks" and item["status"] == "ok"
                for item in doctor["checks"]
            ):
                raise RuntimeError(f"doctor did not confirm {host} hooks")
            result = json.loads(run([*base, "uninstall", host, "--scope", "project"]).stdout)
            if result["warnings"]:
                raise RuntimeError(f"unexpected uninstall warnings: {result['warnings']}")
        print(f"PASS {artifact.name} ({version})")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact", type=Path)
    args = parser.parse_args()
    smoke(args.artifact)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
