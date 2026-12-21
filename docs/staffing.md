# Steering models and quota

This guide is for the optional `milestone-staffing` add-on, which is in **beta**. You do not need it to use `milestone-flow`: a `lanes:` line in the core skill covers fixed model choices.

Install the add-on when several providers or quotas are in play and you want the choice ranked, checked and recorded. It needs Python 3 and adds noticeably more process to each dispatch.

A `lanes:` line works here too. The add-on treats each lane as your own staffing choice.

This section explains how to steer who does the work. The route, model and maker names in its examples (`claude`, `codex`, `devin`, `claude opus 5.5` and so on) are illustrations; the skill checks every choice against what the current host offers. The rules themselves are in [the skill](../skills/milestone-staffing/SKILL.md).

## Words you will see

- **Role:** a bounded responsibility. Staffing fills two kinds of slot: the *executor*, who carries out a role such as the build (or a scout, when the PM uses one), and the *reviewer*, who checks the work independently.
- **Route:** one way the host can send work out, such as a provider's tool. A route serves models.
- **Model:** an exact model the host offers on a route. The same model on two routes is still the same model.
- **Effort:** the level a model runs at, from the values the host offers for it, such as `low`, `medium`, `high`, `xhigh` or `max`.
- **Maker:** the company that made a model, not the route that serves it. It counts only when the host or you state it.
- **Pool:** the quota or plan that bills a dispatch; each route has its own. Its state is `tight`, `normal`, `loose` or `out`; a pool nobody described is *unstated*.

**Who decides what.** The PM decides the formation, whether review is needed, which models are adequate for the work, and what your plain words mean. These are judgments, not mechanical rules. When Python 3 is available, the resolver then applies your limits, ranks the candidates and writes the bindings mechanically. You decide the limits (`constraint:`), your own picks (`staffing:`) and pool states (`quota:`), and you may state facts the host does not give, such as a model's maker. No line changes whether review is required, who may review, the scope or the permissions.

## The three lines together

Each line is optional, and plain words work too: the PM records what you say the same way. There is no fixed grammar beyond the forms shown here, except the plain `quota:` pair form described below. Put each line on its own line; they combine. Constraints remove candidates, your staffing choice must still pass them, and pool states rank what is left.

| Line | Kind | It changes | It never changes |
| --- | --- | --- | --- |
| `constraint:` | hard limit | which routes or makers may be used, and whether work may be delegated | review requirement or eligibility, scope, permissions |
| `staffing:` | your choice | the executor, route, model or effort for a role | review eligibility; your effort is never lowered |
| `quota:` | ranking; only `out` blocks | which candidate wins once price and tier are equal | which model is adequate or cheapest |

**What persists.** Your lines as written, constraints, staffing choices, the pool states you stated (`out` included) and unmatched names are kept in the project's staffing state, recorded in the checkpoint, and survive handoff and resume. Only the `out` marks made after a quota rejection and the automatic re-dispatch count are session-only.

**Changing your mind.** Taking back a constraint or a staffing choice rewrites that whole list as it now stands, so say which earlier ones still apply. A new `quota:` statement replaces only the exact scope it names. Two different choices that apply to the same role and task make the skill ask which one you mean, so say when a new choice replaces an old one.

**Names the skill cannot match.** If a line names a route, model or maker the host does not list, the skill does not guess. It records the name as unmatched, tells you once, and asks you only when the meaning matters for a decision.

## `constraint:` hard limits

The resolver can enforce exactly four kinds of constraint:

| Kind | Example | Effect |
| --- | --- | --- |
| exclude a route | `constraint: never use the codex route` | nothing runs on that route, including the current session if it is on it |
| allow only some routes | `constraint: only the claude route` | every other route is unused, the current session included if it is elsewhere |
| exclude a maker | `constraint: never use models made by <maker>` | that maker's models are unused; so is any model, the current session included, whose maker is not stated, because the skill cannot show it comes from someone else |
| no delegation | `constraint: no delegation` | work stays in this session; work that cannot is held with a manual relay or handoff, and an independent review needs the manual relay |

Any other limit, such as a cost ceiling, is applied by the PM's judgment; the resolver does not enforce it. When constraints rule out every candidate for a role, that role is held (`HOLD`), or the skill asks you (`ASK_USER`) when an allowed part of the host's list is incomplete or has no stated tiers. Proposals never break a constraint, so the way forward is usually to relax it.

## `staffing:` your own choice

```text
staffing: build with claude opus 5.5 high, reviewer with devin swe-2.1 high. Work on T7.
staffing: reviewer for T9 with devin swe-2.1 high on the devin route
staffing: build in this session
```

