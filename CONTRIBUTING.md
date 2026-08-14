# Contributing to DeepWork

Thank you for improving DeepWork. Small, focused changes with explicit evidence are easiest to review.

## Development setup

```bash
git clone https://github.com/brutalstein/deepwork.git
cd deepwork
uv sync --extra dev
uv run pytest --cov=deepwork
uv run ruff check .
uv run mypy src tests
```

Python 3.11 or newer is required. Runtime code remains standard-library-only unless a dependency provides a clearly justified capability.

## Pull requests

1. Open an issue first for behavior or architecture changes.
2. Add or update a failing test before changing gate, state, installer, or adapter behavior.
3. Keep platform-neutral policy out of host adapters.
4. Update hook contract fixtures when a host schema changes and cite the primary source.
5. Run `python scripts/sync_plugin_skills.py` after changing the canonical portable skill.
6. Update documentation and `CHANGELOG.md` for user-visible behavior.

Do not include credentials, private prompts, fabricated benchmark results, or generated dependency caches. By participating, you agree to the [Code of Conduct](CODE_OF_CONDUCT.md).
