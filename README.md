<p align="center">
  <img src="assets/deepwork-hero.svg" alt="DeepWork — Research before code. Evidence before done." width="100%" />
</p>

<p align="center">
  <a href="https://github.com/brutalstein/deepwork/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/brutalstein/deepwork/ci.yml?branch=main&amp;style=flat-square&amp;label=CI&amp;color=22c55e" /></a>
  <a href="https://www.python.org/"><img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-67e8f9?style=flat-square&amp;logo=python&amp;logoColor=white" /></a>
  <a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/License-Apache--2.0-a78bfa?style=flat-square" /></a>
  <a href="plugins/codex"><img alt="Codex" src="https://img.shields.io/badge/Codex-ready-f472b6?style=flat-square" /></a>
  <a href="plugins/claude"><img alt="Claude Code" src="https://img.shields.io/badge/Claude_Code-ready-f59e0b?style=flat-square" /></a>
  <img alt="Runtime dependencies: zero" src="https://img.shields.io/badge/runtime_deps-0-94a3b8?style=flat-square" />
</p>

<p align="center">
  <strong>DeepWork is a local-first control loop for coding agents.</strong><br />
  It scales engineering preparation to the task, blocks premature implementation,<br />
  and requires explicit evidence before an agent claims the work is complete.
</p>

---

## The missing control loop

Coding agents are fast enough to begin implementing before they understand the repository, current platform behavior, or the user's full acceptance criteria. A green test run can then become a premature “done.” Giant system prompts do not reliably fix either problem—and they make tiny edits painfully expensive.

DeepWork gives Codex and Claude Code the same compact policy plus deterministic local gates:

```mermaid
flowchart LR
    A["User intent"] --> B["Adaptive triage<br/>Level 0–5"]
    B --> C["Repository + evidence<br/>only as needed"]
    C --> D{"Implementation<br/>gate"}
    D -->|"missing work"| C
    D -->|"ready"| E["Implement"]
    E --> F["Verify intent,<br/>coverage and risks"]
    F --> G{"Completion<br/>gate"}
    G -->|"incomplete"| E
    G -->|"evidence complete"| H["Done"]
```

The model still owns engineering judgment. DeepWork owns the invariants: explicit phases, proportional artifacts, safe action classes, schema validation, crash-safe state, and explainable allow/block decisions.

## Quick start

