# Limitations

- DeepWork enforces workflow invariants, not semantic truth. An agent can produce a plausible but weak artifact; review remains necessary.
- Shell classification is deliberately conservative and cannot model every shell, alias, wrapper, or embedded interpreter.
- Hook APIs evolve. The bundled contract fixtures target the host behavior documented in `docs/research/platform-findings.md`; `deepwork doctor` warns but cannot predict future schema changes.
- Hooks only work when enabled and trusted by the host. A user or compromised process with filesystem access can disable them or alter local state.
- External research quality depends on the host's available tools and sources. DeepWork ships no browser, credential store, or MCP server.
- The initial release supports JSON host configuration and local Python execution. Managed enterprise configuration may require administrator deployment.
- Windows, macOS, and Linux are exercised in CI, but WSL and native Windows installations are separate environments.
- No external-model benchmark is claimed for this release. The harness is included so comparable results can be recorded without fabrication.
