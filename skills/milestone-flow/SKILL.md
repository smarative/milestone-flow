---
name: milestone-flow
description: Use when the user requests adaptive project roles in one session, a milestone-flow handoff or resume in a fresh session, subagent or manual-relay QA, or review of a QA handoff. Also use for ongoing milestone-flow sessions. On resume start with this skill and the tracker headings plus current checkpoint, not a full long tracker.
---

# Milestone Flow

One sequential production session with adaptive roles and risk-based review. Respect higher-priority instructions and host permissions.

## Start or resume

Batch resume reads with settings and later records. Select by heading directly. For a long tracker with work ready, read references/protocol.md from the start up to (excluding) “## Capture and revision binding”, references/session-transfer.md up to “## Handoff”, and references/staffing.md for the first role. Include scoped status and revision checks in that same batch. These ranges include archive eligibility. Combine checkpoint and role card in one concise edit, then proceed directly after the role announcement. For status use only required sections below.

Probe known evidence roots for existence. Never enumerate batches during orientation. Follow specific links for gaps.

Before opening task inputs, check the full current entry and later records for any owner pause, hold, review-only or scope limit, even in undated prose. A recorded pause blocks execution until explicitly released. A generic resume does not lift it. Classify status only before any workflow action, including add-on hooks. On status still read the required baseline and compare relevant live workspace drift against the checkpoint using read-only tools. Report inaccessible checks as unknown. Never write, dispatch or retry on status. On a later instruction to continue, finish the deferred working resume first. When the checkpoint names staffing artifacts and the add-on is installed, load it and run and validate resolver resume once before the first binding, even for this session. If restoration fails, report the blocker and hold dependent execution.

Read this file fully. On activation, recovery or refresh load complete [Authority and continuity](references/protocol.md#authority-and-continuity) and [PM decision loop](references/protocol.md#pm-decision-loop), current project instructions, config and effective settings below, and the checkpoint. Locate existing decisions, specs, tracker and evidence. Record locations in the tracker when writing. Never store project state here.

A `tracker:` line in the project settings names the tracker; otherwise use an existing issue board, spreadsheet, or document. If none exists, create one minimal local tracker following project conventions — `.milestone-flow/TRACKER.md`, or under `.devin/milestone-flow/` when only that legacy directory already holds flow state (`.devin/milestone-flow/` is the state directory earlier versions of this skill used; it is kept for continuity, not because of the host it names). Ask only when the project or authoritative source cannot be determined.

Skill revision: `0.4.0`. Record it in each checkpoint and handoff you save.

## Read by action

Load the whole linked [protocol](references/protocol.md) section to the next same-level heading, not just its heading. If section boundaries are unavailable or the scope is ambiguous, broaden reading rather than silently omitting rules. Unchanged sections already loaded in this context may be reused; context loss or refresh reloads the required baseline, and newly triggered sections load before the action. This index routes required reading; it never supersedes the protocol.

| Before this action | Also read |
| --- | --- |
| Locate task sources or use an index | [Retrieve source context](references/protocol.md#retrieve-source-context) |
| Role switch or first edit/technical check | [Minimal role card](references/protocol.md#minimal-role-card); [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence); [Select review requirements before implementation](references/protocol.md#select-review-requirements-before-implementation) |
| Choose the executor, model or effort for a role or a reviewer, or apply the user's choice of them | [Staffing](references/staffing.md), which loads the optional `milestone-staffing` skill when it is installed |
| Capture, reuse, verify, export or relay durable evidence | [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence) |
| Perform tracker archive | [Tracker archive](references/protocol.md#tracker-archive) and [Archive execution](references/protocol.md#archive-execution) |
| Propose or perform evidence packing, deduplication, relocation or removal, including capacity-driven cleanup | [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence); [Evidence compaction](references/protocol.md#evidence-compaction) |
| Offer an archive or consult history | [Tracker archive](references/protocol.md#tracker-archive) |
| Freezing artifacts or judging status/acceptance | [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence) |
| Independent QA dispatch, wait, replacement, or fallback | [Select review requirements before implementation](references/protocol.md#select-review-requirements-before-implementation); [QA mode and dispatch lifecycle](references/protocol.md#qa-mode-and-dispatch-lifecycle); [QA packet and return](references/protocol.md#qa-packet-and-return) |
| QA return or rework verdict | [QA packet and return](references/protocol.md#qa-packet-and-return); [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence) |
| Refresh | [Input boundaries](references/session-transfer.md#input-boundaries) |
| Resume or status | [Input boundaries](references/session-transfer.md#input-boundaries), [Resume](references/session-transfer.md#resume-reconcile-then-continue), [Checkpoint and evidence](references/protocol.md#checkpoint-and-evidence) |
| Handoff | Input boundaries, [Handoff](references/session-transfer.md#handoff-persist-provide-opener-stop), Checkpoint and evidence, Capture and revision binding |
| Capture, reconstruct, freeze, reuse or verify payloads, or adjudicate acceptance | Also load [Capture and revision binding](references/protocol.md#capture-and-revision-binding) |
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

Follow the action table for handoff (save checkpoint, provide opener, stop) or resume (reconcile then continue authorized work). These are natural language instructions, not host commands. Allow a checkpoint reference and optional QA preference. Resolve conflicting actions or invalid modes before acting. A QA return is review input.

## QA mode

Use qa=relay for a manual brief or qa=subagent (alias milestone-flow:sub-agent) for fresh authorized review with automatic relay on launch failure. With no fallback hold the gate and ask instead. Save the preference on checkpoint writes. Precedence as above, default relay. Changing mode never cancels an outstanding reviewer or waives independence.

## Route and switch

Start as PM. Use one active production responsibility at a time. Select the smallest suitable roles and skills. Resolve instruction conflicts within authority or escalate. Before switching, checkpoint progress, revision, blockers and next action, record the complete role card including skill boundaries and review requirements, announce purpose, then execute only that mandate. Staff even local execution per the action table. A delegate uses that same card. Changing executor alone does not switch role. Return to PM for review, blockers and scope decisions. PM maintains records and decides acceptance. Recording a decided verdict needs no new role or QA.

## Track progress

Keep one authoritative entry per deliverable with ID, scope/spec, owner, dependencies, evidence/revision, next action and distinct statuses. Work is NOT STARTED / IN PROGRESS / BLOCKED / DONE. Acceptance is OPEN / ACCEPTED / CHANGES REQUIRED. PARTIAL describes coverage. Active todos reflect selected work. Keep deferred backlog separate. Apply the PM loop after each delivery, audit or review. Continue ready authorized work without asking for routine assignments. Respect explicit pauses and scope limits. Run the consistency pass before closure.

## Review and fallback

Record review requirements before implementation. Builders self-check. Never downgrade an independent gate. Independence requires fresh context, non-participation, artifact access and revision-specific evidence. Unknown provenance leaves the gate open. Save a complete frozen packet before launch or relay. Reconcile timeouts before replacement. Treat @conversation returns as input, request missing material and inspect evidence before acceptance. Hold dependent work at open gates.
