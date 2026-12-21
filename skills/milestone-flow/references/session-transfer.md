# Session transfer

Follow Input boundaries and the requested action only. Project rules and authorization always apply.

## Input boundaries

Read the requested procedure only. Keep project permissions and the core baseline in force.

`handoff` and `resume` are mutually exclusive actions. Unknown actions, conflicting actions, or invalid QA options require clarification before state mutations or dispatch. Natural-language equivalents are valid; slash syntax works only when the host forwards it to this skill.

Skill refresh reloads instructions and reconciles state; it does not implicitly hand off, resume stopped production, change QA preference, or retry a reviewer. A relayed `QA — DONE` is review input under the operating protocol, not a session-transfer request.

## Resume: reconcile, then continue

First classify intent. Status only overrides every write step, including add-on turn markers, tracker creation, archive, staffing restoration, fallback delivery and dispatch. Read recorded choices and available facts without claiming revalidation. After steps 1–4 report status, uncertainty and proposed corrections, then stop.

1. Start as PM. Load the skill's required baseline — protocol sections Authority and continuity and PM decision loop — plus the action-indexed protocol sections for the next step per SKILL.md's Read by action index, the checkpoint, the project settings sources (the config files and instruction files per SKILL.md's Project settings), and linked project instructions. Locate an existing checkpoint if none was supplied; ask for the project or locator when sources are missing or ambiguous. Reconstruct only verifiable facts and label gaps. Never guess which of several unrelated projects to resume. Read a short tracker whole. For a long tracker inspect structure, the current entry, standing decisions, active work and dependencies. Search across the live record for later outcomes, changed authority, pauses, unresolved operations and superseding decisions, even outside the checkpoint or without dates or IDs. Read hits in context. Widen ambiguous or incomplete reads until obligations are clear. Use equivalent records on non-file boards. Apply [archive eligibility](protocol.md#tracker-archive) at a safe boundary.
2. Batch independent reads. Check config names directly. Avoid recursive file listings, unscoped searches and bulk hashes. Inspect relevant staged, unstaged, new and ignored inputs and dependencies. Compare the actual workspace and authoritative records with the saved snapshot. Preserve user edits, accepted unchanged scope, explicit deferrals, and authority boundaries. Separate current drift from the revision actually reviewed. When a later dated record shows the saved next action is finished or superseded, trust the later record, say so, and take the next action from it. A saved skill revision that differs from the loaded one changes nothing already decided or accepted: follow the loaded skill, and record its revision at the next checkpoint write. Re-read all project settings sources — the config files and instruction files per SKILL.md's Project settings, whether or not the checkpoint recorded them. The checkpoint's recorded values govern what they state — except `tracker:`, which resolves before the checkpoint is read per SKILL.md's Project settings, and a `no fallback` rule, which stays in force until the user removes it. Settings, scopes and lanes the checkpoint does not state fill from the project settings without conflict, and constraints they add accumulate onto the recorded set. A line removed from a settings source does not change the recorded value; report the removal once. When both state a setting differently, keep the checkpoint's value for this session, say so once, and apply the change only when the user asks. If concurrent edits make the next operation unsafe, stop only that operation and ask a focused question.
3. Restore the QA preference and review requirements. An explicit valid mode overrides the saved preference but does not cancel or replace an unresolved review. Inspect stored reviewer handles through available host status tools. A handle may be session-scoped: inaccessible means unknown, not failed, completed, or transferable. Seek status/result from the originating session or user. Do not summon a duplicate; coordinate ownership before replacement. Unless a no-fallback rule is recorded, prepare the existing relay fallback when needed without claiming a review has ended.
4. Inspect relevant services/tool ownership and delegated execution through safe authorized checks. Saved endpoints, process IDs or worker handles do not establish liveness, completion or current ownership. Reconcile partial artifacts and unfinished operations; an inaccessible executor is unknown, not failed or safe to repeat. Resolve ownership/status before replacement or retry, especially for side-effecting actions. Reuse a verified appropriate live service; do not restart, terminate, release another session's slot, or claim a connection survives based on the checkpoint alone. On another host, detect its capability before any dispatch and treat saved bindings as described in [Detect host capability](staffing.md#detect-host-capability).
Orientation ends when scope, authority, relevant drift, acceptance bounds, pending operations and the next safe action or blocker are known. Follow only material gaps. Hold dependent actions if unresolved. No unrelated history review or test reruns.

5. Restore lanes and user staffing choices, and recheck each against this host before dispatch. If the checkpoint names `milestone-staffing` artifacts and that skill is installed, load it and run its `resume` operation. If it is not installed, keep those artifacts unchanged, say that pool-aware staffing is unavailable, and continue with [Staffing](staffing.md), still honoring the constraints, choices and `out` states the user stated.
6. For a status-only request, report the reconciled state and stop without writing; mention any checkpoint correction you would make. Otherwise update the current checkpoint with reconciled facts. State restored task, remaining blocker, and next action briefly. Reestablish the execution role card before production checks or edits, then continue the recorded ready work under its existing authorization. A resume request is not a new product scope or a reason to rerun completed suites wholesale.

If no authorized work is ready, report the dependency or required decision and stop there. Missing reviewer access blocks its independent gate, not unrelated approved work.

## Handoff: persist, provide opener, stop

1. Pause production at a safe boundary. Record incomplete operations and outstanding reviewers honestly; do not finish implementation merely to make the checkpoint look clean. Handoff itself does not authorize commit, push, deploy, remote writes, process termination, reviewer cancellation, or new QA launches.
2. Read the current authoritative task record and relevant workspace state. Preserve unrelated changes. Identify task artifacts by base revision plus scoped staged/unstaged changes and relevant new-file contents, or an equivalent design/document snapshot. If ownership of interleaved edits is unclear, preserve them with the uncertainty noted; do not discard or silently claim them.
3. Update the single current checkpoint in place per Checkpoint and evidence. Preserve linked history and generated staffing records. Keep it in the existing tracker/handoff location. Reference specifications, task entries and linked history instead of duplicating them; preserve the latest checkpoint and its evidence links through any authorized history reorganization. Store only the minimum additional snapshot/evidence needed to resume in the project's authorized durable evidence location. Reuse an unchanged checkpoint and artifacts on repeated handoff; refresh only changed state. Never keep project checkpoints in this global skill. If the tracker is too long to read whole, offer a [tracker archive](protocol.md#tracker-archive) with the handoff; do not hold the handoff for it.
4. Verify the persisted checkpoint can be read and its required local artifacts exist. A captured snapshot is not proof it passed QA; keep reviewed and unreviewed revisions distinct. Preserve existing acceptance bounds and report missing evidence without fabricating or reopening unrelated work.
5. Output a short, filled prompt containing the project/workspace, exact checkpoint path or accessible locator, and an instruction to resume. Report blockers briefly and stop production work. Do not open a fresh session or claim state was transferred automatically.

Persist, using links where appropriate:

```text
Project/workspace and authoritative tracker/spec/decision locations:
Skill revision loaded:
Host capability and staffing constraints (re-detect on another host):
Lanes, user staffing choices and quota limits:
Active project settings sources (config files / instruction files):
milestone-staffing artifact paths, hashes and validation, if used:
Task / active role and its bounded mandate:
Completed / remaining / work status / acceptance and its scope:
Current snapshot vs. last reviewed revision; evidence root,
evidence/revision locators and limits (index/object/remap when used):
Blockers, owners, settled decisions, deferrals, and authorization boundaries:
Next authorized action and dependency:
QA mode / review requirements / packet location / coverage:
Reviewer handle, origin session if known, last observed status and when:
Runtime/tool ownership, endpoints and last observed state if relevant:
```

Record only known facts. Use unknown for unavailable timestamps, session IDs, or ownership. Do not include credentials or personal data in an opener or checkpoint; follow project-safe storage and redaction rules for evidence.

Use a filled version of this opener in the user's language:

```text
Use milestone-flow resume for [project/workspace].
Read [exact checkpoint locator] and the records needed for the active task.
Reconcile drift and pending operations. Continue within recorded limits.
```

If persistence fails, explicitly state that no durable handoff was confirmed. Preserve existing files, provide a copy-ready checkpoint/opener in the response, mark temporary or missing evidence, and identify the write blocker. Use an already-authorized durable fallback if available; otherwise ask for a writable location, not new remote access by default. Do not claim the next session can reconstruct missing file contents from path names alone.
