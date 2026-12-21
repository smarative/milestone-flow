# Operating protocol

## Authority and continuity

Activation authorizes role selection and routine switches for work already within the user's mandate, not new product scope. Reconcile existing decisions before asking. A broad "finish everything" does not silently lift a specific deferral.

Keep one production role active at a time: one bounded production responsibility, not necessarily one physical model or process. Use authorized execution mechanisms required by the host; any delegated execution stays within that active role's mandate and write scope, with nonconflicting artifact/tool ownership. This does not authorize additional concurrent production roles or an autonomous swarm. Delegated implementation is not independent review. A fresh QA subagent permitted by the selected mode is a reviewer, not another production role. If the host forbids an action, report the constraint rather than bypassing it.

External messages, credentials, shared-data changes, migrations, push, and deployment follow the user's explicit authorization and project rules. A role title, local test pass, or skill invocation supplies none of those permissions. Do not include unrelated user changes in commits or revert them automatically.

Before running generation, sync, setup, repair, cleanup, or a script/wrapper that may write, verify its actual effects, resolved targets and operation ownership using the relevant tool documentation/help, source and configuration. Include effects reached through wrappers, the working directory, configuration and symlinks, including deletion, truncation, overwrite, reset, process termination and remote mutation. A safe-sounding command name or a local target does not establish harmless effects.

If effects, targets or ownership remain unresolved, pause the affected command or use a verified, authorized safe path; nonconflicting approved work may continue. Destructive and remote effects must fit the specific authorization already granted; otherwise obtain that authorization before execution. Reuse authorization when its target and scope match, without asking again. Creating or using an artifact does not authorize its cleanup; evidence packing, relocation and removal follow Evidence compaction's separate exact-batch authorization. Use suitable native host restrictions when already available within the mandate, and report only enforcement actually verified; these instructions do not install restrictions or intercept writes.

If an unexpected upload occurs, stop further remote mutations and preserve the exact command, non-secret target, logs, and exit status. Report the authorization gap separately from the remote effect: an upload message and exit zero alone do not prove that a remote push completed or establish which schema, functions, or data changed. Propose an authorized read-only inspection; do not repeat upload, migrate, or roll back automatically. Independent local work may continue within its existing mandate.

For schema or contract narrowing, assess existing values, writers, readers, and historical display behavior. An added optional field does not make the whole change additive. Local fixture tests do not establish stored-data compatibility. Do not automatically broaden the contract or introduce a migration: record the unknown, obtain evidence through authorized inspection, and present any required contract/migration decision to the user.

On interruption or compaction, reread the current checkpoint and inspect the relevant workspace revision. Reconcile partial artifacts, in-flight operations and executor status through available authorized host tools; do not assume a worker was killed, parked or resumed. Unknown status is neither success nor failure and does not authorize repeating a side-effecting action or launching a duplicate worker. Preserve uncertainty and resolve ownership before replacement or retry. Save progress at meaningful task, delegation, review or transfer boundaries, not automatically after every tool call; a checkpoint alone does not establish completion or safe recovery. Do not trust remembered status over current evidence. If sources conflict, identify the disagreement and resolve it from authoritative decisions; ask only where intent remains unknown.

On activation, context recovery or refresh, reconcile the evidence root and revision locators recorded in the project tracker; preserve valid legacy evidence. Before capturing, reusing, verifying or packaging durable evidence, load Checkpoint and evidence plus Capture and revision binding and bind its project-local storage convention before writing. Before proposing or performing storage compaction, also load Evidence compaction. These actions grant no migration or cleanup authority.

## PM decision loop

At every delivery, audit result, or review return, PM performs the breakdown; the user supplies outcomes and product/authority decisions, not role-by-role tasks.

