# Changelog

## 0.4.0 (unreleased candidate)

- Resume checks current authority, relevant changes and outstanding operations before continuing. It follows archive links for specific gaps. Handoff and capture have separate reading paths.
- Status-only turns defer staffing restoration and turn markers. Update both skills together if you use the add-on.
- Existing checkpoints and evidence stay in place. No setup changes. The core remains Markdown only.
- Synthetic trials measured less required reading. They did not establish faster resume. See the [known limits](docs/limits.md).

## 0.3.1 (2026-12-20)

### Fixed

- `generate_summary` normalizes embedded artifact paths with `os.path.normpath`, so byte-identity depends on the file rather than the spelling. Windows agents mixing documented forward-slash commands with pathlib-built backslash paths — or any caller using dot segments or duplicate separators — no longer fail validation with spurious summary byte mismatches.

### CI

- Test matrix covers the oldest and newest supported Python (3.11, 3.14) on ubuntu-latest and windows-latest; 3.9/3.10 are end-of-life and unavailable on current runners.

## 0.3.0 (2026-12-20)

Host-agnostic revision.

- The legacy `.devin/milestone-flow/` state directory is documented as a historical path earlier versions of the skill used, kept for continuity regardless of host — no generic per-host directory search.
- Instruction-file settings are host-independent: `AGENTS.md` first among the project-root instruction files, `constraint:` lines accumulate across every file carrying the block, and a conflict between two host-native files is reported once and asked. The same project now computes the same settings in every host, so a cross-host resume keeps them.
- `milestone-staffing` manifests may carry `host_id` on the session and on model entries: the exact host spelling when it falls outside the binding-safe charset (for example `openai/gpt-4o`, `llama3:8b`). Payloads carry it, user `staffing:` lines naming it resolve to the entry, and the scanners treat it as an exact mention; bindings keep using `id`. Manifests without it hash and behave exactly as before. Adding it to a live manifest replaces the manifest, so introduce it on new manifests and new chains.
- `host.session` accepts optional `effort_ranks`, so the requested-vs-session effort comparison works for session vocabularies the compatibility defaults do not list.
- The fallback effort-rank table is frozen and documented as compatibility defaults, not a union of host vocabularies; declare `effort_ranks` for host values it does not list.
- `validate` keeps existing tracker bytes exactly, including CRLF line endings, appending structural lines in the file's own ending, and no longer crashes on limited-encoding (for example cp1252) consoles.
- `milestone-staffing` now carries a `Skill revision` line; both skills record `0.3.0`.
- Internal development references removed from the resolver, the schema and the test suite.

## 0.2.0

- New optional project config files: `.milestone-flow/config.md` for shared, committed settings and `.milestone-flow/config.local.md` for personal or machine-specific overrides, with the documented precedence order (user message, checkpoint, `config.local.md`, `config.md`, instruction-file layer, skill default) and per-kind merge rules. When the legacy state directory holds config or other flow state and `.milestone-flow/` carries no config, the config files live there instead.

## 0.1.0 (unreleased)

First public version, split from a private single-skill version.

- `milestone-flow`: roles, checkpoints, handoff and resume, independent QA, evidence rules. Works on its own.
- `milestone-staffing` (beta): the quota-aware resolver, now an optional add-on.
- New `lanes:` line for fixed model choices without the add-on.
- New optional project settings block in `AGENTS.md` or `CLAUDE.md`.
- New projects store evidence in `.milestone-flow/evidence/`. A recorded location or an existing `.devin/milestone-flow/evidence/` folder stays in use, and nothing is moved.
- The add-on's documented commands now quote paths, so project folders with spaces work.
- The add-on accepts a `lanes:` line in the tracker and the reply.
- New `qa=subagent, no fallback` setting for projects that do not want a manual relay.
- New tracker archive: when the tracker gets too long, the agent offers to copy it in full and shorten the original to current work.
- Resume now covers status-only requests, an outdated saved next action, and a different saved skill revision.

### Coming from the private version

- Checkpoints, trackers and staffing files keep their format. Resume as usual.
- To keep quota-aware staffing, install `milestone-staffing` as well.
