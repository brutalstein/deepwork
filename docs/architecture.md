# Architecture

DeepWork is a local-first control layer around coding agents. The model owns
semantic engineering judgment; the deterministic core owns process invariants.

```text
Agent
  -> portable skill policy
  -> task triage
  -> explicit state machine
  -> proportional research workflow
  -> gate validation
  -> implementation
  -> verification and completion audit
```

## Boundaries

```text
Codex payload ----> Codex adapter ----+
                                      |
                                      v
                              normalized events
                                      |
                                      v
Claude payload ---> Claude adapter -> core policy + task state
                                      |
                                      v
                                gate decision
                                      |
                 +--------------------+--------------------+
                 v                                         v
          Codex response                           Claude response
```

The core never reads native hook fields directly. Adapters validate host
payloads and convert them into `SessionStarted`, `TaskSubmitted`,
`ToolRequested`, `ToolCompleted`, or `AgentStopping` events. The same gate
decision is then rendered with the host's documented response shape.

## Main components

### Triage

Research level is the maximum of four explainable inputs:

1. deterministic complexity signals,
2. the agent's semantic assessment,
3. risk escalation floors,
4. an explicit user level.

Risk floors prevent a silent downgrade of safety-, security-, privacy-,
financial-, or data-loss-sensitive work. Every contribution is stored as a
reason code. The deterministic classifier is a fallback and floor, not an LLM
substitute.

### State machine

```text
UNCLASSIFIED -> TRIAGED -> REPO_UNDERSTOOD -> DOMAINS_MAPPED
  -> GAPS_IDENTIFIED -> RESEARCHED -> DESIGNED
  -> IMPLEMENTING -> VERIFYING -> COMPLETE
```

The required path is computed from the task profile. Level 0 skips research
artifacts. Level 1 requires focused repository understanding. Levels 2 and 3
add only the domain, gap, research, and design artifacts justified by the task.
Levels 4 and 5 add evidence, coverage, assumptions, and explicit risk analysis.

Task writes use a per-task lock, optimistic `revision`, a temporary file in the
same directory, `fsync`, and `os.replace`. This preserves the previous valid
state if a process dies during a write. Stale locks are recovered only when the
recorded owner process is no longer alive.

### Artifact validation

JSON Schema files are public interoperability contracts. The hook hot path
uses small typed validators for only the fields needed by a decision; the full
`validate` command checks every artifact and returns JSONPath-style errors.
Every schema has `schema_version: 1`. V1 recognizes future versions and fails
with a migration message; it does not contain a speculative migration engine.

### Action classifier

Tool requests are classified as:

```text
READ, RESEARCH, STATE_WRITE, SOURCE_CODE_WRITE, TEST_WRITE,
CONFIG_WRITE, COMMAND_SAFE, COMMAND_MUTATING, UNKNOWN
```

Reads, research, and task-state writes remain available in every phase. Source,
test, configuration, and mutating command actions require the implementation
gate for applicable tasks. Shell commands are tokenized and compared to a small
safe command set. Unknown actions are not mislabeled as safe.

### Gates

The implementation gate checks the required preparation path and validates the
artifacts for the current level. The completion gate separately checks user
intent, required coverage, verification results, critical gaps, assumptions,
known regressions, security, failure handling, and documentation when relevant.

Gate output includes a stable code, summary, missing items, and remediation
commands. Repeated Stop failures are fingerprinted. After the configured
continuation limit, DeepWork allows the host turn to end as `INCOMPLETE` without
marking the task `COMPLETE`; this prevents an infinite hook loop while keeping
the unresolved work explicit.

### Installer

Installers copy the portable skill and merge platform-native hook entries.
They never install or upgrade Codex, Claude Code, or Python. Each install writes
an ownership receipt containing file and handler hashes. Reinstall is
idempotent. Uninstall removes only unchanged DeepWork-owned material and warns
instead of deleting user-modified files.

## Configuration precedence

```text
defaults -> user config -> repository config -> explicit CLI overrides
```

The default state directory is `.deepwork`, ignored by Git. A user may configure
an absolute external state directory. Configuration is TOML and uses no hidden
environment-variable discovery beyond explicitly documented CLI/runtime paths.

## Why no MCP server

DeepWork v1 needs local state, deterministic validation, host lifecycle events,
and whatever research tools the host already supplies. An MCP server would add
installation, authentication, transport, and data-exposure risks without a
unique capability. The adapter boundary leaves room for an opt-in shared
evidence service later without changing the core.

## Evaluation boundary

Deterministic checks run before model judgment. Agent comparisons use identical
task fixtures and report quality dimensions and efficiency separately. The
runner supports baseline, skill-only, skill-plus-hooks, and full DeepWork
variants. External-model results are recorded as `NOT RUN` when credentials are
unavailable; local policy, contract, packaging, and integration tests still run.

