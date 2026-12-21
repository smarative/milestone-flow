# Staffing resolver schema

This is the compact machine contract for `scripts/staffing.py`. It uses placeholders only; real host, provider, route and model names belong in project/session JSON, not in this normative document.

Each request operation's format is its JSON example under [`staffing-request.json`](#staffing-requestjson).

## Common conventions

- Python 3 standard library only. JSON files are UTF-8 objects; unknown root, nested-object, or pool keys are not extension points.
- Canonical hash input: `json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`, encoded as UTF-8 with no trailing newline. Decision hashes omit the `decision_sha256` field itself.
- Binding-safe route/model IDs match `[A-Za-z0-9][A-Za-z0-9._-]*`. Channel IDs match `[A-Za-z0-9_-]+`.
- Dispatchable effort values contain no whitespace, `@`, `:`, or wrapper/bracket characters; they do not begin `//`; and they are not `default`, `auto`, or `n/a`. A factual current session effort may be `default`, `auto`, or `n/a`, but those values are not dispatchable delegation efforts.
- `sequence` is a positive integer, unique and increasing within a validation chain.
- v1 pools are route-local only. Multi-route shared-pool keys and effort-scoped pool keys are hard schema failures.

Portability:

- The resolver runs on any Python 3.7+ with no dependencies. The command lines below use `python3` and POSIX `\` line continuations; on Windows use `py` or `python` as installed, and PowerShell or cmd continuations (or single-line commands) instead of `\`.
- Console output never crashes on a limited-encoding console: stdout non-ASCII falls back to backslash escapes. Trackers keep their existing bytes exactly — including CRLF line endings — when `validate` appends; appended structural lines use the file's own line ending.
- Generated `capability.md` tool headings and the summary's `session_binding:` line carry a `@channel` mention outside backticks. Pasted into GitHub, Slack or a similar platform, such a mention can notify a user of the same name, so quote those lines in code spans there.

Recommended project storage:

```text
<evidence-root>/staffing/host.json
<evidence-root>/staffing/state.json
<evidence-root>/staffing/capability.md
<evidence-root>/staffing/capability-summary.md
<evidence-root>/staffing/requests/<name>.json
<evidence-root>/staffing/decisions/<name>.json
<evidence-root>/staffing/decisions/<name>.md
```

These are runtime artifacts the resolver and PM write during a session. Declarative project settings live separately in the project's settings files or the instruction-file layer's settings blocks, per milestone-flow's Project settings; PM seeds them through `state_update`, quoting each line in `append_user_lines`, never by editing `state.json` by hand.

Use absolute paths in workflow invocations. Quote every path: project folders can contain spaces. An immutable archive copy such as `hosts/<canonical-host-sha256>.json` is recommended when a manifest is replaced.

## CLI

```text
python3 "<skill>/scripts/staffing.py" manifest-check \
  --host <staffing-host.json> [--state <staffing-state.json>] \
  --out-capability <capability.md> --out-summary <capability-summary.md> \
  --out-report <manifest-report.json>

python3 "<skill>/scripts/staffing.py" resolve \
  --host <staffing-host.json> --state <staffing-state.json> \
  --request <staffing-request.json> --out-decision <decision.json> \
  --out-markdown <decision.md> [--out-state <updated-state.json>]

python3 "<skill>/scripts/staffing.py" validate \
  --host <staffing-host.json> [--state <staffing-state.json>] \
  [--capability <capability.md>] [--summary <capability-summary.md>] \
  [--decision <decision.json>]... --tracker <tracker.md> [--reply <reply.md>] \
  [--out-dispatch <dispatch.md> --out-tracker <tracker.md> | --turn-start --out-tracker <tracker.md>]
