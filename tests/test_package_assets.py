from __future__ import annotations

import json
import tomllib
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import deepwork

ROOT = Path(__file__).resolve().parents[1]


def test_every_json_asset_parses() -> None:
    paths = [
        *ROOT.glob("src/deepwork/schemas/*.json"),
        *ROOT.glob("plugins/**/plugin.json"),
        *ROOT.glob("plugins/**/hooks.json"),
        *ROOT.glob("tests/fixtures/**/*.json"),
        ROOT / "evals" / "cases.json",
    ]

    assert paths
    for path in paths:
        assert isinstance(json.loads(path.read_text(encoding="utf-8")), dict), path


def test_plugin_skills_match_canonical_source() -> None:
    source = ROOT / "src" / "deepwork" / "resources" / "portable-skill"
    source_files = {
        path.relative_to(source): path.read_bytes() for path in source.rglob("*") if path.is_file()
    }
    for host in ("codex", "claude"):
        target = ROOT / "plugins" / host / "skills" / "deepwork"
        target_files = {
            path.relative_to(target): path.read_bytes()
            for path in target.rglob("*")
            if path.is_file()
        }
        assert target_files == source_files


def test_svg_brand_assets_are_well_formed_and_accessible() -> None:
    for path in (ROOT / "assets").glob("*.svg"):
        # These are version-controlled project assets, not user-supplied XML.
        tree = ElementTree.parse(path)  # noqa: S314
        root = tree.getroot()
        assert root.tag.endswith("svg")
        assert root.find("{http://www.w3.org/2000/svg}title") is not None
        assert root.find("{http://www.w3.org/2000/svg}desc") is not None


def test_release_versions_are_consistent() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    versions = {
        deepwork.__version__,
        project["project"]["version"],
        json.loads((ROOT / "plugins/codex/.codex-plugin/plugin.json").read_text(encoding="utf-8"))[
            "version"
        ],
        json.loads(
            (ROOT / "plugins/claude/.claude-plugin/plugin.json").read_text(encoding="utf-8")
        )["version"],
    }

    assert versions == {"1.0.0"}
