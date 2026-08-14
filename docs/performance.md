# Hook performance

DeepWork's hook path uses only the Python standard library and performs no network access. The benchmark measures a Codex `PreToolUse` read action against an initialized local task.

## Recorded local run

Run on 2026-08-14 with Python 3.14.6 on Windows 11 (`10.0.26200`):

| Mode | Iterations | Median | p95 | Maximum |
| --- | ---: | ---: | ---: | ---: |
| in-process policy + state | 500 | 0.909 ms | 0.975 ms | 18.483 ms |
| fresh Python process, full JSON stdin/stdout | 50 | 102.207 ms | 105.623 ms | 108.183 ms |

These are real measurements from one development machine, not a cross-platform performance guarantee. The fresh-process number is the user-visible architecture in the current host command hook. Filesystem, antivirus, Python distribution, host scheduling, and state location can materially change it.

Reproduce locally:

```bash
uv run python scripts/benchmark_hook.py --iterations 500 --subprocess-iterations 50
```

The benchmark uses a temporary task directory and deletes it afterward. CI verifies behavior and package installation; it does not enforce a fragile wall-clock threshold.
