# Commands and recovery

```text
deepwork init "<task>" [--level 0..5]
deepwork status
deepwork inspect
deepwork explain
deepwork validate
deepwork advance <PHASE>
deepwork gate implementation
deepwork gate completion
deepwork doctor
```

Use `deepwork --json <command>` for machine-readable results. `status` shows the required path, completed phases, required artifacts, and both gates. `explain` shows classification reasons and risk floors.

If a hook blocks an edit, run `deepwork status` and resolve the implementation gate's `missing` list. If completion is blocked, update coverage and verification evidence rather than repeating the stop attempt. DeepWork eventually lets a host turn end as `INCOMPLETE` to prevent an infinite stop loop, but does not mark the task complete.

If installation is damaged, run `deepwork doctor`, then `deepwork install <codex|claude> --repair`. Repair never overwrites a user-modified skill without an explicit move or removal. Uninstall removes only content whose ownership hash still matches its receipt.
