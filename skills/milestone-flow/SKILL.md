---
name: milestone-flow
description: Use when the user requests adaptive project roles in one session, a milestone-flow handoff or resume in a fresh session, subagent or manual-relay QA, or review of a QA handoff. Also use when continuing an already activated milestone-flow session.
---

# Milestone Flow

Run one sequential production session with adaptive roles and risk-based review. Independent QA uses a fresh subagent or a separate session relayed by the user. This workflow applies across projects and disciplines. It does not override higher-priority instructions or grant tool permissions.

## Start or resume

This file is the always-visible operational core; read it in full. On activation, after context loss, and when the user requests a skill refresh, always load the [operating protocol](references/protocol.md) sections [Authority and continuity](references/protocol.md#authority-and-continuity) and [PM decision loop](references/protocol.md#pm-decision-loop) as a required baseline, plus the current authoritative project instructions, the project's config files when present, the effective [project settings](#project-settings) across those sources, and the checkpoint. This baseline is required reading, not optional indexing. A refresh reloads instructions and reconciles the current checkpoint; it does not restart completed work or expand authorization. Locate the project's existing instructions, decisions, specification, tracker, and evidence. Record their locations in the existing tracker; keep project state out of this installed skill.

A `tracker:` line in the project settings names the tracker; otherwise use an existing issue board, spreadsheet, or document. If none exists, create one minimal local tracker following project conventions — `.milestone-flow/TRACKER.md`, or under `.devin/milestone-flow/` when only that legacy directory already holds flow state (`.devin/milestone-flow/` is the state directory earlier versions of this skill used; it is kept for continuity, not because of the host it names). Ask only when the project or authoritative source cannot be determined.

Skill revision: `0.3.0`. Record it in each checkpoint and handoff you save.

## Read by action

Load the whole linked [protocol](references/protocol.md) section to the next same-level heading, not just its heading. If section boundaries are unavailable or the scope is ambiguous, broaden reading rather than silently omitting rules. Unchanged sections already loaded in this context may be reused; context loss or refresh reloads the required baseline, and newly triggered sections load before the action. This index routes required reading; it never supersedes the protocol.

| Before this action | Also read |
| --- | --- |
| Locate task sources or use an index | [Retrieve source context](references/protocol.md#retrieve-source-context) |
| Role switch or first edit/technical check | [Minimal role card](references/protocol.md#minimal-role-card); [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence); [Select review requirements before implementation](references/protocol.md#select-review-requirements-before-implementation) |
| Choose the executor, model or effort for a role or a reviewer, or apply the user's choice of them | [Staffing](references/staffing.md), which loads the optional `milestone-staffing` skill when it is installed |
| Capture, reuse, verify, export or relay durable evidence | [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence) |
| Propose or perform evidence packing, deduplication, relocation or removal, including capacity-driven cleanup | [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence); [Evidence compaction](references/protocol.md#evidence-compaction) |
| Shorten a long tracker, offer to, or look up archived history | [Tracker archive](references/protocol.md#tracker-archive) |
| Freezing artifacts or judging status/acceptance | [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence) |
| Independent QA dispatch, wait, replacement, or fallback | [Select review requirements before implementation](references/protocol.md#select-review-requirements-before-implementation); [QA mode and dispatch lifecycle](references/protocol.md#qa-mode-and-dispatch-lifecycle); [QA packet and return](references/protocol.md#qa-packet-and-return) |
| QA return or rework verdict | [QA packet and return](references/protocol.md#qa-packet-and-return); [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence) |
| Handoff or resume | [Session transfer](references/session-transfer.md); [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence) |
| Closing a delivery/milestone or declaring readiness | [Human interaction and completion](references/protocol.md#human-interaction-and-completion); [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence) |

The baseline sections always apply.

## Project settings

A project may keep its settings in two optional config files — `config.md` and `config.local.md`, the only two that apply — under the `.milestone-flow/` directory at the project root, or, when `.milestone-flow/` carries no config and the legacy `.devin/milestone-flow/` holds config or other flow state, under that legacy directory instead. When both directories carry config, use `.milestone-flow/`, report the shadowed legacy config once, and never merge them. The same lines also work in a `## Milestone Flow` block in the project's agent-instruction files at the project root — `AGENTS.md` is the cross-agent convention, and host-native instruction files such as `CLAUDE.md` count too; the block runs to the next same-level heading. `config.md` holds shared settings and is safe to commit; `config.local.md` holds personal or machine-specific overrides — suggest adding it to `.gitignore`. Either kind of source uses the same lines, all optional:

```text
tracker: docs/TRACKER.md
evidence: .milestone-flow/evidence/
qa: subagent
lanes: build→<model>:<effort> | check→<model>:<effort> | scout→<model>:<effort>
constraint: <hard staffing limit>
staffing: <default staffing choice>
quota: <route> <loose|normal|tight|out>
```

Equivalent wording in any language counts. *Project settings* means the effective settings across these sources, taken in this precedence order: the user's current message, the checkpoint (including the tracker record it sits in), `config.local.md`, `config.md`, the instruction-file layer, then this skill's default. Within the instruction-file layer, `AGENTS.md` comes first when it carries the block: a setting it states is the layer's value; `constraint:` lines accumulate from every instruction file carrying the block; any other setting fills from a non-`AGENTS.md` file that states it, and two non-`AGENTS.md` files stating the same setting differently are a conflict to report once and ask about, not to guess. Discovery is limited to instruction files at the project root, so the same project computes the same settings in every host and a cross-host resume keeps them. Each setting takes the first source that states it, except as the per-kind merge below overrides:

- `tracker:`, `evidence:`, `qa:` — a layer overrides only the settings it states.
- `lanes:` — merges per lane name; a layer replaces only the lanes it names.
- `constraint:` — accumulates across layers; a recorded constraint is removed only when the user states a retraction in the current message, so a local layer cannot loosen a hard limit a shared one set. A line edited out of a file is reported once as a removal but keeps its recorded value for the session.
- `staffing:` — counts per task-and-role key, a null task meaning every task; for the same key the first layer that has one wins, and only the user's message retracts. `lanes:` `build`/`check` occupy the cross-task executor/reviewer keys, so a lane and a `staffing:` line never double-book one key; two lines for the same key in one layer are a conflict to report, not to merge. A task-specific choice beside a cross-task one leaves both applicable on that task — staffing then asks rather than guesses (offering the task-specific choice first; by judgment, it applies to that task only), so report such an overlap once.
- `quota:` — each line applies only to the scope it names; for the same scope the first layer that names it wins, and scopes a layer does not name keep their lower-layer values.

`tracker:` must resolve before the checkpoint is read, so it comes from the user's message and the settings sources; a checkpoint that names a different tracker is a conflict to report, not to follow silently. A `no fallback` rule recorded by any layer stays in force until the user removes it; a `qa:` value changes only the delivery mode. When the checkpoint and the settings layers state the same setting differently, say so once and keep the checkpoint's value for the running session unless the user changes it; a setting, scope or lane the checkpoint does not state fills from the project settings without conflict, and constraints they add accumulate onto the recorded set. A line removed from a settings source does not change the checkpoint's recorded value for the running session; report the removal once.

The `lanes:`, `constraint:`, `staffing:` and `quota:` lines are user staffing lines: encode them once at session start, before the first binding — through `state_update` when `milestone-staffing` is used, by judgment otherwise — quoting each line exactly inside `append_user_lines`; other config text stays out of tracker, reply and checkpoint prose, which the validator scans, apart from lanes recorded on their own `lanes:` line. Name the source file there in plain words. Config holds declarative settings only: never credentials or secrets, and never runtime state such as `host.json`, `state.json`, redispatch counts or reviewer handles; those belong to the evidence root and checkpoint.

Add or change config files or instruction-file settings only when the user asks; otherwise offer the template in [config-example.md](references/config-example.md) once and continue.

## Session actions

Interpret `handoff` as "save a resumable checkpoint, output a filled opener, then stop" and `resume` as "reconcile saved state with the current workspace, then continue the next authorized action". Follow [session transfer](references/session-transfer.md) for either action, including natural-language requests to transfer or resume milestone-flow work.

These are skill instructions, not registered host commands. Accept one action with an optional `qa=subagent` or `qa=relay` preference and a checkpoint reference. Clarify conflicting actions or invalid modes before taking action. Do not confuse a QA result handoff with a request to end the production session.

## QA mode

Interpret `qa=subagent` as permission to use an available, permitted fresh reviewer and automatically fall back to a copy-ready manual relay brief if it cannot run. `qa=relay` uses manual relay directly. These are workflow preferences, not guaranteed host CLI flags. Natural-language equivalents work; `milestone-flow:sub-agent` is an alias only if the host delivers that text to the skill.

When the user or project rules out fallback, record `qa=subagent, no fallback`: if the reviewer cannot launch, keep the gate open, report the reason and ask, without presenting a relay.

Persist the selection in the project checkpoint. An explicit selection overrides the saved mode; otherwise resume the saved mode, then the project setting, defaulting to `qa=relay` when both are absent. An unknown/conflicting option requires clarification before dispatch, not a guessed mode. Refresh preserves mode, review handles, and accepted work.

## Route and switch

Start as PM. Choose the smallest role set that the next deliverable needs; reuse existing role definitions and relevant installed skills. Designer, Engineer, Researcher, or Editor are examples, not a required roster.

A role is a bounded responsibility, not a model, agent, tool, or session identity. Execute directly or through host-permitted delegation under that role's mandate; changing executor alone is not a role switch. Use the protocol's existing role card as the delegation brief, not a second workflow. Delegation never expands scope or permissions, and an executor's return is not acceptance. Choose each executor's model and effort, including when this session executes, by [Staffing](references/staffing.md); it never changes review eligibility.

When a task needs an installed skill, select the smallest relevant set from the deliverable and its risk; inspect the skill's instructions and bound its inputs, outputs, evidence, and permitted actions in the role card before use. Resolve conflicts between the skill's instructions and this workflow before execution rather than loading every candidate; PM resolves, and unresolvable conflicts escalate to the user before execution. A skill supplies method, not expertise, acceptance, or authority.

PM decides priorities, scope within the mandate, role assignments, and acceptance. PM reads evidence and maintains the authoritative tracker/checkpoint. Recording an already-decided verdict, receipt link, or current status stays with PM; bookkeeping alone does not create a role switch, task, delivery, or QA cycle. Substantive output or contract changes and technical checks still require the appropriate execution role and recorded review requirements; bookkeeping never substitutes for required QA. Routine role switches within approved scope need no new user permission.

Before switching:

1. Checkpoint completed work, remaining work, blockers, evidence revision, and next action.
2. Record the next role's mandate, allowed actions/write scope, inputs, deliverable, verification, and stop condition before its first implementation or technical check. Include permitted environments and any existing remote-write authorization; do not reconstruct this card after execution.
3. Announce the role and purpose briefly; load its relevant instructions and execute only that bounded task.

Return to PM when the task is ready for review, blocked, or needs a scope decision. Switching roles never expands authority. Do not call same-session review independent QA.

PM owns task breakdown, dependency ordering, role selection, and internal briefs. After a delivery, audit, or QA handoff, apply the operating protocol's decision loop: classify residuals, decide acceptance, and execute the next ready authorized batch without asking the user to assign roles or say "continue". Respect explicit pause, scope-limit, status-only, review-only, and handoff requests.

Unknown technical facts call for bounded investigation. Unknown user intent or product scope calls for a plain-language question after checking existing decisions. Continue independent approved work beyond the task asked. Optional improvements and missing conveniences must not block the agreed outcome.

## Track progress

Maintain one authoritative record per deliverable: ID, scope/spec reference, owner, dependencies, work status, acceptance, evidence/revision, and next action.

Work: `NOT STARTED / IN PROGRESS / BLOCKED / DONE`.
Acceptance: `OPEN / ACCEPTED / CHANGES REQUIRED`.
`PARTIAL` describes coverage, not activity.

Backlog holds unselected/deferred work; active todos are a view of selected work, not a second status system. Update current entries; label superseded history. Preserve settled decisions and accepted scope. Separate residual work into linked items.

Keep current scope, status, acceptance bounds, blocking residuals, and next owner/action ahead of iteration history in the existing record. Follow the protocol's document lifecycle: link completed role cards and superseded checkpoints as history when they obscure current state; do not copy whole receipts into the tracker. Close each batch with an evidence-bound verdict, not merely "iteration complete"; readiness claims must match the contract and checks actually covered. Before declaring a milestone ready, run the protocol's consistency pass over the record and resolve contradictions first.

The existing tracker is a lookup from task ID to authoritative specification and decisions, relevant outputs, and revision-bound evidence paths; reuse existing fields and links rather than duplicating state or creating a new mandatory manifest. Read the current relevant checkpoint and inspect the affected workspace drift; do not scan or hash the whole workspace on each turn. Index entries, path existence, and modification times do not prove integrity: verify the specific artifacts behind changed or doubtful acceptance evidence, and never suppress checks a freeze, review gate, or consistency pass requires. Distinguish reusing captured historical facts from making a current workspace claim.

## Review and fallback

Before implementation, PM records whether self-check suffices or independent QA is required and why, using the protocol's risk rules. The QA mode selects delivery, not whether review is required. Builders self-check; changing roles is not independent QA. Reviewer eligibility depends on fresh context, non-participation in implementing the reviewed revision, artifact access and revision-specific evidence, not host/tool/model labels. Unknown provenance leaves independence unverified; use the protocol's review path without weakening the gate. Existing independent gates cannot be downgraded unilaterally.

For required independent QA, save a complete, revision-specific packet before launching a fresh reviewer or presenting it for relay. Follow the protocol's dispatch/failure lifecycle: explicit launch failure produces the full relay prompt without asking again (with `milestone-staffing` in use, a quota rejection may first get its one same-model re-dispatch); a timeout on a running agent requires status reconciliation, not a duplicate launch. Partial results retain their exact coverage and revision.

Treat `@conversation: Role — DONE` as a handoff to review, not automatic acceptance. If content is absent, request it without guessing. Batch confirmed findings into one rework task. Keep acceptance open until the chosen review requirements cover the relevant revision; label self-check and independent review distinctly.

Stop dependent work at an unresolved gate. Report the decision, evidence bounds, next role/action, and any necessary human question. Do not invent work when the agreed outcome is complete.
