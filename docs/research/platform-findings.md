# Platform findings

Research date: 2026-08-14

DeepWork integrates with host extension points that are still evolving. This
note records the release behavior used by the v1 adapters; it is not a promise
that future host versions will keep the same wire format.

## Decisions

- Use one portable Agent Skill and one platform-neutral Python core.
- Keep Codex and Claude Code hook configuration and response rendering
  separate. Similar event names do not imply identical semantics.
- Use only command hooks on latency-sensitive enforcement paths. Hooks never
  perform network access or install dependencies.
- Treat `PreToolUse` as the only pre-side-effect enforcement point.
  `PostToolUse` can provide feedback but cannot undo an operation.
- Use local skills plus carefully merged hook configuration for automated
  installs. Also ship native plugin bundles for distribution and local host
  testing.
- Do not ship an MCP server in v1. Host research tools and the local CLI cover
  the required capabilities without an additional trust boundary.

## Shared Agent Skill contract

The Agent Skills specification requires a directory containing `SKILL.md`.
The frontmatter must contain a lowercase, hyphenated `name` matching the
directory and a non-empty `description`. Supporting `scripts/`, `references/`,
and `assets/` are optional. The recommended progressive-disclosure layers are
metadata at discovery time, the complete `SKILL.md` when activated, and
supporting files only when needed.

DeepWork keeps host-specific frontmatter out of its portable skill. Codex UI
metadata lives in `agents/openai.yaml`; host plugin manifests and hooks live in
their adapter bundles.

## Codex

### Skill discovery

Codex scans `.agents/skills` from the current directory to the repository root,
plus `$HOME/.agents/skills` and administrator/system locations. It initially
loads each skill's name, description, and path, then reads the full
`SKILL.md` after selection. The initial skill list has a context budget, so the
DeepWork description front-loads its most important trigger and boundary.

### Hooks

Codex discovers `hooks.json` or inline hook tables beside active config layers,
including `~/.codex` and `<repo>/.codex`. Project hooks require workspace trust;
changed command hooks are reviewed by hash before they run.

DeepWork uses the following release behavior:

| Event | Input used | DeepWork output |
| --- | --- | --- |
| `SessionStart` | `source`, `cwd`, `session_id` | concise `additionalContext` |
| `UserPromptSubmit` | `prompt`, `cwd`, `session_id` | task context or top-level `decision: block` |
| `PreToolUse` | `tool_name`, `tool_input`, `tool_use_id` | `permissionDecision: deny`, or no decision |
| `PostToolUse` | tool input/response | optional feedback only |
| `Stop` | `stop_hook_active`, last assistant message | top-level `decision: block` to continue |

`PreToolUse` supports `allow` and `deny`; current Codex release behavior does
not support Claude's `ask` or `defer` outcomes. Returning an unsupported field
can fail open, so the Codex adapter emits only the documented common subset.
Structured responses use exit code 0. Exit code 2 remains a fallback, not the
primary protocol.

Codex plugin distribution requires `.codex-plugin/plugin.json`; skills and
lifecycle hooks can be discovered from their conventional directories. The
manifest does not claim an MCP capability because none is shipped.

## Claude Code

### Skill and plugin discovery

Claude Code loads personal skills from `~/.claude/skills`, project skills from
`.claude/skills` between the working directory and repository root, and plugin
skills from `<plugin>/skills`. Plugin skills are namespaced. Skills use the
Agent Skills format, with optional Claude-only frontmatter extensions that
DeepWork deliberately avoids in its portable source.

A Claude plugin keeps `.claude-plugin/plugin.json` in the plugin root; `skills/`
and `hooks/` are siblings, not children of `.claude-plugin`. Local packages can
be tested with `claude --plugin-dir` and validated with
`claude plugin validate`.

### Hooks

Claude sends one JSON object on stdin. `PreToolUse` returns
`hookSpecificOutput.permissionDecision`; `Stop` and prompt blocking use a
top-level `decision`. Exit code 2 blocks on supported events, while exit code 1
is normally only a non-blocking hook error. DeepWork therefore uses valid JSON
plus exit code 0.

Claude additionally supports `ask` and non-interactive `defer`, but DeepWork's
portable gate does not depend on them. The adapter may expose these later as
host capabilities without changing the core decision model.

Claude's `Stop` event includes `stop_hook_active` and applies its own consecutive
continuation protection. DeepWork adds a host-independent fingerprinted loop
guard so the same incomplete result cannot create an endless continuation on
either host.

## Windows and trust boundaries

- Hook code is Python and uses no Bash, `jq`, or `chmod` dependency.
- Codex hook definitions include `commandWindows` where appropriate.
- Claude hook matching covers both `Bash` and `PowerShell`; Windows paths are
  normalized before classification.
- Native Windows, WSL, and POSIX installations are treated as distinct hosts.
- Hooks execute with user privileges. Installers preserve unrelated config,
  keep an ownership receipt, and never write directly into host plugin caches.
- Claude non-interactive sessions do not show the interactive workspace-trust
  dialog. Users must review repository hook configuration before running
  `claude -p` on untrusted repositories.

## Compatibility strategy

Adapters tolerate unknown fields but reject missing required fields with an
actionable error. Contract fixtures cover the release schemas. `deepwork doctor`
reports detected host versions and warns when they fall outside the tested
range; it does not silently rewrite unknown formats.

## Primary sources

- [OpenAI: Build skills](https://learn.chatgpt.com/docs/build-skills)
- [OpenAI: Hooks](https://learn.chatgpt.com/docs/hooks)
- [OpenAI: Plugins](https://learn.chatgpt.com/docs/plugins)
- [OpenAI: Build plugins](https://developers.openai.com/plugins/build/plugins)
- [Agent Skills specification](https://agentskills.io/specification)
- [Anthropic: Skills](https://code.claude.com/docs/en/skills)
- [Anthropic: Hooks reference](https://code.claude.com/docs/en/hooks)
- [Anthropic: Plugins](https://code.claude.com/docs/en/plugins)
- [Anthropic: Plugins reference](https://code.claude.com/docs/en/plugins-reference)
- [Anthropic: Headless mode](https://code.claude.com/docs/en/headless)

