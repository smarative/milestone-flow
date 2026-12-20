# Project config example

Two optional files under the project's `.milestone-flow/` directory hold milestone-flow settings. `config.md` is shared and safe to commit; `config.local.md` holds personal or machine-specific overrides — suggest adding it to `.gitignore`:

```text
.milestone-flow/config.local.md
```

## config.md (shared)

```text
# Milestone Flow project settings
tracker: docs/TRACKER.md
evidence: .milestone-flow/evidence/
qa: subagent
constraint: allow only routes <route-a>, <route-b>
```

## config.local.md (personal override)

```text
# Local overrides; do not commit
qa: subagent, no fallback
lanes: build→<model>:<effort> | check→<model>:<effort> | scout→<model>:<effort>
quota: <route> tight
```

Every line is optional, and a local file overrides only the settings it states — here `qa:` and the `build`/`check`/`scout` lanes come from `config.local.md` while `tracker:` and `evidence:` still come from `config.md`. `lanes:` merges per lane name, `quota:` per named scope, and `staffing:` per task and role; `constraint:` lines accumulate across layers, and no local layer can loosen a hard limit a shared one set. Two carve-outs: `tracker:` resolves before the checkpoint is read, and a `no fallback` rule from any layer persists until the user removes it. The same lines also work in a `## Milestone Flow` block in the project's agent-instruction files at the project root — `AGENTS.md` is the cross-agent convention, and host-native instruction files such as `CLAUDE.md` count too. Together they form one instruction-file layer, which sits below both config files in precedence — the full order is user message, checkpoint, `config.local.md`, `config.md`, instruction-file layer, then the skill default. Within the layer `AGENTS.md` comes first when it carries the block, accumulating lines such as `constraint:` draw from every file carrying the block, and two non-`AGENTS.md` files stating the same setting differently are a conflict to report once and ask about, not to guess.

Keep config declarative. Never store credentials or secrets here, and never runtime state such as `host.json`, `state.json`, redispatch counts or reviewer handles — those belong to the evidence root and checkpoint.
