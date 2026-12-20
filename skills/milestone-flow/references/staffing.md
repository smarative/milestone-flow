# Staffing

Use this to choose who executes a role or review: this session or a delegate, and its model and effort. It never changes review requirements, reviewer eligibility, scope or permissions; the [protocol](protocol.md) decides those.

## Choose the method

If the `milestone-staffing` skill is installed, load it by name before the first binding and follow it for every choice, encoding lanes as user staffing choices. The rest of this file then applies only where that skill sends you back here.

If it is not installed, use this file. Do not look for a resolver or claim that one ran. When the user gives `constraint:` or `quota:` lines, apply them by judgment: a constraint is a hard limit, `out` blocks a quota, and other quota states only break ties between adequate choices. Say once that pool-aware staffing needs `milestone-staffing`. If a constraint names something this host does not show, say so; when one of its options might be what the user means, ask before using that option, otherwise continue.

`lanes:`, `constraint:`, `staffing:` and `quota:` lines may come from the project settings — the config files or the instruction-file layer's settings blocks — under the precedence in SKILL.md's [Project settings](../SKILL.md#project-settings). Treat them as user lines of the same kind: encode or apply them the same way. Record which file a line came from in plain words on a separate tracker line. With `milestone-staffing`, keep exact quotes inside `append_user_lines`; a config line's text otherwise belongs in tracker or reply only in plain words — apart from lanes, which are still recorded on their own `lanes:` line. That prose is scanned, and only the exact `lanes:` form is exempt there from the channel-less binding scan.

## Detect host capability

Before the first dispatch, list the delegation tools, models and effort values this host actually offers, using their exact spellings. Record them in the checkpoint. Detect again on another host, after a dispatch error, or when the user reports a change. Never invent a name or assume a saved one still works.

## Lanes

A lane binds one kind of work to the user's chosen model and effort:

```text
lanes: build→<model>:<effort> | check→<model>:<effort> | scout→<model>:<effort>
```

- `build` executes production roles, however small the edit, `check` performs independent review, and `scout` gathers read-only context. Other lane names are valid when their meaning is clear.
- A lane is the user's choice, whether stated in the message or supplied by the project settings under Project settings precedence. Use its model and effort exactly; never lower, approximate or swap them.
- Record lanes in the tracker in the `lanes:` form above.
- Lanes are not a roster. PM still picks the roles the task needs, and an unused lane stays unused.
- A `check` lane never makes a review required, and never replaces the eligibility rules.
- A one-task choice in the user's message overrides the lane for that task only — under `milestone-staffing` the overlap asks rather than guessing, so offer the task-specific choice first. If a `build` lane makes a very small edit costly to delegate, you may offer to do it in this session; do not assume it.

## Choose without a lane

1. Keep small, bounded work in this session. Delegate when the work needs fresh context, isolation, or another capability.
2. Choose the cheapest option that is adequate for the work: an inexpensive model for a complete, mechanical brief; a mid-range model for multi-file or judgment work; the strongest for architecture, security-sensitive or ambiguous work.
3. Name the model and effort explicitly when the dispatch tool accepts them; an omitted value may silently inherit this session's. If the host reserves effort for the user's explicit request and no lane or message gives one, leave it unset and record that.
4. Record the choice and its reason in the role card.

After two failures on one criterion, raise either effort or model one step for the next attempt, not both.

## Unavailable choice

If this host cannot serve a lane or a user's choice, do not substitute silently. Report it as soon as you know, offer the nearest options the host does serve, and hold only that role. Other ready work continues. A choice for a reviewer never holds a build that has not happened yet. If the review is already due, follow the [QA dispatch lifecycle](protocol.md#qa-mode-and-dispatch-lifecycle) at once: give the relay packet, unless a no-fallback rule is recorded, and list the reviewers this host can launch. The user naming one of them resumes subagent delivery with that choice.

## Quota rejection

Record the exact message and treat the rejected choice as unavailable for this session. Do not retry it or switch models automatically. A ready review goes straight to the [QA dispatch lifecycle](protocol.md#qa-mode-and-dispatch-lifecycle), which relays it or, under a no-fallback rule, holds it. A rejected build is held, with the options the host still serves. A user's statement that the quota is back makes the choice available again.

## Reviewer independence

Prefer a model from a different maker than the executor's, then a different model from the same maker, then the same model in fresh context. A maker is the company that made the model, not the tool or route serving it; never infer it from a name when the host or user has not stated it. Different effort alone is not a different model. When executor and reviewer share a model or maker, or either is unknown, record that limit with the review.
