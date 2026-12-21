---
name: milestone-staffing
description: Use when a milestone-flow session chooses an executor, reviewer, model or effort, or when the user gives quota, constraint or staffing lines in a milestone-flow session.
---

# Milestone Staffing

Check intent before every operation. For status only, inspect recorded choices and follow core read-only drift checks without writing anything. Skip turn markers, manifest generation, resume, updates and staging. Report uncertain bindings. This also applies with an older core. On the next working turn restore any pending resume once before binding and follow normal validation. Never retire unreported decisions.

Beta add-on to the `milestone-flow` skill. Skill revision: `0.4.0`; record it in each checkpoint and handoff you save. Use it to choose who executes a role or review: session or delegate, model and effort. It never changes review requirements, eligibility, scope or permissions; the `milestone-flow` protocol decides those. Role cards, checkpoints, the QA dispatch lifecycle and the manual relay named below are defined there. If `milestone-flow` is not installed, say so and stop.

`<skill>` below is the absolute path of the directory holding this file. The command lines use `python3` and POSIX `\` line continuations; on Windows use `py` or `python` as installed, with the shell's own continuation style or single-line commands.

A `lanes:` line is a set of user staffing choices: `build` covers executors and `check` reviewers. Encode each as under Explicit staffing. In the tracker or reply, write lanes only on a `lanes:` line; `validate` rejects the same `model:effort` text anywhere else. A lane for another role, such as `scout`, applies when PM uses that role.

The resolver is required for pool-aware staffing. PM judges risk, adequacy, natural-language meaning, review needs and user communication, and arranges dispatch. The resolver owns deterministic selection, state mutation, artifacts and validation once those judgments are JSON. Invalid input exits nonzero without a decision.

## Detect host capability

In this skill, `E` is the absolute `<evidence-root>/staffing` path, not the evidence root itself. Before the first binding, create `$E/host.json` with [the schema](references/staffing-schema.md) and `$E/state.json` with its empty state. It is project/session state, the only authority for routes, tools, exact spellings, effort controls, availability, coverage, maker, price and tier. When an exact host spelling falls outside the binding-safe charset, the manifest carries it in `host_id` and keeps a binding-safe `id` for bindings; see the schema. `source` names its author: `host-export` only for an unedited host export, else `user-supplied` or `pm-transcribed`. Maker and tier stay null unless the host or user states them; tier never from price. Copy `payload_fields` only from the dispatch tool's documented parameters.

Run the manifest check with absolute paths:

```text
python3 "<skill>/scripts/staffing.py" manifest-check \
  --host "$E/host.json" --state "$E/state.json" \
  --out-capability "$E/capability.md" \
  --out-summary "$E/capability-summary.md" \
  --out-report "$E/manifest-report.json"
```

Exit 0 writes capability, checkpoint-safe summary and report. Copy generated blocks verbatim; after a rerun, replace the tracker's summary block. Checkpoint paths and SHA-256 of manifest, capability, summary, report and state; never hand-copy the catalog. Generation proves consistency, not faithful inventory.

Reuse the manifest on the same host. Re-detect after dispatch error, user-reported provider change or resume elsewhere. An unservable saved binding becomes a user proposal; hold only that task.

## Staff each role

Write each request as `$E/requests/<name>.json` from its operation's [JSON example](references/staffing-schema.md#staffing-requestjson); use a unique positive increasing sequence. Adequacy, channels and `session_fit` are judgment, never pool state. If a cheaper candidate is excluded or omitted while a costlier one wins, give it an objection with basis `capability` or `context` and a note; resolve rejects a missing one or a pool/quota basis. Resolve:

```text
python3 "<skill>/scripts/staffing.py" resolve \
  --host "$E/host.json" --state "$E/state.json" \
  --request "$E/requests/<name>.json" \
  --out-decision "$E/decisions/<name>.json" \
  --out-markdown "$E/decisions/<name>.md" \
  --out-state "$E/state.next.json" # mutations only
```

Statuses: `OK` dispatchable after validation; `ASK_USER` needs judgment; `HOLD` blocked; `AWAITING_RELAY` needs fallback; `PENDING_EXECUTOR` not evaluable; top-level `PARTIAL` is mixed. Never dispatch a proposal, alternative, queued binding or unresolved explicit choice as selected.

At the start of each later working turn, first run `validate` with `--turn-start`, as the schema says. Draft the reply as a file; copy the decision reference and blocks verbatim into tracker/reply, summary-named blocks into the reply unchanged; validate both:

```text
python3 "<skill>/scripts/staffing.py" validate \
  --host "$E/host.json" --state "$E/state.json" \
  --capability "$E/capability.md" --summary "$E/capability-summary.md" \
  --tracker "<tracker.md>" --reply "<reply.md>" \
  --out-dispatch "$E/dispatch.md" --out-tracker "<tracker.md>" \
  --decision "$E/decisions/<each>.json"
