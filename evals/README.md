# Evaluation

DeepWork separates deterministic policy checks from external-model comparisons.

Run local calibration and shell-safety cases:

```bash
uv run python evals/run_policy.py
```

Capture an external agent variant with the same prompts:

```bash
uv run python evals/external_runner.py --variant baseline --command "your-agent --print" --output evals/results/baseline.json
uv run python evals/external_runner.py --variant full --command "your-agent --print" --output evals/results/full.json
```

The runner never invokes a shell and never claims captured output is graded. Convert observed harness traces to the structured fields consumed by `metrics.grade_trace`; report quality dimensions and efficiency separately. Do not compare variants with different prompts, repositories, model versions, or budgets.

Current external benchmark status: **NOT RUN — external model credentials/commands were not provided.** This is an explicit missing result, not a zero score.