Name a role and any of a model, an effort, a route (`on the <route> route`) or this session. Name a task to limit the choice to it; otherwise it applies to every task. What the skill does with it:

- It replaces the skill's own choice for that role. Naming a model is your adequacy judgment: the model is not rejected for its stated tier, and one with no stated tier is used with a `tier_unknown` note.
- Giving only a route or an effort is a limit, not a pick: the skill still chooses the model inside it.
- Your effort is used exactly; it is never lowered or approximated.
- Review eligibility does not change. A reviewer you pick still needs fresh context and must not have built the revision, and a reviewer is never this session.
- `build in this session` keeps the build here as the session already runs; the session cannot switch model or effort.
- A choice that is ambiguous, unknown, unavailable, hard-constrained, on an `out` pool or at an effort the model does not offer is never swapped silently. You get `ASK_USER` or `HOLD`, with up to three generated proposals when any exist: the same model on other routes first, then the same maker's models, then comparable ones, then labelled lower-tier ones. Candidates with no stated tier carry a `tier_unknown` label and can come before labelled lower-tier ones. The list can be empty, for example when no candidate can serve your exact effort or when the choice was this session.
- Only the affected role waits. A reviewer choice for work not yet built never holds the build.

## `quota:` pool states

Candidates are ordered by price (cheapest first; a candidate with no stated price sorts after every priced candidate), then by stated tier (higher first), and only then by pool: `loose`, `normal`, unstated, `tight`. For a reviewer, independence from the executor comes before all of these. A pool state therefore never makes a costlier model win. A `tight` pool is still used when its model is the cheapest adequate choice, and the skill says why. Only `out` makes a pool unavailable: no new work is placed there. The one exception is the session you are talking to: small work the PM finishes within this turn may stay in it even on an `out` pool, and the reply flags that. When one model is offered on several routes, the route with the looser pool serves it.

Scope, from widest to narrowest:

```text
quota: claude tight
quota: <maker> on devin tight
quota: <model> on devin out
```

A route's name alone means that route's own pool, even when the word is also a maker or product name. `<maker> on <route>` covers that maker's models on that route only, and `<model> on <route>` one model there. The narrowest statement that applies wins. The plain way to set whole-route pools is a line of `<route> <state>` pairs, with route ids and state words (`tight`, `normal`, `loose`, `out`) spelled exactly, such as `quota: claude tight; codex loose`; a word such as "is" between a route and its state usually does no harm. When the PM records exactly those whole-route pools and nothing else, such a line is normally recorded as written with no extra block. A block can still appear when a word in your line is also a route id or a model or maker name on your host; the block only reports what was recorded and never changes it. The reply always carries a block when the PM records a maker or model scope, clears a scope or notes a name the skill cannot match, and when the route ids and state words in your `quota:` lines, read together (a word that is a route id on your host counts as a route), do not pair up exactly with what was recorded, as in `quota: claude tight, maybe out`. The block quotes your line, lists every scope recorded or cleared and any unmatched name, and confirms that nothing else changed. Other wording, such as a model or maker name mentioned in passing, may or may not produce the block, depending on the exact words. The plain pair form is the clearest way to set whole routes, and `<maker> on <route>` or `<model> on <route>` always shows the block for a narrower scope.

Pools are per route. If one subscription bills two routes, or your quota differs by effort level, the skill cannot record that as one pool: it tells you and asks how to proceed, rather than splitting it into separate route pools or ignoring the effort.

Example: the host serves Claude models through two routes, `claude` and `devin`.

```text
quota: claude tight; devin loose
```

The `claude` route's pool is tight and the `devin` route's is loose. A Claude model offered on both routes is served through `devin`, because the looser pool wins between two placements of one model; `claude tight` does not touch Claude models on `devin`. Later:

```text
quota: Anthropic on devin tight
```

Now that maker's models on `devin` are tight too, while other makers' models on `devin` stay loose. This works only if the host or you state that maker for those models; otherwise the name is unmatched. Either way the reply shows the scope block, because the PM records a maker scope or an unmatched name.

## When a quota runs out mid-session

On a quota rejection, the skill acts by itself:

1. It marks the narrowest pool the rejection clearly implies as `out` for this session: the rejected model or its maker on that route when the message shows other models there still work, otherwise the whole route, and then it tells you no narrower pool was identified.
2. It re-dispatches at most once, at once, and only when the skill chose the route: the same model at exactly the same effort, on another route whose pool you stated `loose` or `normal`. It never moves to an unstated pool, never changes a route you chose, and never moves this session.
3. Otherwise the build is held (`HOLD`), a review that was ready goes to the manual relay (`AWAITING_RELAY`), and a review not yet ready is held, each with any generated proposals. A proposal is never dispatched without your choice, and a relayed review is not retried by refresh or resume.