1. Compare the reported result with the current agreed scope and evidence revision. Distinguish confirmed defects from hypotheses, unverified facts, and optional preferences. A missing capability is not automatically a defect or a mandatory requirement.
2. Classify every residual, linking its existing item where possible: **acceptance blocker** (cite the affected criterion), **authorized follow-up**, **user decision required**, or **advisory/deferred**. Record an owner and next action, or an explicit no-action/defer disposition. An authorized follow-up may also be the action that resolves a blocker. Do not turn these classifications into new work statuses.
3. Record the verdict: scope completed, work status, self-check or independent review and evidence, acceptance with bounds, and unresolved dependencies. Confirmed unmet criteria require CHANGES REQUIRED on the affected delivery's authoritative record; a linked rework item must not leave that delivery misleadingly OPEN or ACCEPTED. Missing required verification without a confirmed unmet criterion keeps acceptance OPEN. Preserve DONE for a completed initial delivery when a linked rework item describes remaining work; do not pretend the rework is done. After a verified fix, mark the affected delivery OPEN pending its required re-review, then decide acceptance from the returned evidence. "Implementation-ready" requires evidence for the agreed implementation contract, including relevant mappings and interaction targets, not screenshots alone. A visual-only acceptance does not imply runtime readiness.
4. Batch ready authorized corrections or investigations, choose the smallest suitable role, checkpoint its mandate, and switch to execution. Do not end with only a gap list, "tell me which role", or "shall I continue?" when the next action is already authorized and ready. Investigate technical unknowns using authorized inspection; ask plain-language questions only for unresolved intent, scope, or authority. Continue nonconflicting ready work while decisions are pending.
5. After execution, route the changed revision through its recorded review requirements and repeat this loop. If no work is ready, state the concrete dependency or decision. If the agreed outcome is met, accept its supported scope and stop; do not promote advisory/deferred items into automatic work.

Before following up, honor explicit pause, handoff, status-only, and review-only requests. Autonomous continuation never overrides those requests, permissions, tool ownership, or independent review gates.