```

Pass every decision tracker/reply references, plus each rejection's prior; `--state` must be the latest mutation's output. For mutations, manifest-check and validate with `--state $E/state.next.json`, copy it to `$E/state.json`, then rerun `manifest-check --state $E/state.json` before the next validate or checkpoint.

Only validate exit 0 writes dispatch blocks, to `$E/dispatch.md` and the tracker; never copy them again. The live call is its `call:` tool with its JSON, replacing only `<prompt>`; add only a parameter the tool or a user/host rule requires that `payload_fields` cannot map, never one setting route, model, effort, channel or prompt, and record it as the schema says. A `host_mapping_required` block is no call until mapped. A reviewer's block for unbuilt work waits until the build is finished and its revision frozen. Validation cannot prove live dispatch was intercepted.

Name a superseded or rejected binding only by quoting its generated block, at most once per file; if already there, use plain words.

User effort is never lowered or approximated. Unknown maker, price, tier or incomplete inventory is explicit, never normalized. The resolver rejects shared or effort-scoped pools; if the user states one, disclose that and ask before proceeding, never splitting it into route-local pools or dropping effort.

## Explicit staffing

A user's executor, route, model or effort choice replaces this file's choice for that role; review eligibility does not change. Encode it structurally; a valid null-tier choice proceeds with `tier_unknown`.

Resolve every choice before dispatch. Never silently substitute an ambiguous, unavailable, unconfirmable, hard-constrained, `out` or unsupported-effort choice. Report status and proposals in generated order. Hold only the affected role; a reviewer choice for unbuilt work never holds the build. If a ready or launched reviewer is unavailable or rejected, follow the QA dispatch lifecycle at once.

## User lines

Encode natural language through `state_update`; the resolver never guesses omitted meaning.

The project settings — the config files or the instruction-file layer's settings blocks, under milestone-flow's project-settings precedence — supply user lines too. At session start, before the first binding, encode the effective `lanes:`, `constraint:`, `staffing:` and `quota:` lines through one `state_update`: quote each config line exactly in `append_user_lines` (`lanes:` lines take `kind: "staffing"`, strength `"choice"`) so the decision's lineage records them, never verbatim into tracker or reply prose apart from the `lanes:` line itself, and name the source file there in plain words. `set_constraints` and `set_staffing` each replace the whole array — pass the union of recorded and added entries, except that a user-approved override replaces its key's entry rather than adding beside it. Encode only `build`/`check` lanes as cross-task executor/reviewer choices; other lane names stay in `append_user_lines` and apply when PM uses that role. When a session already records user lines, seed only the lines it does not already record. Never seed them by editing `state.json` by hand.

- `constraint` is hard; `staffing` is a user choice; `quota` is ranking except explicit `out`.
- Quota statements update only what they name. A route/maker/product name without `on <route>` means the same-named route pool, not models elsewhere or shared pools.
- Never guess unmatched names. Record `unmatched`, report once, and ask when meaning matters.
- Append raw user lines exactly. Retractions replace the whole constraint/staffing array. Pool upserts replace only their exact scope.
- A covering explicit user reset clears covered session-only rejection overlays; unrelated rejection state remains.

Say why a used `tight` pool was chosen (price and adequacy precede pool); only `out` makes a pool unavailable.

## Quota rejection and resume

For explicit quota rejection or unavailable route/tool, write `quota_rejection` naming prior decision path, task, role, rejection scope, raw message and review readiness. Use the narrowest clear pool; else the route, saying it is `out` this session as no narrower pool was identified. A message naming models still usable on the route makes a narrower pool clear: the rejected model's maker if the manifest states it and no named model shares it, else its non-null model key, else the route. The resolver records the session-local `out` overlay and redispatch count and reroutes at most once (same canonical model and exact effort, PM-chosen route, explicit `loose`/`normal` pool).

A ready review with no valid reroute becomes `AWAITING_RELAY` (under a recorded no-fallback rule, hold it and ask instead of presenting the relay); unready review or production becomes `HOLD`. Use generated proposals; never improvise.

On resume, use resolver `resume`: it clears session-local rejection overlays and redispatch counts, keeping user-stated `out`, constraints, staffing and unmatched history. Saved bindings on another host are proposals until revalidated. Compare the project settings with the restored state: lines the state already records need no `state_update`; constraints they add accumulate, and unrecorded lanes, staffing choices and quota scopes are seeded the same way — `set_constraints`/`set_staffing` replace whole arrays, so pass the union of recorded and added entries, replacing a key's entry on a user-approved override. When both state the same scope or setting differently, report the difference once and apply the change only when the user asks — the recorded state stays authoritative for the resumed session.

## Verification binding

- A maker is the company that made the model, not the serving route/tool. The same model on another route is the same model; in fresh context it may review.
- Prefer another maker's model, then another same-maker model, then the same model in fresh context with shared blind spots recorded. Different effort alone is not different.
- Set reviewer tier/effort from the role request; review alone is no reason for maximum effort. Among otherwise-equal executors, prefer the choice leaving the best reviewer independence rank without letting pool looseness inflate cost.

## Record and learn

The resolver learns no hidden state: encode outcomes in the next role request or state update and say why.

- Same-setup rework continues the executor's thread/worker when allowed; changed setup starts a new dispatch.
- Two failures on one criterion: raise one step next time: effort or the next same-maker model tier at the same effort, never both, never straight to maximum.
- Repeated clean passes on one task kind: lower one step next time and say why.

Staff without the resolver only when Python 3 cannot run, never for the schema's length or an unfamiliar request format. Then do not claim the pool-aware path; disclose the missing resolution/validation, follow the Staffing reference in `milestone-flow`, and record the limit.
