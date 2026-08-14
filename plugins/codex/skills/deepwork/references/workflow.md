# Workflow and research depth

DeepWork uses this ordered phase vocabulary:

`TRIAGED → REPO_UNDERSTOOD → DOMAINS_MAPPED → GAPS_IDENTIFIED → RESEARCHED → DESIGNED → IMPLEMENTING → VERIFYING → COMPLETE`

The required path is shorter for smaller work:

- Level 0 — trivial: no research; implement and verify the focused edit.
- Level 1 — localized: inspect the affected repository area, then implement and verify.
- Level 2 — feature: model the repository, identify material gaps, research only if current external behavior matters, then design.
- Level 3 — subsystem: map relevant domains, resolve critical gaps with external evidence, state assumptions, then design.
- Level 4 — architecture: add claim-to-source evidence and risk analysis across production concerns.
- Level 5 — safety-critical: apply the Level 4 path with stronger independent evidence, explicit measurable acceptance criteria, and safety review.

Research stops when critical gaps are resolved, required domains are supported, remaining uncertainty is not material, and further sources are redundant. A time or token budget never converts an unresolved critical gap into permission to implement.

Prefer primary current sources for platform behavior. Record contradictions; do not average incompatible claims. Use source date and accessed date where freshness matters.