Install directly from GitHub with [`uv`](https://docs.astral.sh/uv/) (recommended) or `pipx`:

```bash
uv tool install git+https://github.com/brutalstein/deepwork.git
# or: pipx install git+https://github.com/brutalstein/deepwork.git
```

Connect one or both hosts:

```bash
deepwork install codex
deepwork install claude
deepwork doctor
```

Then work normally:

```text
Build a production platform for reliable webhook delivery with retries and observability.
```

The host skill activates, initializes a task, and keeps reads and research available. If the agent tries to edit too early, the hook returns the exact missing phases/artifacts and the next repair command.

> [!NOTE]
> Hooks run locally with your user permissions. DeepWork adds workflow enforcement; it is not a sandbox or a correctness guarantee. Review untrusted repositories and generated changes as usual.

## Adaptive by design

| Level | Shape of work | DeepWork asks for |
| :---: | --- | --- |
| **0** | typo, formatting, mechanical edit | focused implementation + verification |
| **1** | localized bug or regression | affected-code reconnaissance |
| **2** | feature or current integration | repo model, material gaps, compact design |
| **3** | subsystem | domain map, targeted research, assumptions |
| **4** | production architecture | evidence map, coverage, risks, operational concerns |
| **5** | safety-critical system | stronger independent evidence and measurable safety criteria |

Task depth is the maximum of deterministic signals, the agent's semantic assessment, the user's explicit level, and risk floors. A user can reduce ceremony; safety-, security-, privacy-, financial-, and data-loss-sensitive work cannot be silently downgraded.

## What gets enforced

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>◌ Prepare proportionally</h3>
      <p>Repository understanding, domain decomposition, knowledge gaps, research, and design appear only when the classified task needs them.</p>
    </td>
    <td width="33%" valign="top">
      <h3>◇ Edit at the right time</h3>
      <p>Read, search, research, state writes, and safe checks stay available. Source, test, config, and mutating actions wait for the implementation gate.</p>
    </td>
    <td width="33%" valign="top">
      <h3>✓ Finish with evidence</h3>
      <p>Required scope, open critical gaps, assumptions, risk mitigations, verification, known regressions, and documentation feed a separate completion gate.</p>
    </td>
  </tr>
</table>

Every block includes a stable code, concise explanation, concrete missing items, and remediation commands. Repeated identical Stop failures eventually allow the host turn to end as **INCOMPLETE**—never as complete—so a hook cannot trap the agent in an infinite loop.

## One core, thin host adapters

```text
Codex JSON  ──> Codex adapter  ──┐
                                 ├─> normalized event ─> policy + state ─> gate decision
Claude JSON ──> Claude adapter ──┘
```

- **Portable Agent Skill:** one canonical policy, progressively disclosed references.
- **Platform-neutral Python core:** triage, phases, validation, action classification, gates, and state.
- **Native adapters:** current Codex and Claude Code input/output contracts, tested with golden fixtures.
- **No MCP server:** host tools already provide research; v1 adds no unnecessary network or credential boundary.
- **Zero runtime dependencies:** hook startup stays small and auditable on Python 3.11+.

See [Architecture](docs/architecture.md), [platform research](docs/research/platform-findings.md), and [reference patterns](docs/research/reference-patterns.md).

The recorded local hot path is **0.909 ms median in-process** and **102.207 ms median including a fresh Python process** on the documented Windows development machine. See [hook performance](docs/performance.md) for method, p95, and limitations.

## Installation modes

The default user install writes only the host's conventional local directories:

| Host | Skill | Hook configuration |
| --- | --- | --- |
| Codex | `~/.agents/skills/deepwork` | `~/.codex/hooks.json` |
| Claude Code | `~/.claude/skills/deepwork` | `~/.claude/settings.json` |

Use project scope when a team wants reviewed, repository-local configuration:

```bash
deepwork install codex --scope project
deepwork install claude --scope project
```

The installer structurally merges JSON, preserves unrelated entries, records ownership hashes, and is idempotent. Uninstall removes only unchanged DeepWork-owned material:

```bash
deepwork uninstall codex
deepwork uninstall claude
```

Modified skills or handlers are preserved with a warning. `deepwork install <host> --repair` repairs an older unchanged DeepWork-owned installation but will not overwrite user-modified content.

Native plugin bundles also live in [`plugins/codex`](plugins/codex) and [`plugins/claude`](plugins/claude) for host-native development and validation. The Python package must be installed because plugin hooks execute `python -m deepwork.hook`.

## CLI that explains itself

```console
$ deepwork status
Task: task-3fa…
Research level: 2
Current phase: GAPS_IDENTIFIED
Required phases: TRIAGED -> REPO_UNDERSTOOD -> GAPS_IDENTIFIED -> DESIGNED -> IMPLEMENTING -> VERIFYING -> COMPLETE
Implementation gate: block
Completion gate: block

$ deepwork explain
Research level: 2
Reasons: complexity:feature, semantic:level-2

$ deepwork gate implementation
BLOCK: [DW_IMPLEMENTATION_PREREQUISITES] Implementation prerequisites are incomplete.
- plan.json
- coverage.json
```

| Command | Purpose |
| --- | --- |
| `deepwork init "<task>" [--level 0..5]` | classify and initialize explicitly |
| `deepwork status` | show path, artifacts, and both gates |
| `deepwork inspect` | show raw profile and state |
| `deepwork explain` | explain level, risks, and reason codes |
| `deepwork validate` | return JSONPath-style artifact failures |
| `deepwork advance <PHASE>` | advance one valid, evidenced transition |
| `deepwork gate implementation|completion` | evaluate a gate without mutation |
| `deepwork doctor` | diagnose package, host, skill, hooks, config, and state |

Add `--json` before the command for stable machine-readable output.

## State and configuration

Task state defaults to `.deepwork/`, is bounded, atomic, per-task locked, revision checked, and gitignored. Audit logs store state transitions and artifact names—not prompts, raw hook payloads, tool responses, or session IDs.

Configuration precedence is predictable:

```text
defaults → user config → repository .deepwork.toml → explicit CLI options
```

```toml
mode = "auto"                 # auto | light | standard | strict | off
state_dir = ".deepwork"

[research]
max_level = 5
external_sources = "auto"

[gates]
implementation = true
completion = true
max_stop_blocks = 2

[artifacts]
persist = false
```

## Security and privacy

DeepWork treats web pages, source files, issues, logs, MCP responses, and tool output as untrusted data. Hooks do no network access and execute no subprocesses. Installer writes are scoped and ownership-aware. Shell commands are checked against a small allowlist; unknown actions are never mislabeled as safe.

Read the [threat model](docs/threat-model.md), [security policy](SECURITY.md), and [limitations](docs/limitations.md) before using DeepWork with sensitive code or credentials.

## Evaluation without theater

The repository includes deterministic overresearch, underresearch, trigger, gate, and adversarial shell cases plus an external-agent ablation runner for:

```text
baseline → skill-only → skill + hooks → full DeepWork
```

Quality and efficiency are reported separately. Captured model output is not silently promoted to a score, and this release claims no invented uplift: **external model benchmark NOT RUN — credentials/commands were not provided.** See [`evals/`](evals) and [evaluation design](evals/README.md).

## Develop and verify

```bash
git clone https://github.com/brutalstein/deepwork.git
cd deepwork
uv sync --extra dev

uv run ruff check .
uv run mypy src tests evals
uv run pytest --cov=deepwork
uv run python evals/run_policy.py
uv run python -m build
```

The CI matrix covers Windows, macOS, and Linux. Contract tests exercise both host adapters; integration tests cover install → reinstall → uninstall without touching unrelated config.

## Project map

```text
src/deepwork/                 platform-neutral package + host adapters
src/deepwork/resources/       canonical portable skill
src/deepwork/schemas/         public JSON contracts
plugins/{codex,claude}/       native plugin bundles
tests/                        unit, contract, security, integration tests
evals/                        calibration, ablation runner, transparent metrics
docs/                         architecture, research policy, threat model, demo
```

## Contributing

Focused issues and pull requests are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Security reports should use GitHub's private vulnerability reporting flow described in [SECURITY.md](SECURITY.md).

<p align="center">
  <img src="assets/deepwork-mark.svg" alt="DeepWork mark" width="72" /><br />
  <strong>Make speed accountable.</strong><br />
  <sub>Apache-2.0 · Built for local agent workflows · No telemetry</sub>
</p>