Keep one plainly labeled current entry per deliverable not yet accepted in the existing record: scope/revision, work status, acceptance bounds, actual blocker, owner/next action and evidence pointers. Update it in place instead of appending another CURRENT or next-action entry. When PM records ACCEPTED, that entry stops being current: lead it with one closed-ledger line (ID, accepted scope/revision, acceptance bounds, return/evidence links) and label its remaining detail as history; residuals keep their own linked items. When you next update the record, relabel legacy current entries of accepted deliverables as closed, in place. Mark previous statuses as history, not current instructions; keep settled decisions and accepted scope accessible. When history makes the tracker too long to read whole, use [Tracker archive](#tracker-archive). Within authorized documentation maintenance, link superseded working history when it obscures current state, preserving task IDs, provenance, acceptance bounds and evidence links. Check affected content and links before relocation; otherwise leave it in place and record the constraint. Never rewrite frozen evidence or infer cleanup authority. Human updates lead with decision, consequence and next action, not copied specifications or receipts.

For confirmed defects, especially recurring ones, inspect existing checks before proposing prevention. If the failure is mechanically detectable, prefer a focused regression test or an existing lint/consistency check over another prose rule. Do not add a duplicate check, new tooling, or an unrelated cleanup by default. A check proves only what it actually observes: an evidence file's existence does not prove its contents or acceptance. If prevention exceeds the current mandate, link an advisory/follow-up with owner and next action; do not block an otherwise valid delivery on an optional improvement. For judgment-dependent failures, clarify the relevant contract or review criterion rather than pretending a mechanical check can decide it. Record the selected prevention and its verification limits in the existing defect/rework record.

## Checkpoint and evidence

During orientation cite historical facts by revision, locator and limits. Verify changed or doubtful claims against the affected sources. Open archived history for a specific gap, conflict or dependency only. Search applicable archives before claiming absence. A path, timestamp or matching hash alone cannot establish coverage. For payload reuse, freeze, reconstruction or acceptance read Capture and revision binding in full. For QA returns inspect all required verdicts and substantiating evidence. Closure still needs the consistency pass.

Maintain one current checkpoint in place. Replace stale reviewer state, next action and blocker, linking prior history instead of appending a timeline or duplicating receipts. Preserve outstanding handles, limits, decision links, staffing blocks, report lines, markers and lineage exactly. Never trim frozen records to fit. Recheck for concurrent edits before writing.

Use a compact checkpoint:

```text
Task / active role / work revision:
Skill revision loaded:
Host capability and staffing constraints:
Lanes, user staffing choices and quota limits:
Active project settings sources (config files / instruction files):
milestone-staffing artifact paths, hashes and validation, if used:
Completed:
Remaining / blocker and owner:
Evidence paths and verification limits:
Next action / dependency:
Runtime or shared tool ownership, if relevant:
```

A revision can be a commit, a captured dirty diff plus new-file snapshot, a design snapshot, or a document version. Record what was actually reviewed. Changed outputs invalidate only affected acceptance claims; preserve acceptance of unchanged scope.

### Evidence contract and logical chunks

Use the project's documented evidence store and existing tracker fields; record the root as E there. If neither the tracker, the [project settings](../SKILL.md#project-settings) nor project documentation names one, look for both `<project>/.milestone-flow/evidence/` and the legacy `<project>/.devin/milestone-flow/evidence/` (the evidence location earlier versions of this skill used — legacy by history, not by host). If exactly one exists, use it, legacy or not. If both exist, keep both as valid locators, use the one the latest checkpoint's evidence is in for new captures — `.milestone-flow/` when no checkpoint evidence exists yet — and report the split. If neither exists, use `<project>/.milestone-flow/evidence/` within the authorized workspace, creating storage only when needed. Record the chosen root in the tracker. Never move existing evidence to adopt a new default. Ask if no writable location is permitted. Keep consumer state out of this installed skill. An existing adequate mapping does not need another manifest or JSON schema.

Organize evidence by criterion or unit of judgment: claim, reviewed revision, check performed and observed result, canonical source locator/revision, and limits. Share run metadata rather than repeating it. Chunks may be headings, table rows, anchors or ranges in existing artifacts, not a new file per claim. Keep related scenario/transaction context and contrary results together; reviewers must retain access to all required source, dependency and raw-result material. A builder summary or selected excerpt cannot be the sole proof where source inspection is required.

PM records an already-decided verdict and evidence link in the current entry. This alone creates no new task, role, QA cycle, index or frozen evidence batch. Do not create a recursive chain of receipts for recording receipts; retain administrative/process history when a criterion, incident or project rule needs it. Preserve exact commands, outcomes and coverage for distinct executions even when output bytes match.

## Retrieve source context

Read known relevant source locations directly; otherwise start with focused text or symbol lookup appropriate to the material. Scope discovery to task-relevant inputs rather than the whole workspace by default, including dependencies, tests, policies or contrary evidence when needed. Use graph or semantic indexes selectively for relationship questions or recurring retrieval when their coverage and setup/update cost justify them, not as mandatory prerequisites or a new source of authority.

Reuse suitably scoped indexes/caches instead of automatically rebuilding per prompt or session. When refresh is needed, use authorized, supported incremental mechanisms where appropriate; if the index is unavailable, stale or insufficient, fall back to source lookup. An empty or partial result does not prove absence. A cache hit, path, size or mtime does not prove source integrity or eliminate processing: verify relevant actual source and revision for changed or doubtful claims and whenever an existing freeze/review gate requires it, not by ritual hashing of the whole workspace.

Return relevant locators/excerpts, not the entire index or report. This discovery budget never limits required baseline/action reading, complete review evidence or reviewer access. Indexing, refresh, installations, watchers, hooks and remote processing remain subject to existing scope and permissions; retrieval grants none. Do not claim performance or token savings from using an index alone.

## Tracker archive

The tracker should be short enough to read whole on resume. When a file-based tracker passes about 500 lines or 60 KB, offer to archive it at the next safe boundary: a handoff, a closed milestone, or a resume before work restarts. Continue authorized work meanwhile. The first archive in a project needs the user's approval; record it in the tracker, and it covers later archives of the same file. A request for status only, or a tracker someone else is editing, defers it.

Read Archive execution before carrying out an archive. The archive is a complete copy, and the tracker stays the only authority. Archiving changes where history lives. It never changes a status, acceptance, decision or authorization.

## Minimal role card

Before using a selected skill, inspect its instructions and record its inputs, outputs, evidence and permitted actions in this card. Resolve conflicts before execution. A skill supplies method only, never authority or acceptance.

Reuse or record this in the existing task record, not a new document per switch:

```text
Active role / task ID:
Staffing: executor, model, effort and reason
(plus decision path/hash when milestone-staffing is used):
Mandate and expected deliverable:
Inputs and settled decisions:
Allowed actions and write scope:
Permitted environments and applicable remote-write authorization:
Verification and stop condition:
```

PM may inspect source/evidence to judge scope and findings and maintain the authoritative tracker/checkpoint. Recording an already-decided verdict, receipt link, or current status is PM bookkeeping, not a separate execution task, delivery, or QA cycle. Substantive code, design, analysis, or contract changes and execution of technical checks require the appropriate execution role and recorded review requirements. This distinction never replaces required independent QA or overrides host permissions. Diagnosis may be an Engineer task rather than a new role. Do not impose software roles on research, design, editorial, or other projects.

Define the task before switching; do not use a role switch to justify unplanned work. Switch back when the task stops. If an optional interview would help but existing approved material suffices, continue the synthesis and ask about the interview separately.

For delegated execution, reuse the current role card as the brief's source of truth and add only task-specific inputs, artifact/revision locators and return requirements. Supply applicable instructions, settled decisions, permissions, verification and stop conditions before execution; do not assume a separate context inherited them. Use exact references when the executor can access them; otherwise provide the necessary material or establish authorized access before dependent work. A summary cannot replace source material needed to judge the task. Do not copy the full production history or create a second role, tracker or orchestration layer merely for delegation. Return changed artifacts/revision, checks actually performed, evidence limits, blockers and unfinished operations; PM retains scope and acceptance decisions.

## Select review requirements before implementation

Builders perform focused self-checks in every mode. PM records the review path, rationale, required checks, and revision scope before work starts:

- Self-check can suffice for small, local, reversible changes with objective acceptance and no material behavior, security, data, or cross-flow impact, provided no existing gate requires independence. PM may accept that bounded scope with evidence, explicitly labeled self-check.
- Require independent QA for authentication, authorization, payments, sensitive data, migrations, cross-flow behavior, ambiguous acceptance, conflicting evidence, or repeated rework. Milestone closure, UAT-readiness gates, and any previously agreed independent gate also require it.
- If risk is unknown, investigate within a bounded task first. Do not classify unknown risk as low.

Escalate review when new risk appears. Do not downgrade an agreed independent gate after seeing results, because a reviewer is unavailable, or to meet a deadline. Preserve settled acceptance criteria.

## Capture and revision binding

Before another durable capture, consult the existing claim/revision locator and relevant canonical candidates. Verify actual content identity, revision coverage, completeness, stability and the access needed for the claim; a path, size or mtime is insufficient. Reuse a matching accessible immutable payload by reference before writing another copy. Sharing payload bytes never merges distinct executions or their required provenance.

If no candidate meets the contract, retain the minimum complete native capture needed in the existing authorized store. Resolve any conflicting or unknown writer ownership before capture or replacement; do not overwrite another operation's output. Missing reuse tooling does not require an installation or waive freeze, integrity or reviewer-access checks. If those checks cannot be satisfied, preserve the available evidence and keep the affected gate OPEN.

Retain each required payload once in its native format. Distinguish the canonical durable representation from its original working location; a working copy is not automatically a second permanent record. Do not retroactively relabel or remove protected legacy locators. Content-addressed storage, hash-named paths, delta encoding and packing remain optional. Reuse an existing supported mechanism when useful; do not build/install storage tooling, migrate evidence or scan/hash the whole workspace merely to use this skill. JSON can hold metadata; do not wrap other native evidence in escaped or base64 bodies merely to standardize format. These instructions do not guarantee exactly-once capture across independent sessions or writes outside the workflow.

Before independent QA dispatch or relay, identify the exact scoped revision durably. Reuse an accessible immutable copy instead of recapturing it. For dirty Git revisions retain the base commit, scoped staged and unstaged layers and relevant new-file bytes, preserving the two layer boundaries. Include relevant ignored inputs, file types/modes, renames/deletions and nested-repository revisions when needed for the claim; do not infer completeness from the default untracked listing. Keep required scoped base bytes unless an agreed durable source supplies them. A mutable working path, hash without recoverable content, or pass count alone is insufficient.

Choose the simplest complete representation per artifact. Scoped full native files are valid; deltas are not mandatory. If using deltas, retain their full hash-bound bases and patches, reconstruct and verify resulting bytes and required metadata before freezing, and avoid chains across historical revisions. Preserve required design file/page/node identities and before/after visuals; text deltas do not replace screenshots or native design evidence. Keep reconstructed working copies outside permanent evidence unless retention is required.

For checks supporting acceptance, preserve actual invocation, cwd, exit and required native results. Where reproduction is required, bind relevant tool/runtime versions, configuration, lockfile contents and external inputs/access limits to the reviewed revision. Exclude secrets from ordinary evidence; use authorized protected references or safe fixtures, label redactions and resulting limits. Keep execution sandboxes, dependencies, caches and regenerable builds outside durable evidence unless an agreed review/reproduction requirement needs them; record the exception and revision. Their classification grants no cleanup authority; respect explicit authorization and active runtime/tool ownership.

Reuse unchanged historical evidence by exact revision/locator and state why coverage remains applicable; reuse is not a new execution or proof of the current workspace. Verify the artifacts and access needed for a freeze, changed/doubtful claim or review gate, not by ritual whole-store checks. Record unavailable capabilities and affected coverage honestly; do not invent hashes, reproduction or independence.

Frozen evidence and review packets are not overwritten, moved or deleted by tracker housekeeping. Only an explicitly authorized Evidence compaction batch may change its named storage representations within that section's limits, preserving frozen contents and protected dependencies. Never fabricate logs, hashes, exit statuses, screenshots or verification. Storage limits never waive required evidence or reviewer access; report a capacity blocker rather than silently reducing coverage.

Report separately:

- What another role reported.
- What artifacts you inspected.
- What you executed or observed directly.
- What remains unverified.

Mocked behavior is not real integration proof; static wiring is not runtime proof. Task DONE means its agreed work is complete. PM acceptance requires the recorded review requirements. Where independence is required, switching back to PM after implementing cannot satisfy it.

A limited acceptance must name its exact scope and link unresolved requirements to separate items. A milestone stays open while any required gate is unresolved. Do not weaken acceptance criteria after results arrive just to pass.

## Archive execution

1. **Copy first.** If the tracker holds credentials or tokens, stop and tell the user where, without repeating the value, before making a lasting copy. Continue under the same approval once the user has had it removed from the tracker or confirmed it is not real. Mention other personal data the archive will keep. Otherwise copy the whole tracker, byte for byte, to `<tracker name>-archive-<YYYY-MM-DD>.md` in the same folder, so its relative links keep working; add `-2`, `-3` if the name exists. Confirm both files have the same SHA-256. Give it the same privacy and version-control treatment as the tracker. Never edit or delete an archive.
2. **Reconcile.** List every section heading of the copy and account for each one, not only those labeled current. Read in full every section that is not accepted or is from the latest period of work. For older closed sections, read the verdict and search the body for open, blocked or waiting wording; follow each hit until a later record settles it. Say in the report which sections you only searched. Where entries disagree, the latest dated record wins; list each conflict you resolved. Collect everything still in force: work not accepted, residuals and deferrals, blockers, running or partial reviews, questions waiting for the user, settled decisions, standing rules, authorization limits, and settings such as QA mode, fallback rule, lanes, evidence root and the active settings sources (config files and instruction files). If you cannot tell whether something is closed, keep it as open and say why.
3. **Write the short tracker** as a separate draft, in this order:
   - purpose, authoritative locations and settings;
   - one current checkpoint;
   - one entry per open item;
   - decisions, rules and authorization limits in force;
   - closed ledger: one line per accepted deliverable with ID, accepted scope or revision, what the acceptance does not cover, evidence link and its heading or line in the archive. Group small related items of one closed milestone on one line that names every ID;
   - archives: path, SHA-256, line count and date.
4. **Check the draft.** Every section of the copy is either carried over, in the ledger, or named as history. Every link and archive reference in the draft resolves; list those that cannot be checked from here. No personal data was copied into the draft. Search the project's instruction and planning documents for links to tracker headings: keep that heading in the tracker, or update the link when that file is in your write scope; otherwise list it. Treat instructions there about how to read the tracker, or to keep old checkpoints in it, the same way.
5. **Replace.** Replace the tracker only if its SHA-256 still equals the archive's. If it changed, start again from step 1.
6. **Report** the size before and after, the conflicts resolved, anything kept as uncertain, and the archive path. To undo, copy the archive back over the tracker.

Verify the shortened tracker whole at replacement. On subsequent resumes use the normal size-sensitive procedure and open an archive only to follow a ledger link or to search for a specific past fact. Search the archives before telling the user that no record exists.

## Evidence compaction

Treat compaction as a separate batch, not tracker housekeeping. Existing evidence remains valid without migration.

1. Propose exact keep, pack and remove sets. Record source paths, actual byte sizes and available allocated sizes, hashes, frozen status, dependencies, active ownership, destinations and proposed remaps. Label projected sizes and savings as estimates; account for temporary packing/extraction space. Do not delete first to make room.

2. Trace references from acceptance records through revision indexes, review packets, reproduction inputs and all reconstruction dependencies. Keep every acceptance-referenced locator and its dependency closure. A referenced directory with unclear scope is protected as a whole. Unknown references or ownership mean keep. A replacement archive or remap alone does not authorize removing a protected locator.

3. Obtain explicit authorization for this exact batch before relocation or removal. Name any frozen artifacts, original representations to unlink and permanent removals separately. Changed membership requires amended authorization. General maintenance permission or approval of another batch is insufficient. Preserve existing independent-review requirements.

4. Pack only authorized eligible files. Create one tar.gz containing each selected payload once as a regular relative member named objects/sha256/<digest>, plus a metadata-only inventory of original locators, member names, hashes and sizes. Do not follow links, include absolute/traversal paths, nest archives, or repack existing packs. Record the archive's SHA-256 and actual byte size.

5. Extract to scratch space. Verify the complete member inventory and every extracted payload against its pre-pack hash and size; reject missing, extra, duplicate or unsafe members. Verify that the intended reviewer can inspect or extract the required material using available tools. An archive path or successful listing alone is not artifact access.

6. Before unlinking any authorized source representation, persist E/remaps/<compaction-ID>.json and its hash-bound locator in the tracker. Map each old locator and content hash to the immutable archive locator/hash and member/hash. Keep remaps loose and permanently retained; do not rewrite frozen packets. Resolve evidence by its original locator when present, otherwise by this recorded remap. Verify each affected locator resolves to the original bytes. Keep packs immutable and remaps one-hop; do not create relocation chains.

7. After verification, unlink only the explicitly authorized, non-protected source representations. Packing preserves their logical content in the verified archive. Permanently remove content only when its lack of references and required dependencies is established and the exact removal is authorized. Never remove acceptance-referenced evidence or its reconstruction/reproduction dependencies.

8. Record actual before/after sizes, archive and payload verification, remap location, actions taken and remaining limits. Verify retained destinations again after unlinking. On a verification failure before unlinking, retain originals and report the failure. If a post-unlink check fails, stop further changes, preserve remaining copies and report the affected locators immediately.

Without SHA-256, archive/extraction support, sufficient scratch space, complete reference knowledge or reviewer archive access, keep originals and defer the unsupported compaction action. Continue unrelated authorized work. No capacity pressure authorizes destructive fallback.

## QA mode and dispatch lifecycle

Use the selected `qa=subagent` or `qa=relay` mode only when independent QA is required. Default to relay if the user, the checkpoint and the project settings supply no mode. Changing mode changes delivery only; it never weakens a gate. No new permission is needed to present a fallback brief.

Under a recorded no-fallback rule, every step below that would present a relay or fallback brief instead saves the packet, holds the gate with the review NOT STARTED or at its last known state, reports the reason and asks the user how to proceed.

Record in the existing task/checkpoint:

```text
Review requirement and reason: self-check / independent
QA mode: subagent / relay
Reviewed revision and durable packet path:
Reviewer model, effort and independence basis
(plus decision path/hash when milestone-staffing is used):
Review state: NOT STARTED / RUNNING / AWAITING RELAY / PARTIAL / COMPLETE
Agent handle, if actually returned:
Verified coverage / remaining coverage / tooling blocker:
```

Save the packet and checkpoint before launch so a later token-limit interruption leaves a resumable handoff. Do not claim a remaining-token estimate the host does not expose.

For subagent mode, use an available compatible reviewer with fresh context who did not implement the reviewed revision. Eligibility depends on those conditions, artifact access and revision-specific evidence, not the host's worker label, a tool name or using a different model. Routine production-loop review is not automatically independent; a host-native reviewer qualifies only when the same conditions and selected QA mode are verified. If provenance is unavailable, record independence as unverified, not proven or disproven; keep the independent gate OPEN and use a verifiable reviewer through the selected delivery/fallback path. Supply specification, acceptance, frozen artifacts, permissions, and evidence limits; avoid the full builder conversation or a requested verdict. Verify capability before dispatch; a specialist profile requiring an unrelated protocol is not compatible. This mode authorizes the reviewer launch within host permissions, not tool-limit bypasses or new external access.

For a quota rejection, follow [Quota rejection](staffing.md#quota-rejection). Only `milestone-staffing` can produce a reroute, which counts as a new launch; item 2 applies when there is no reroute or it is rejected too.

Handle actual outcomes:

1. **Successful launch:** store the returned handle and wait for the reviewer using supported host tools. Acceptance stays OPEN.
2. **Explicit launch rejection or unavailable capability:** quota/token limits, denied access, missing tool, or incompatible profile trigger immediate manual relay. Record the reported reason and output the complete packet in a copy-ready code block with destination "separate QA session". Set AWAITING RELAY and acceptance OPEN. Do not ask permission for fallback, retry repeatedly, or silently use self-review.
3. **Wait timeout with a handle:** check that agent's status. If running, retain RUNNING and wait or continue nonconflicting approved work. Do not create a second reviewer. If terminally failed, use fallback.
4. **Ambiguous submission/unknown status:** reconcile the existing handle or host job records before any new launch. If status cannot be obtained, record uncertainty, prepare the relay packet, and tell the user the original review may still exist. Coordinate review ownership before starting the replacement; do not claim the original failed or spawn duplicates.
5. **Terminal partial output:** preserve findings with their criterion and revision. Record PARTIAL coverage and output a supplemental relay packet for unfinished criteria plus any affected delta. If the original reviewer is still running, partial output alone does not trigger a replacement.
6. **Completed review:** inspect scope, evidence, and revision before deciding acceptance. Tool completion or a PASS word alone is insufficient.

A fallback brief includes the original task, exact revision, criteria, evidence paths, observed failure, existing handle/status, completed versus missing coverage, and reviewer instructions. Never output only "quota reached, try later".

Mode persists after fallback: `qa=subagent` remains the preference for later batches, while this batch stays AWAITING RELAY. Refreshing or resuming does not retry it automatically. An explicit user request can resume subagent delivery after reconciling the previous reviewer/relay.

If the parent session itself runs out of context or cannot respond, automatic fallback output cannot be guaranteed; recover from the saved packet and checkpoint.

## QA packet and return

For each required independent review, prepare this as one filled, copy-ready prompt. Dispatch its contents in subagent mode; present it to the user in relay mode or on fallback:

```text
Role: Independent QA/reviewer, fresh subagent or separate session.
Task and objective:
Project/workspace and exact revision or snapshot:
Specification, settled decisions, and acceptance criteria:
In scope / out of scope:
Changed artifacts and durable evidence:
Reviewer model, effort and independence basis:
Checks to perform, permitted environment, and reviewer artifact access:
Contract coverage: requirements, domain boundaries, settled decisions, scope:
Implementation coverage: correctness, applicable standards, safety:
Known gaps and limits of prior tests:
For fallback: launch/wait outcome, existing handle/status, prior coverage,
remaining criteria, and changes since the reviewed revision:
Return: PASS / FAIL / UNVERIFIED per criterion, evidence and revision,
confirmed defects, remaining coverage, and concrete blockers.
Do not fix implementation or mutate designs/shared data.
```

Size the packet to actual reviewer access. When the reviewer can access the artifacts, provide exact locators and revisions plus the contract, criteria, scope, checks and evidence limits; do not copy whole reports or logs already accessible there. When access is absent or unknown, supply the material needed for independent judgment or establish an authorized accessible location; paths alone are insufficient. A builder summary or selected excerpt cannot be the sole evidence where the claim requires source, dependency or raw-result inspection. Access uncertainty is a coverage limit, not permission to claim PASS or weaken a gate.

Use Checkpoint and evidence locators for native payloads. For reconstructed files, supply the base, patch/new-file references, expected per-file hashes and reconstruction instructions. For packed material, supply the archive locator/hash, member locator/hash, required extraction instructions and remap location. Verify the reviewer's actual ability to obtain the material; access to an index is not access to its artifacts.

For successive revisions, issue a complete current brief with the task, criteria, scope, checks, changed revision and evidence map. Reference unchanged accessible evidence and its exact observation/review basis rather than embedding it again. Do not require remembered conversation, an inaccessible prior packet or a chain of delta-only prompts. Preserve all mandatory criteria and evidence needed to judge the current revision.

When unchanged material is inaccessible, supply it again as needed or establish authorized access. Necessary relay repetition is not permission to store another durable copy of the same payload. Store each frozen packet once through the evidence convention and reference it from the revision record. No packet-size target waives independent judgment, required evidence or an independent-review gate.

Read-only QA may run authorized local tests and write review artifacts; it does not mean source reading alone. Distinguish reviewing supplied logs from independently rerunning checks. Use safe fixtures or isolated environments; ask before unapproved external or shared-data effects.

Brief the reviewer from specification and artifacts without demanding agreement with the builder's verdict. Fresh context reduces anchoring; it does not guarantee correctness.

Keep contract findings separate from implementation findings in the review return. For each, cite the requirement or applicable standard and the artifact/check supporting PASS, FAIL, or UNVERIFIED. Passing implementation checks does not establish the right behavior was built; satisfying the specification does not establish safe implementation. One reviewer can cover both; add a specialist only when risk or missing capability warrants it. Neither axis requires live integration outside the authorized environment, and static or fixture checks must not be reported as runtime proof. Apply these perspectives to the agreed discipline and scope; visual-only work does not acquire backend requirements.

Evidence requirements follow the discipline being reviewed. Copy review checks audience fit, voice, and claim support without claiming conversion improvement. Financial review checks input sources, units and currency, periods, assumptions, rounding, and independent recalculation. Decision analysis checks source quality, inference, competing explanations, and falsifying evidence. A clean check in one dimension does not prove another; role labels and repeated agreement are not proof.

When subagent output or a relay arrives, PM opens the complete criterion-level return for the scoped revision and inspects each mandatory verdict and the evidence needed to substantiate it before deciding acceptance. Record the verdict and that return's locator in the existing current entry; do not copy the report or create another receipt. If the return exists only in this session, first save it verbatim once beside the review packet; that file is its locator. A summary, tool completion or PASS word cannot substitute for this inspection. An inaccessible return or missing required evidence keeps acceptance OPEN: retrieve the existing return/evidence before considering additional QA. Missing content means the review cannot be verified here, not that it never happened. A confirmed mandatory FAIL requires CHANGES REQUIRED under the PM decision loop.

Batch confirmed findings into one rework task. For re-review, identify the changed revision, delta, affected criteria and dependencies, and prior coverage that remains valid with its revision basis. Retain unchanged mandatory criteria and evidence needed to assess the delta; do not narrow review merely to save context or repeat every test absent a concrete gap. Recheck affected criteria after rework.

Only describe dispatch as completed when a real authorized communication succeeded; otherwise provide the brief and say it awaits the user's relay.

If reviewer tooling requires an unrelated protocol, record a tooling blocker and prepare a brief for a compatible independent reviewer. Do not create an unrelated project framework, claim QA passed, or substitute same-session approval. Any exception to a required independent gate must be explicitly decided by the user.

Repair the review path first. Do not suggest waiving independent QA unless the user explicitly asks to change that gate. A deadline or unavailable reviewer does not count as that request.

Keep the reviewed batch stable while QA runs. Independent work may continue if scopes do not conflict; disclose subsequent changes to reviewed artifacts.

## Human interaction and completion

Use the user's language. Present decisions and practical consequences before technical details. Batch independent questions, state the recommendation, and avoid asking users to resolve facts available through authorized inspection.

Live integration testing scheduled last does not automatically forbid approved transport implementation or mocked tests earlier. Preserve the exact sequencing constraint rather than widening it.

Assign each tooling failure a concrete diagnostic action and owner; do not bypass a failed gate. At completion, record accepted scope, evidence, unresolved/deferred items, and any separate release authorization. Stop without expanding scope.

Before declaring a milestone ready or closed, PM runs one consistency pass over the authoritative record: statuses versus evidence, current labels versus acceptance status, settled decisions versus current implementation, acceptance bounds versus actual coverage, and backlog premises versus present facts. Resolve or escalate contradictions found; do not claim readiness on a stale record.

Keep deferred items deferred until selected within the user's existing mandate or explicitly authorized where required. Recording residual work does not grant permission to implement it whenever convenient.

A message that names one task does not withdraw other work the record already authorizes. Never skip or stop that work for these thoughts; each is a red flag:

| Red flag | Reality |
| --- | --- |
| "Only `<task>` was asked this turn." "Nothing else was requested." | The record holds the authorization; naming one task puts it first and withdraws nothing. |
| "Other authorized work is not selected in this turn." | Selected means selected in the record within the user's mandate, not named in this turn's message. |
| "The held `<task>` is still the one active production role." | A held role is inactive; the next ready authorized task becomes the one active production role. |
| "The route question for `<task>` is open, so other work waits for the same answer." "Binding other work now would pick a route the user has not seen." | Only the role whose choice is unavailable waits; every other role keeps its own binding, and the next ready authorized task gets its own staffing decision and continues (one active production role at a time; a reviewer for unbuilt work stays planned and launches only on the built revision). |

When the user's own message limits the work, for example "only `<task>`", "nothing else" or "wait", that is an explicit pause for the rest: hold it and say so.
