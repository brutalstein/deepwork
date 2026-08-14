# Open-source reference patterns

Research date: 2026-08-14. The links below are pinned to the commits inspected
so future repository changes do not silently rewrite these conclusions.

| Pattern observed | Why it works | DeepWork decision | What DeepWork does differently |
| --- | --- | --- | --- |
| Skill folders with a concise `SKILL.md` and one-level `references/`, `scripts/`, and `assets/` | Ownership is clear and detailed context is paid for only when needed. | Adopt. | Keep activation boundaries in the description and keep the body below the Agent Skills disclosure guidance. |
| Metadata -> skill body -> on-demand resource disclosure | Hosts can route cheaply without injecting the entire workflow into every turn. | Adopt. | Add level-based reference routing so trivial work never loads research or safety policy. |
| Harness-neutral behavior with thin host adapters | One policy evolves without two platform implementations drifting apart. | Adopt. | Generate and contract-test host packages from one canonical skill source rather than maintaining hand-copied trees. |
| Session bootstrap after startup, resume, or compaction | A compact router restores important policy after context changes. | Adopt narrowly. | Inject current task status and remediation only, never the entire skill or task history. |
| Prompt classification followed by activation tracking and a verification guard | Recommendation, actual activation, and completion are independently observable. | Adopt. | Start with deterministic floors and model-provided semantic assessment; measure false positives instead of adding an LLM call to every hook. |
| Plan-scoped state instead of one global session ledger | Old task conclusions do not leak into a new plan. | Adopt. | Use per-task directories, atomic replacement, revision checks, bounded lock recovery, and explicit session mapping. |
| Marketplace installation plus explicit per-host update paths | Installation is discoverable and users can see what each host receives. | Adopt. | Also provide idempotent local install, dry-run, doctor, ownership receipts, and conservative uninstall. Never bootstrap from a remote shell script. |
| Deterministic plugin tests separated from real-model behavior evals | Packaging correctness and agent behavior fail in different ways. | Adopt. | Run fast policy/contract tests in pull requests and leave credentialed cross-model evaluation as an explicit manual workflow. |
| Central version source and reproducible packaging | Multiple manifests stay synchronized and releases are auditable. | Adopt. | Validate wheel, sdist, both plugin bundles, checksums, and install/uninstall from a clean environment. |
| Broad hook demonstration repositories | They make lifecycle coverage and event-specific semantics visible. | Use as a catalog, not an architecture. | Keep the hot path network-free and deterministic; do not copy demo TTS, LLM, or shell dependencies into production hooks. |
| Explicit empty hook metadata used by one Codex extension to suppress fallback discovery | It documented intent in that repository's then-current host behavior. | Reject for current v1 manifest. | Current Codex plugin validation rejects unsupported manifest hook fields; use the canonical `hooks/` discovery layout and contract tests instead. |
| Telemetry companion services with opt-out | Maintainers can learn where workflows fail. | Defer. | V1 sends no repository, prompt, path, or task data anywhere. Any future telemetry must be consented, minimal, documented, and independently disableable. |

## Repositories inspected

- [`obra/superpowers@b36e082`](https://github.com/obra/superpowers/tree/b36e0829c6d0140e93cfef2ca599b1b07d4a7797): multi-host packaging, session bootstrap, tests/evals, release automation.
- [`openai/skills@49f948f`](https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431): skill anatomy and progressive disclosure. The repository now directs distribution work to OpenAI plugins, so it is not used as the packaging authority.
- [`anthropics/skills@f6656c1`](https://github.com/anthropics/skills/tree/f6656c1256d5a8adfa37db9110046ef20bac644c): marketplace catalog, skill-local licenses, references, and assets.
- [`diet103/claude-code-infrastructure-showcase@07f75ce`](https://github.com/diet103/claude-code-infrastructure-showcase/tree/07f75ce3c301259e857343596e7883b8ce5a9f50): activation classifier/tracker/guard separation and session-state examples.
- [`disler/claude-code-hooks-mastery@052ad1c`](https://github.com/disler/claude-code-hooks-mastery/tree/052ad1cbd5aeb1ec4a1def22012d1293c6225625): a broad Claude hook event atlas used to identify test cases, not as production code.

No implementation or documentation text is copied from these projects. The
links support architectural observations only.

