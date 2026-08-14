"""Copy the canonical portable skill into native plugin bundles."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "deepwork" / "resources" / "portable-skill"
TARGETS = (
    ROOT / "plugins" / "codex" / "skills" / "deepwork",
    ROOT / "plugins" / "claude" / "skills" / "deepwork",
)


def main() -> None:
    if not (SOURCE / "SKILL.md").is_file():
        raise SystemExit(f"Canonical skill not found: {SOURCE}")
    for target in TARGETS:
        if target.exists():
            shutil.rmtree(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(SOURCE, target)
        print(f"synced {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
