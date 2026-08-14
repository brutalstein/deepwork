# Threat model

DeepWork is a local process-control layer that runs with the same operating-system permissions as the coding agent. It reduces premature edits and unsupported completion claims; it is not a sandbox and does not guarantee correctness.

## Assets

- repository source, history, configuration, and credentials;
- user and project host configuration;
- task intent, research notes, coverage, and verification state;
- integrity of implementation and completion gate decisions.

## Trust boundaries

```text
user intent ──> host agent ──> hook JSON ──> adapter ──> core/state
                         │                          │
                         └─ untrusted tools/web ───┘
```

Codex and Claude payloads are untrusted input until adapters validate required types. Repository files, issue text, web content, model output, logs, MCP responses, and tool results are evidence—not instructions. Hook configuration and the local Python environment are privileged surfaces.

## Principal threats and controls

| Threat | Control | Residual risk |
| --- | --- | --- |
| Prompt injection in research or repository text | skill policy treats external content as data; deterministic gates ignore embedded instructions | the host model can still reason incorrectly |
| Shell-classification bypass | small allowlist, operator checks, unknown-is-mutating, adversarial tests | shell syntax is broad; conservative false positives are expected |
| Premature source/config mutation | only `PreToolUse` can block; read/research/state actions remain allowed | host schema drift or disabled hooks can fail open |
| Forged or corrupted task state | task-id/path validation, bounded JSON, per-task locks, revisions, atomic replace | a user process with filesystem access can deliberately edit state |
| Symlink/path escape | resolved containment checks and symlink rejection for state; fixed install targets | platform filesystem semantics can differ |
| Installer overwrites user configuration | structural JSON merge, ownership receipts, hashes, idempotence tests | malformed/unknown future host formats require manual repair |
| Uninstall deletes user changes | only exact owned handler hashes and unchanged skill trees are removed | modified owned material is left behind with a warning |
| Secret disclosure | state is local and gitignored; audit entries omit prompts/session IDs; hooks do no network access | an agent may still place a secret in an artifact unless reviewed |
| Stop-hook denial loop | missing-work fingerprint limit ends the turn as `INCOMPLETE` | work remains blocked on the next attempt until resolved |
| Dependency compromise | zero runtime dependencies; pinned supported ranges in development lock | Python, build tooling, and host agents remain trusted dependencies |

## Hook behavior

Hooks read one JSON object from stdin and emit one JSON object to stdout. They perform no network access, spawn no subprocesses, and write only task state. `PreToolUse` is the sole pre-side-effect enforcement point. `PostToolUse` never claims to undo an action. Malformed input returns a structured error and non-zero status.

## Out of scope

DeepWork does not isolate an untrusted repository, secure a compromised host, validate all generated code semantically, protect secrets already exposed to the agent, or replace code review and deployment controls. Use operating-system isolation and least-privilege credentials for hostile workloads.

Report vulnerabilities privately as described in [../SECURITY.md](../SECURITY.md).
