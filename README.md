# Milestone Flow

**"Done" is a claim. Milestone Flow makes your agent back it up.**

Coding agents lose the thread between sessions, review their own work, and report success on a version that has since changed. Milestone Flow is an agent skill for long projects that keeps three things straight:

- **Where the work stands.** One tracker in your project survives a lost context or a new session.
- **What was checked.** Every review is tied to the exact revision it covered. Change the work, and only the affected acceptance reopens.
- **Who accepted it.** "Done" and "accepted" are separate. Risky work needs a reviewer with fresh context who did not build it.

It works for code, design, research and writing. It is plain Markdown, with nothing to run.

## Install

```sh
npx skills add smarative/milestone-flow --skill milestone-flow
```

Add `-g` to install it for all your projects.

## Quickstart

Describe the outcome, not the roles:

```text
Use the milestone-flow skill with qa=subagent.
Add CSV export to the orders page. Do not change the API.
```

The agent then works as a project manager that switches roles as needed:

1. Finds your existing tracker and specs, or creates one small tracker.
2. Decides up front whether the task needs an independent review, and why.
3. Builds and checks the work.
4. Sends the exact revision to a fresh reviewer when one is required.
5. Accepts it, or lists what must change, then moves to the next approved task.

Small, low-risk changes only need a self-check. Commits, pushes and deployments still need your permission.

## Changing sessions

Before you leave:

```text
Use milestone-flow: handoff
```

The agent saves a checkpoint, gives you a filled-in opening prompt, and stops. Paste that prompt into the new session, or write:

```text
Use milestone-flow: resume from docs/TRACKER.md
```

The new session compares the saved state with the actual files before it continues.

## Keeping the tracker short

On a long project, finished work piles up in the tracker. When it gets too long to read in one go, the agent offers to archive it. You can also ask:

```text
Use milestone-flow: archive the tracker
```

It saves a complete copy next to the tracker, then shortens the original to open work, decisions in force, and one line per finished item. Nothing is deleted.

## Choosing how reviews run

| Mode | What happens |
| --- | --- |
| `qa=subagent` | The agent starts a fresh reviewer. If it cannot, you get a ready-to-paste review brief. |
| `qa=relay` (default) | You paste the brief into a separate session and bring back the result. |

If you never want the paste-it-yourself brief, add `no fallback` to `qa=subagent`. The agent then stops and asks when it cannot start a reviewer.

The mode only changes how a required review is delivered. It never decides whether one is needed.

## Choosing models

By default the agent picks the cheapest model it judges adequate. To fix your own choices, use lanes:

```text
lanes: build→<model>:<effort> | check→<model>:<effort> | scout→<model>:<effort>
```

`build` does the work, `check` reviews it, and `scout` gathers read-only context. If your host cannot serve a lane, the agent tells you instead of swapping it.

## Project settings

To avoid repeating yourself, add this to the project's agent-instruction files at the project root — `AGENTS.md` is the cross-agent convention, host-native ones such as `CLAUDE.md` work too. Every line is optional:

```text
## Milestone Flow
tracker: docs/TRACKER.md
evidence: .milestone-flow/evidence/
qa: subagent
lanes: build→<model>:<effort> | check→<model>:<effort>
```

What you say in a message always wins over these settings.

## Optional: quota-aware staffing (beta)

If you juggle several providers and quotas, the `milestone-staffing` add-on ranks the available models, records each choice, and can retry once on another route after a quota rejection. It needs Python 3.

```sh
npx skills add smarative/milestone-flow --skill milestone-staffing
```

See [Steering models and quota](docs/staffing.md). Most people should start without it.

## Before you rely on it

Milestone Flow adds process, so it is a poor fit for quick, throwaway edits. It guides the agent but cannot force it. Read the [known limits](docs/limits.md).

## Development

```sh
python3 -m unittest discover -s tests
```

The tests cover the staffing resolver. The core skill is instructions only: when you change it, try the change in a fresh session and describe what you saw.

[Changelog](CHANGELOG.md) · [MIT License](LICENSE)