Update both skills together. Status-only requests inspect existing records without running the resolver, writing turn markers or changing what disclosures are due. Continue with a working resume to restore staffing. Older versions can request writes even during status. If versions differ, align them before relying on read-only behavior. To roll back, install both skills from the last verified tag in a clean location and select that pair. Keep the latest project tracker, staffing chain and evidence intact.

Working resume clears the session-only `out` marks and the re-dispatch count; what you stated yourself, including a pool you called `out`, stays. To restore a pool sooner, for example after your quota resets, state it again, such as `quota: codex normal`. A statement covering the rejected scope clears its `out` mark: a whole-route statement clears every such mark on that route, and a maker or model statement clears only marks inside it. Merely withdrawing an earlier statement clears no mark.

## Reading what the skill reports

| Status | What it means for you |
| --- | --- |
| `OK` | A binding is chosen; it is dispatched only after the skill's validation passes. |
| `ASK_USER` | Your judgment is needed: a name is unknown or ambiguous, choices conflict, or the host's list is incomplete. |
| `HOLD` | This role is blocked. Generated proposals are listed when any exist; the list can be empty. Only this role waits. |
| `AWAITING_RELAY` | A ready review cannot be dispatched; you get a copy-ready packet for a separate QA session. |
| `PENDING_EXECUTOR` | The reviewer is not evaluated yet because the build has no `OK` executor. |
| `PARTIAL` | The decision as a whole: some roles are `OK`, others are not. |

The reply also carries generated lines, copied unchanged:

- **Objection lines.** When the PM judged a cheaper candidate unfit for the work, or its channel unsuitable, a line names it with its price, its pool and the reason. The reason is about capability or context; pool or quota is never accepted, and a `FLAG` marks a skipped cheaper candidate whose pool was `tight` or `out`.
- **Session line.** When automatic selection keeps the build in this session on a `tight` or `out` pool, a line gives the reason and flags the pool. A session you explicitly chose needs no such reason line.
- **Scope block** for a `quota:` line the PM interpreted, as described above.
- **Reviewer independence.** When a maker is unstated, or both share a stated maker and their models are not confirmed to differ, one line names that limit.

When a `tight` pool was used, the skill says why: price and adequacy come before pool state. Every binding and its reason are kept in the staffing decision files; the decision reference and these generated lines must appear in the tracker or the reply, and the dispatch and required disclosure blocks are copied into the tracker.

## Recipes

Each recipe is a line or two added to your prompt, as in the first one.

One provider is tight, the others loose; `claude` ranks last among equals but is still used when cheapest:

```text
Use the milestone-flow skill with qa=subagent. Continue the authorized work.
quota: claude tight; codex loose; devin loose
```

Only one provider is available; the reviewer may then be the same model in a fresh context, and the independence line records that limit:

```text
constraint: only the claude route
```

Pin the reviewer for every task; the build is not held if it cannot be served:

```text
staffing: reviewer with devin swe-2.1 high
```

Never use one maker; models with no stated maker are excluded too, so state their makers to keep them:

```text
constraint: never use models made by <maker>
```

A route is out for today. This persists across sessions until you change it:

```text
quota: codex out
```

The quota came back:

```text
quota: codex normal
```

Change your mind; the staffing list is rewritten with only the build choice, and every constraint is withdrawn:

```text
staffing: drop the reviewer choice; keep build with claude opus 5.5 high
constraint: none
```

## Troubleshooting

- **The host does not offer the model I named.** You get `ASK_USER` when no exact match exists or the name is ambiguous, or `HOLD` when the model is listed but unavailable, excluded, `out` or lacks your effort. Generated proposals are listed when any exist; the list can be empty when no candidate can serve the exact choice. Pick one or name another; nothing is swapped for you.
- **A name I used was not recognised.** It is recorded as unmatched and reported once. Use the exact spelling from the capability list the skill generates for this host. Spelling a model exactly as your host shows it works even when that spelling contains characters such as `/` or `:` — the manifest carries it as a `host_id` beside the binding-safe id the tracker uses.
- **Python 3 is missing.** The skill says that pool-aware resolution and validation are missing instead of claiming them, then uses the basic staffing rules in `milestone-flow`, and records the limit.
- **I want a reviewer from another maker, but makers are unknown on my host.** State them, such as `<model> is made by <maker>`. The skill records stated makers and then prefers another maker's model as reviewer. Until then, the reviewer-independence line explains the limit.
