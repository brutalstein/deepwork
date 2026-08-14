# Demo: production webhook delivery

This walkthrough shows the intended shape of a demanding task. It is illustrative; it is not a benchmark result.

```console
$ deepwork init "Build a production platform for reliable webhook delivery with retries and observability"
Task: task-…
Research level: 4
Current phase: TRIAGED
```

Level 4 asks the agent to understand the repository, map delivery semantics and operational domains, resolve material gaps with current primary sources, create a claim-to-source evidence map, define coverage, record assumptions and risks, and only then enter implementation.

An early edit is denied while read and research operations continue:

```text
[DW_IMPLEMENTATION_PREREQUISITES] Implementation prerequisites are incomplete.
Missing: REPO_UNDERSTOOD; DOMAINS_MAPPED; GAPS_IDENTIFIED; RESEARCHED; DESIGNED; …
Next: deepwork status; deepwork validate
```

The agent writes the required task-scoped JSON artifacts, validates them, and advances one phase at a time. The implementation plan stays within the user's scope; for example, a management UI may be marked `recommended` rather than silently added.

Before completion, `verification.json` records required checks such as retry/idempotency behavior, signature verification, failure isolation, observability, and documented operating limits. `coverage.json` maps each required user outcome to `verified`. Open critical gaps, failed required checks, critical unverified mitigations, or known regressions keep the completion gate blocked.

```console
$ deepwork gate completion
ALLOW: [DW_COMPLETION_READY] Required scope and verification are complete.
```

The important behavior is not the number of artifacts. It is the explicit link between uncertainty, evidence, scoped design, implementation permission, and a defensible completion claim.