```

`--out-dispatch` requires `--reply` naming a non-empty file: the PM drafts the user-facing text to that file and validates it with the tracker before staging; without it `validate` exits 2 and the dispatch file keeps its non-dispatchable notice. `--out-dispatch` also requires `--out-tracker` naming the same file as `--tracker` (see the dispatch block below). `--turn-start` also requires that `--out-tracker`, and `validate` exits 2 when it is combined with `--out-dispatch`: it is a separate run, once at the start of each working turn. A status-only turn performs no mutations or marker writes and leaves all disclosures due. The next working turn follows the normal rule. On exit 0 it appends one `milestone-flow-turn-start` line to the tracker (see the reply rule below).

`--out-state` is required for `state_update`, `quota_rejection` and `resume`. To activate an updated state file, run `manifest-check` and `validate` on the chain with `--state <updated-state.json>`, then copy that file over the active state file and rerun `manifest-check --state <active state>` before the next `validate`, checkpoint or summary copy: the capability summary embeds the state path and hash. Each `manifest-check` run regenerates the summary: replace the tracker's `capability-summary` block with the regenerated one (never keep two), or `validate` fails on the stale or duplicate block. Schema or input failure exits nonzero; decision/state outputs are not written, while `manifest-check` still writes its diagnostic report when possible.

## `staffing-host.json`

Root:

```json
{
  "schema": "milestone-flow-staffing-host/1",
  "source": "<host-export | user-supplied | pm-transcribed>",
  "session": {"route": "<route or null>", "model": "<exact session spelling>", "effort": "<factual effort or n/a>", "model_key": "<canonical key or null>", "maker": "<maker or null>", "price": 0, "tier": 0, "route_in_binding": true},
  "routes": []
}
```

`source` names who authored the manifest: `host-export` only for an unedited machine export from the host, `user-supplied` for an inventory the user gave, `pm-transcribed` for one the PM wrote from observed host text or tools. Any other value fails.

`session.model` is required and binding-safe; use the exact session spelling when it fits the charset. When the exact spelling falls outside the binding-safe charset, put a binding-safe spelling in `session.model` and the exact host spelling in the optional `session.host_id` (added in skill revision 0.3.0); the exact spelling then counts as naming the session in user `staffing:` lines and in scanner prose, and never appears in bindings. A session that cannot be represented either way makes the manifest invalid: ask the user for the exact spelling, or use the no-resolver path in `SKILL.md` and record the limit. `session.effort_ranks` (added in skill revision 0.3.0) may be null or an object mapping effort names to non-negative integer ranks, layered over the compatibility defaults when the resolver compares the requested effort with the session effort. `session.price` and `session.tier` are non-negative integers or null. `session.route_in_binding` is boolean. A null session route cannot use `route_in_binding:true`.

Tier is metadata the host or user states; it is never derived from price. A manifest in which at least two entries carry a tier and every entry (session included) that states a price or tier has tier equal to price is price-copied: it fails when `source` is `pm-transcribed` (the PM authored those tiers) and manifest-check warns for `user-supplied` or `host-export`, where the host or user stated them. Leave tier null when nobody stated it; null-tier models then need adequacy includes or objections (see `staff`).

Each route:

```json
{
  "id": "<route or null>",
  "label": "<display label or null>",
  "status": "available",
  "status_reason": null,
  "complete": true,
  "omitted_count": 0,
  "route_in_binding": true,
  "tools": []
}
```

Rules: route status is `available`, `unavailable`, or `disabled`; `complete` is boolean; `omitted_count` is a non-negative integer. Non-null route IDs are unique and binding-safe. At most one null route and at most one route whose `route_in_binding` is false may exist.

Each tool:

```json
{
  "call": "<tool name>",
  "channel": "<channel>",
  "takes_model": true,
  "effort_option": "<option name or null>",
  "effort_ranks": {"low": 1, "medium": 2, "high": 3},
  "payload_fields": {"route": "<param>", "model": "<param>", "effort": "<param>.{effort_option}", "prompt": "<param>"},
  "models": []
}
```

Rules: tool `call` values are unique within the route; `channel` is your short name for that dispatch path, the tool name when the host gives none, and never `session`; `takes_model:false` requires exactly one implicit model entry. `effort_ranks` may be null or an object mapping effort names to non-negative integer ranks. When neither tool nor model declares them the resolver falls back to frozen compatibility defaults — `none/off:0`, `low:1`, `medium:2`, `high:3`, `xhigh:4`, `max:5`, `ultrathink:6` — a fixed table assembled from effort names seen across hosts, not a vocabulary any one host documents; declare `effort_ranks` for any host value the table does not list (for example `minimal`). Model entries override tool entries, which override these defaults. `payload_fields` may be null. Logical names are limited to `route`, `model`, `effort`, `channel`, `tool`, `prompt`; dotted paths must not collide as prefix paths, and the effort path contains exactly one `{effort_option}` placeholder. For a flat effort parameter, use `"effort": "{effort_option}"` and put the parameter's name in `effort_option`. Each `<param>` is a parameter name the host documents for that tool call; map no other logical name. The tool name itself is the call, so `tool` and `channel` are rarely parameters; manifest-check warns when either is mapped.

Each model:

```json
{
  "id": "<exact model spelling>",
  "label": "<display label or null>",
  "maker": "<maker or null>",
  "model_key": "<canonical key or null>",
  "price": 0,
  "tier": 0,
  "status": "available",
  "status_reason": null,
  "effort_option": null,
  "effort_ranks": null,
  "effort_values": ["low", "medium", "high"],
  "default_effort": null
}
```

Model IDs are unique within a tool and binding-safe; use the exact model spelling when it fits the charset. When the exact host spelling differs — typically because it falls outside the charset, as in `openai/gpt-4o` or `llama3:8b` — keep `id` binding-safe and put the exact spelling in the optional `host_id` (added in skill revision 0.3.0): a non-empty string without whitespace or control characters, invalid on `takes_model:false` (an implicit model is never sent in a payload), and never colliding with another entry's `id` or `host_id` in the same tool. The payload carries the `host_id` spelling, a user `staffing:` line naming it resolves to the entry, and the scanners treat it as an exact mention; bindings and tracker lines always use `id`. Like every manifest edit, adding or changing a `host_id` rewrites the manifest hash and invalidates the live chain, so introduce it on a new manifest or when the chain is being replaced anyway, never as a casual edit to a live one. `maker` and `model_key` are strings or null; `price`/`tier` are non-negative integers or null. `status` uses the same enum as route status. `effort_values` is an array of unique dispatchable effort values. A non-null `model_key` must have consistent maker/tier/price facts across the session and every manifest entry. Null-key models remain singleton identities `(route, tool, model)` and are never automatically rerouted cross-route.

## `staffing-state.json`

Empty state:

```json
{
  "schema": "milestone-flow-staffing-state/1",
  "user_lines": [],
  "unmatched": [],
  "constraints": [],
  "pools": [],
  "staffing": [],
  "redispatches": []
}
```

Only those root arrays plus `schema` are supported.

`user_lines[]` entries are append-only raw history:

```json
{"raw": "<original line or note>", "kind": "quota", "strength": "ranking"}
```

`kind` is `quota`, `constraint`, or `staffing`; `strength` is `ranking`, `hard`, `choice`, or `out`.

`unmatched[]` entries are keyed by exact non-empty `name` and contain `reported` boolean plus optional `note`.

`constraints[]` entries are one of:

```json
{"type": "exclude_route", "route": "<route or null>"}
{"type": "allow_only_routes", "routes": ["<route or null>"]}
{"type": "exclude_maker", "maker": "<maker>"}
{"type": "allow_delegation", "value": false}
```

`pools[]` entries:

```json
{"route": "<route or null>", "maker": null, "model_key": null, "state": "normal", "source": "user", "session_only": false, "note": "<optional note>"}
```

`state` is `tight`, `normal`, `loose`, or `out`; `source` is `user` or `quota_rejection`. Scope narrowness is route+model_key, then route+maker, then route. Maker and model key cannot both be non-null. Equal-specificity entries must not conflict; a session-only overlay may cover a user entry at the same scope. Pool `route:null` is valid only for a null-route or empty-route host. Effective selection order is `loose`, `normal`, `unstated`, `tight`; `out` blocks new placements.

`staffing[]` entries are persistent user choices:

```json
{"task": "<task or null>", "role": "executor", "raw_model": "<user spelling or null>", "model_key": null, "route": null, "effort": null, "channel": null, "route_explicit": false}
```

`task:null` applies across tasks. Non-null route requires `route_explicit:true`. `channel:session` is invalid for a reviewer. Multiple applicable non-identical entries cause `ASK_USER` rather than arbitrary choice.

`redispatches[]` entries are resolver-owned:

```json
{"task": "<task>", "role": "executor", "model_key": "<non-null key>", "effort": "<exact effort>", "count": 0, "session_only": true, "last_sequence": 1}
```

The tuple `(task, role, model_key, effort)` is unique. `last_sequence` is the positive request sequence that last changed the count, avoiding decision-path and decision-hash circularity.

## `staffing-request.json`

All operations use:

```json
{"schema": "milestone-flow-staffing-request/1", "operation": "staff", "sequence": 1}
```

### `staff`

```json
{
  "operation": "staff",
  "task": "<task id>",
  "task_kind": "<kind or null>",
  "executor": {"required": true, "minimum_tier": 2, "effort": "high", "channels": ["session", "<channel>"], "session_fit": true, "work_larger_than_brief": false, "adequacy_overrides": {"include_model_keys": [], "exclude_model_keys": []}, "reason": "<auditable role reason>"},
  "reviewer": {"required": true, "minimum_tier": 2, "effort": "high", "channels": ["<channel>"], "adequacy_overrides": {"include_model_keys": [], "exclude_model_keys": []}, "executor_context": null, "reason": "<auditable review reason>"}
}
```

At least one role is required. `minimum_tier` is a non-negative integer or null. `channels` is an ordered allowlist/preference list. `session_fit` is required when executor channels include session. `work_larger_than_brief` is required when executor is required: it is true when the work needs more than a short edit or answer the PM finishes within this turn's brief (work that is not larger stays in the session). Reviewer-only staffing requires `reviewer.executor_context` limited to `model_key`, `singleton`, `maker`, `route` and `channel`. It must carry either a non-null canonical `model_key` with `singleton:null`, or a null `model_key` with a singleton object limited to `route`/`tool`/`model` and a non-empty `model`; `channel` must be non-empty.

Adequacy is non-null `tier >= minimum_tier`, unless the canonical model key is explicitly included or excluded in `adequacy_overrides`. Explicit model/model-key staffing may replace automatic tier adequacy; constraint-only explicit staffing cannot. A valid explicit null-tier model proceeds with `tier_unknown`. Explicit session `effort:null` accepts the current session model/effort and may override tier/role-effort adequacy with a warning; hard constraints and the large-work session-`out` rule still apply.

When automatic selection keeps the executor in the session and the session's effective pool is `tight` or `out`, the executor needs a `session_reason` in two cases:

- `work_larger_than_brief` is false: `{"basis": "short-edit|answer", "note": "<why the work fits this turn's brief>"}`.
- Otherwise, when re-running the same selection with every host delegate channel appended to `channels` picks a delegate: `{"basis": "context", "note": "<why the work needs this session>"}`. The channel list, not the pools, kept the work in the session.

The note follows the objection note rules (plain words, one line, scanned). `resolve` exits nonzero with a skeleton when the reason is missing or its basis does not fit the case, and `validate` recomputes both. Staffing that names a model or the `session` channel is the user's choice and needs none. The decision records `session_disclosure` and emits a `staffing-session` block:

```text
executor: session `<session binding>` kept for small work, pool=<tight|out>; reason <basis> (<note>)[; requested effort <e> is above the session effort <s>]; FLAG: the session's pool is <tight|out>
```

In the channel case the line is:

```text
executor: session `<session binding>` kept because the request's channels exclude delegate `<delegate binding>` (pool=<pool>), pool=<tight|out>; reason context (<note>)[; requested effort <e> is above the session effort <s>]; FLAG: the session's pool is <tight|out>
```

The effort clause appears when the role's requested effort ranks above `session.effort`, which a session binding always uses. The summary adds `executor_session: ...`.

Optional per-role `objections` record why a candidate is not used:

```json
{"objections": [{"model_key": "<key or null>", "channel": "<channel, session, or null>", "basis": "<capability|context>", "note": "<why>"}]}
```

Each entry names exactly one of `model_key` or `channel`. `basis` is `capability` (the model is not adequate for this work) or `context` (the channel or session context is unsuitable). `note` states the reason in plain words on one line; null, empty, `<...>` placeholders and control characters fail. Notes render inside the generated summary block, so `resolve` and `validate` also reject a note that contains any binding-like form or fails the prose scans (embedded options, spelling drift, banned pool or capability forms). The decision summary renders each as `<role>_objections: model:<key>=<basis> (<note>)` or `channel:<channel>=<basis> (<note>)`. `pool` and `quota` are rejected: pool state ranks only after price and adequacy and never justifies an exclusion. Notes also fail on a channel-less binding form (see the validation contract).

When automatic selection picks a delegated binding, every cheaper constraint-allowed, available, non-`out`, effort-capable candidate that the request excluded or omitted needs an objection; when the selected price is null, every candidate with a numeric price counts as cheaper. Automatic selection includes constraint-only user staffing (route, channel or effort with no model); candidates outside that user restriction are the user's exclusion and do not count. Only staffing that names a model skips the check; for a reviewer only candidates whose independence rank is no worse count. Excluded or omitted means: its key is in `exclude_model_keys`; or it is not included while its tier or the role's `minimum_tier` is null; or its channel is outside `channels`. For the executor, the session counts when its price is lower, hard constraints allow it, and it is not large work with an `out` session pool; it is removed when `session` is absent from `channels` or `session_fit` is not true. A model-key objection is an adequacy reason: it covers placements of a key the request did not include. A candidate that is adequate (included, or tier at least `minimum_tier`) but removed by `channels` or `session_fit` needs a channel objection, `session` for the session. A channel objection covers that channel. A known tier below a known `minimum_tier` is itself the declared objection; null-key models have no adequacy lever and are not counted. `resolve` exits nonzero listing uncovered candidates and prints a copy-ready `objections` skeleton with each `basis` left as a placeholder to choose; `validate` recomputes the same rule for every supplied `staff` decision.

Reviewer independence compares rank first (0 another stated maker, 1 another model of the same stated maker, 2 everything else, including any unknown maker), then, within rank 2 (ranks 0 and 1 already prove a different model), puts a candidate whose non-null model key differs from the executor's non-null key before the executor's own model or an identity with a null key on either side. Reviewer selection, reviewer proposals, the executor's reviewer-availability tie-break and the objection check above all use this full order.

When a request objection covers such a candidate (the objection decided the selection), `resolve` records it in the decision's `disclosures` (`role`, `candidate`, `pool`, `objection`) and emits a `staffing-disclosure` block, one line per removed candidate:

```text
<role>: objection model:<key>=<basis> (<note>) removed cheaper `<binding>` (price <p>), pool=<state>; FLAG: the cheaper candidate's pool is <tight|out>
```

The `; FLAG: ...` suffix appears only when that candidate's pool is `tight` or `out`; a session candidate reads ``session `<binding>` (price <p>)``. The decision summary adds `<role>_disclosure: ...` for each role with a disclosure. `validate` recomputes `disclosures` for every `staff` decision and fails when they differ; other operations carry none. The reply rule for this block is under the validation contract.

When a `staff` decision binds an `OK` reviewer in independence rank 2, including a reviewer-only decision against its `executor_context`, `resolve` records `independence_disclosure` (`reviewer` binding, `executor` identity, `case`, `models`) and adds one line to the `staffing-disclosure` block after any objection lines. The identity is the executor context the rank used: its model key, else its singleton `<route>/<tool>/<model>`, with `null` for a null part. `case` is `maker-unknown` (a null maker on either side; `models` is `differ` for two unequal non-null keys, `same` for equal keys, `unconfirmed` for a null key), `same-maker-same-model` (stated equal makers, equal non-null keys) or `same-maker-model-unconfirmed` (stated equal makers, a null key on either side). Makers are never inferred from labels. Ranks 0 and 1 record and emit nothing.

```text
reviewer: independence rank 2, `<binding>` reviews executor `<identity>`: <text>
```

`<text>` is fixed per case: `maker independence unknown (no maker stated on at least one side); ` then `models differ`, `same model, so blind spots are shared` or `model identity unconfirmed (no model key on at least one side)`; `same maker and same model: fresh context only, so blind spots are shared`; or `same maker; model identity unconfirmed (no model key on at least one side), so no model independence is shown`. The decision summary adds `reviewer_independence: rank 2 (<case>, models <models>); copy the staffing-disclosure block into the user reply unchanged`. `validate` recomputes the record from the reviewer binding and `role_context.reviewer.executor_context` for every `staff` decision and fails when it is missing, extra or different; other operations carry none. The block's tracker and reply rules apply unchanged.

**A covering objection must not follow the pool order.** The guard judges each objection, not each placement. An objection is pool-aligned when every cheaper candidate it removes sits on an effective pool strictly tighter than the selected binding's (`loose`, `normal`, unstated, `tight`, loosest first). If it also removes a candidate on a pool no tighter than the selected binding's, pool cannot explain it, and everything it removes is spared; a spared model-key objection also spares that key's candidates credited to another objection (the first matching objection is credited). For a pool-aligned objection, `resolve` exits 2, and `validate` fails the `staff` decision, for each removed candidate whose declared tier is not below the selected binding's. Two known tiers compare numerically; a null candidate tier under a known selected tier counts as below, so the objection stands; a known candidate tier under a null selected tier, or two null tiers, count as not below. Either basis and either target count, the session included. The message names both bindings with price, pool and tier and gives two ways out: drop the objection and let the candidate compete (include its key or restore its channel), or hold the role and ask the user; staffing that names a model skips the check, as above. Exempt: a candidate in the lightest price class among usable placements (available route and model, pool not `out`, and the session when hard constraints allow it) while the role declares no model of that price adequate on any placement: a judgment against a whole price class, made on every pool alike. Trade-off: on a null-tier host, a PM who legitimately distrusts a cheaper candidate that survives only on tighter pools, above the lightest class, must ask the user once; a stated tier that puts the candidate below the selected binding removes the question. The exemption rests on the role's own adequacy statement, so a role that declares no model of the lightest price adequate rejects that whole class without a question.

### `state_update`

```json
{
  "operation": "state_update",
  "append_user_lines": [],
  "set_constraints": null,
  "upsert_pools": [],
  "clear_user_pool_scopes": [],
  "set_staffing": null,
  "upsert_unmatched": [],
  "mark_unmatched_reported": []
}
```

At least one mutation is required. Omitted fields leave state unchanged. `append_user_lines` only appends. Non-null `set_constraints`/`set_staffing` replace the complete arrays. A pool upsert holds only `route`, `maker`, `model_key`, `state` and an optional `note`, for example `{"route": "<route or null>", "maker": null, "model_key": null, "state": "tight"}`; the resolver adds `source:user` and `session_only:false`, and rejects a request that contains them. Upserts are exact-scope; conflicting duplicate upserts or simultaneous upsert+clear of one scope are invalid. Clear scopes never widen. Upserts remove covered session-only rejection overlays. Pool changes (`upsert_pools`, `clear_user_pool_scopes`, `upsert_unmatched`) require at least one `append_user_lines` entry: pool scopes are user facts, and the scope rule below quotes the line. `upsert_unmatched` preserves an already-true `reported` flag; `mark_unmatched_reported` only sets it.

A `quota` user line is literal when its words read as `<route id> <pool word>` pairs (exact route id spelling, one of `tight`/`normal`/`loose`/`out`, no other catalog model, label, key or maker name) that equal the request's route-only upserts, with no clear or unmatched entry. When the request changes pools but appends no `quota` line, its lines of other kinds are read this way instead; with a `quota` line, only `quota` lines are read. Otherwise the decision records `scope_disclosure` and emits a `staffing-scope` block that quotes each quota line and lists what was recorded:

```text
user line: "<raw line>"
recorded: route=<route> maker=<maker|any> model_key=<key|any> state=<state>
cleared: route=<route> maker=<maker|any> model_key=<key|any>
unmatched: "<name>" (no pool recorded)
scope: only the scopes above changed; other routes, makers and models keep their own pool state
```

The summary adds `scope_disclosure: ...`; `validate` recomputes the block from the request.

### `quota_rejection`

```json
{
  "operation": "quota_rejection",
  "task": "<task id>",
  "role": "reviewer",
  "ready_for_review": true,
  "prior_decision": "<absolute prior decision path>",
  "rejection": {"route": "<route or null>", "maker": null, "model_key": null, "raw_message": "<observed failure>"}
}
```

`ready_for_review` is boolean for reviewer and null for executor. Rejection scope names at most one of maker/model key and uses the narrowest clearly implied route-local pool. A raw message that names models still usable on the same route makes a narrower pool clear: the rejected model's maker on that route when the manifest states that maker and no named model shares it (a named model whose maker the manifest does not state counts as sharing it), otherwise the rejected model's model key when it is non-null; a null-key binding has no narrower pool, so the scope is the route. When no narrower pool is clear, it is the route, and the PM tells the user that the whole route is recorded `out` for the session because no narrower pool was identified. Validation uses the embedded prior decision supplied with `--decision`; it recomputes mutation and `last_sequence` from input state, request, host and that supplied prior decision.

The resolver reroutes automatically at most once per task/role/model/effort: only from a PM-chosen route, only for the same non-null canonical model key at the exact effort, and only onto another allowed route whose effective pool is explicitly `loose` or `normal`. It never reroutes to `unstated`, never switches a user-chosen route, and never reroutes a session or null-key identity across routes. Otherwise it emits `HOLD` (or `AWAITING_RELAY` for a ready review) with nearest proposals in this order: the same canonical model elsewhere (its best allowed placement on each other route, in placement order, up to the cap of 3), then the same stated maker, then the role-aware comparator, then labeled lower-tier options. Null-tier candidates take part and rank after known-tier candidates within each group, PM-included keys first among them (under null tiers the include list is the adequacy judgment); each carries `tier_unknown: true` and the `tier_unknown` label in the proposals block. Candidates covered by a request objection (model key or channel) are not proposed, except the same canonical model being replaced. Proposals are never dispatched automatically.

### `resume`

```json
{"operation": "resume"}
```

Resume removes session-only pool overlays and session-local redispatch counts. It does not remove user-stated pools, constraints, staffing, unmatched entries or user lines.

## Decision artifact

Resolver output has `schema:"milestone-flow-staffing-decision/1"` and contains:

- `sequence`, `operation`, `task`, top-level `status`, `reviewer_required`, `decision_sha256`;
- `inputs` with host/state/request canonical SHA-256 values, plus prior-decision hash when applicable;
- `outputs.state_sha256`;
- embedded exact `request`, `input_state`, `output_state`;
- `roles` keyed by `executor`/`reviewer`, each with `status`, `binding`, `payload`, `proposals`, `warnings`, `reason`, and optional `handoff_instruction` when a manual relay/handoff is applicable but no relay target may be invented;
- `role_context` with effective role inputs, user-resolved canonical facts, adequacy and reviewer context facts;
- `supersedes` null or exactly `{decision_sha256, sequence, role}`;
- `sibling_effect` null or exactly `{role, decision_sha256, sequence, disposition}`;
- optional `disclosures` (staff only; present only when an objection removed a cheaper candidate), `session_disclosure` (staff only), `independence_disclosure` (staff only; present only for an `OK` reviewer in independence rank 2) and `scope_disclosure` (`state_update` only);
- `copy_blocks` keyed by lowercase ASCII hyphenated kinds.

A selected binding contains exact route, model, effort, channel, tool, maker, canonical key/singleton, price, tier, pool state, route/effort origins, redispatch count, binding text and session boolean. Binding text is `<route>/<model>:<effort> @<channel>` when route-in-binding applies, otherwise `<model>:<effort> @<channel>`. Payloads are generated only from manifest `payload_fields`; the model value is the entry's `host_id` when it carries one, else its `id`. Fixed-model tools set logical `model_implicit:true`, omit the host payload model field, and no-control efforts use synthetic `n/a` in the binding rather than inventing a payload value.

PM-selected effort uses the exact value first, otherwise the nearest ranked value, ties downward. User effort is never lowered or approximated. `none`/`off` are never automatic fallbacks.

Generated copy blocks use HTML comment delimiters:

```text
<!-- milestone-flow-staffing:begin decision-summary -->
...
<!-- milestone-flow-staffing:end -->
```

Decision kinds are `decision-summary`, `staffing-bindings`, `staffing-proposals`, `staffing-disclosure`, `staffing-session` and `staffing-scope`, plus the checkpoint-safe `capability-summary`, whose `manifest_warnings:` line repeats manifest-check's warnings (for example price-copied tiers) so they travel into the tracker. The decision Markdown begins with `milestone-flow-decision: sequence=<n> sha256=<hash>`. Resolve output carries no copy-ready payload: an `OK` delegated role's summary says it is not dispatchable until `validate` exits 0, and the payload stays in `decision.json`.

`validate --out-dispatch <path>` first overwrites the file with a non-dispatchable notice, before reading any input, so every failure leaves it non-dispatchable; only on exit 0 does it write one block per active `OK` delegated binding among the supplied decisions:

```text
<!-- milestone-flow-staffing:begin staffing-dispatch -->
milestone-flow-dispatch: sequence=<n> sha256=<decision hash> task=<task> role=<role>
<role>: `<binding>`
call: <tool call>
<host payload JSON>
<!-- milestone-flow-staffing:end -->
```

On exit 0, `validate` also appends to the `--out-tracker` file (which must be the `--tracker` file) every staged block the tracker does not already hold, plus each `staffing-disclosure`, `staffing-session` and `staffing-scope` block of this turn's decisions (see the reply rule) that the tracker does not already hold verbatim, plus one `milestone-flow-reported: sequence=<n> sha256=<hash>` line for each supplied decision reported this turn that the tracker does not already hold, before it writes the dispatch file. Re-staging appends no block twice. It also re-appends any missing block of the tracker record described below; such a block goes to the tracker only, never to the dispatch file. So no staged call exists without its tracker record. The tracker path is an explicit output argument, and existing tracker bytes are kept; block comparison normalizes line endings, so a tracker or reply saved with CRLF line endings still validates. Do not copy the blocks into the tracker again; a reply copy is optional. The live call is the `call:` tool with that JSON, replacing only the `<prompt>` value. When the tool's documentation requires a parameter that no `payload_fields` logical name can map, the PM adds that parameter to the live call and records it: it writes one file per live call, `<evidence-root>/staffing/added/<decision file stem>-<role>.json` with `<role>` `executor` or `reviewer`, holding a flat JSON object of each added parameter name to its exact value, and puts only that file's path and SHA-256 in the tracker, as one line per call `added parameters: <path> sha256 <hex>`, so the tracker scans never see the names or values. The executor and reviewer calls of one decision may add different values. A parameter the tool marks optional is added only when a user instruction or a host rule requires a non-default value for this call, and is then recorded the same way; otherwise it is left out and the host's default applies; every generated field stays as generated, and an added parameter never sets or changes the route, model, effort, channel or prompt. `validate` does not see the live call, so it cannot check an added parameter. When the tool declares no `payload_fields`, the third line is instead `host_mapping_required: ...` and the JSON is the logical payload (`route`, `model`, `effort`, `channel`, `tool`, `prompt`): it is not a call until the PM maps it to the tool's documented parameters. Copied into tracker/reply, an exact dispatch block for any supplied `OK` delegated binding, including a later superseded one, is an exempt generated block; any other or altered staffing block fails.

## Validation contract

`validate` recomputes host/state/request/decision hashes, embedded schema validity, payload/binding exactness, state lineage, redispatch counts, supersession and sibling effects. When the earliest supplied decision is a `staff` or `quota_rejection` decision, it must consume a state with no user lines or unmatched names: only a `state_update` records them, so the decision that recorded them must be supplied too, and with it any `staffing-scope` block it carries. A `state_update` head (a state seeded from a checkpoint) or a `resume` head (a handoff) may start a chain on such a state. The decision operation must match its embedded request operation, and the deterministic top-level status must recompute from role statuses. Supplied decisions must have verbatim reference and copy blocks in tracker or reply. Outside exempt generated blocks, it hard-fails malformed binding-like forms, undeclared efforts/channels/models, split wrappers, two-token effort forms, channel-less binding forms (a catalog id or label with an effort declared for that model, written `[<route>/]<model>:<effort>` with no `@<channel>`; any manifest route id may qualify it, even one the model is not placed on; other prefixes are plain paths, and non-matching text passes), embedded option names, route-scoped dot/hyphen spelling drift, and use of a superseded binding as active. A superseded or rejected binding may appear only inside its quoted generated block (bindings or dispatch, at most once per file); history in prose uses plain words, not the binding text. Capability-only validation still performs those scans on tracker/reply, including when the generated capability summary is embedded verbatim.

**Reply blocks are required for this turn's decisions.** This turn's decisions are the supplied decisions the tracker holds no `milestone-flow-reported` line for, plus those whose report line comes after the tracker's last `milestone-flow-turn-start` line. With no turn marker, every reported decision is this turn's. Every staging run of the turn therefore stays due: a second staging run (for example the staff decision after a `state_update` was staged) does not retire the first run's blocks, and re-staging appends no second report line. With `--reply`, every such decision must have each `staffing-disclosure`, `staffing-session` and `staffing-scope` block it carries unchanged in the reply itself; the tracker copy alone fails. For a decision already reported, when the same run also supplies an unreported decision (a new turn's first staging, or a resume), the failure says that, if it belongs to an earlier user turn, the PM runs `validate --turn-start --out-tracker <tracker.md>` once at the start of this turn; a run whose supplied decisions are all reported gets no such hint, so a same-turn failure never offers the step that would hide its own block. A `--turn-start` run judges its own reply as if its marker were already written. Decisions reported before the last marker are history and are not required again. Report and decision reference lines must name supplied decisions. Trade-offs: omitting the turn-start step only keeps earlier blocks due (noise over evasion). A turn validated without `--out-dispatch` records nothing, so its decisions stay due until a staging run records them. Writing the marker inside a turn, or hand-writing marker or report lines, deliberately hides blocks the turn owes; the tracker is trusted evidence, so validate cannot detect lines written outside the protocol. Rejected alternatives: a PM-supplied `--report` list, which is evadable by omission for decisions that stage nothing; treating the last group of report lines as the turn, which a second staging run in one turn retires.

**The tracker keeps the staging record.** A decision's record is its report line plus every staged dispatch block of its `OK` delegated bindings. A supplied `quota_rejection` proves its prior decision was staged, so the prior's blocks belong to the record too, including the rejected and any invalidated sibling binding. A record block missing from the tracker fails every run except a staging run, which re-appends it to the tracker. The reply blocks a staging run appends serve a reader of the tracker alone and are not part of the record: the record check never asks for them, staging appends only this turn's, and the reply rule still requires them in the reply. Every run still needs each supplied decision's copy blocks in tracker or reply, so a later edit that drops one from the tracker fails every run, staging included; the failure says to copy it back unchanged into the tracker from that decision's markdown (the `resolve --out-markdown` file). A rewrite from a stale copy that drops both the blocks and the report line of a decision no rejection names leaves the tracker as it was before staging: that decision's reply blocks are due again, and the next staging run re-appends the record.

Validation is an integrity gate, not proof that the initial manifest is faithful, adequacy is objective, natural language was parsed deterministically, or a live host dispatch was physically intercepted.
