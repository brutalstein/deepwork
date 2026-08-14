# Artifact contracts

Store task artifacts through the DeepWork CLI/state workflow. Every artifact is a JSON object containing `schema_version: 1` and the exact `task_id`.

- `repo-model.json`: `purpose`, non-empty `languages`, `build_system`, `test_system`, non-empty `affected_areas`.
- `domain-map.json`: `domains[]` with `name`, `scope`, and `rationale`. Scope is `required_now`, `required_architecture`, `recommended_later`, or `not_relevant`.
- `knowledge-gaps.json`: `gaps[]` with `id`, `question`, `critical`, and `status`. Critical gaps cannot remain `open`.
- `research-manifest.json`: `sources[]`, `stopping_condition` booleans, budget state, and unresolved gaps.
- `evidence-map.json`: important claims with `importance`, supporting `evidence[]`, and implementation `implication`.
- `plan.json`: `design_summary`, `interfaces[]`, `tests[]`, and `failure_modes[]`.
- `coverage.json`: requirements with unique `id`, explicit `scope`, and `status`. Required items cannot be excluded and must be verified at completion.
- `assumptions.json`: assumptions with impact and `status`; high-impact assumptions must be verified before completion.
- `risk-analysis.json`: risks, mitigations, severity, and verification; critical mitigations must pass.
- `verification.json`: named checks with `status`, `required`, and an empty `known_regressions` list at completion.

Run `deepwork validate` for JSONPath-style failures. Never create empty placeholder artifacts merely to advance a phase.
