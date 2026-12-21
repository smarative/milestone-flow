# Milestone Flow

**"Done" is a claim. Milestone Flow makes your agent back it up.**

Coding agents lose the thread between sessions, review their own work, and report success on a version that has since changed. Milestone Flow is an agent skill for long projects that keeps three things straight:

- **Where the work stands.** One tracker in your project survives a lost context or a new session.
- **What was checked.** Every review is tied to the exact revision it covered. Change the work, and only the affected acceptance reopens.
- **Who accepted it.** "Done" and "accepted" are separate. Risky work needs a reviewer with fresh context who did not build it.

It works for code, design, research and writing. It is plain Markdown, with nothing to run.

## Install

```sh
npx skills@latest add smarative/milestone-flow --skill milestone-flow
```

Add `-g` to install it for all your projects. If an agent runs the command for you — or your project spans Claude Code and `.agents/skills` hosts — name your hosts with `-a` (for example `-a antigravity -a claude-code -a codex`) so every host gets linked.

For **Claude.ai, Claude Desktop and ChatGPT**, download `milestone-flow.zip` from [Releases](https://github.com/smarative/milestone-flow/releases/latest) and upload it in your app's Skills settings. See [Host setup and troubleshooting](docs/hosts.md) for T3 Code, remote sessions, Gemini CLI and reload commands.

## Quickstart

Describe the outcome, not the roles (or invoke `/milestone-flow`, `$milestone-flow` in Codex, `@milestone-flow` in ChatGPT):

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

## How authorization works

Once work is approved, the tracker — not the latest message — is the record of what is authorized. Approved work continues across turns: naming one task puts it first but withdraws nothing else. Say "wait" or "only X" when you mean it; that is an explicit pause for the rest. Role titles, passing tests and running the skill itself grant no permissions — commits, pushes, deploys and anything destructive still follow your explicit yes.

## Changing sessions

Before you leave:

```text
Use milestone-flow: handoff
```

The agent saves a checkpoint, gives you a filled-in opening prompt, and stops. Paste that prompt into the new session, or write:

```text
Use milestone-flow: resume from docs/TRACKER.md
```

Handoff only persists — it commits, pushes or deploys nothing by itself. The new session compares the saved state with the actual files before it continues, and reality wins: a reviewer in flight may come back as *unknown*, not failed, and your edits since the checkpoint are preserved.

## Keeping the tracker short

On a long project, finished work piles up in the tracker. When it gets too long to read in one go, the agent offers to archive it. You can also ask:

```text
Use milestone-flow: archive the tracker
```

It saves a complete copy next to the tracker, then shortens the original to open work, decisions in force, and one line per finished item. Nothing is deleted, and undoing is copying the archive back. The first archive in a project needs your yes; after that it runs under that approval. Evidence files are stricter: packing or removing them always needs your explicit approval for each exact batch — there is no standing permission, and nothing anywhere is deleted automatically.

## Choosing how reviews run

| Mode | What happens |
| --- | --- |
| `qa=subagent` | The agent starts a fresh reviewer. If it cannot, you get a ready-to-paste review brief. |
| `qa=relay` (default) | You paste the brief into a separate session and bring back the result. |

If you never want the paste-it-yourself brief, add `no fallback` to `qa=subagent`. The agent then stops and asks when it cannot start a reviewer.

The mode only changes how a required review is delivered. It never decides whether one is needed.

Independent means fresh context that took no part in building the revision — a different model alone does not prove it, and the session that built the work can never supply it. A reviewer's PASS is input, not acceptance: work is accepted only when the criteria close with evidence. And gates move one way — once independent review is agreed, a deadline or a missing reviewer never downgrades it.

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

What you say in a message always wins over these settings. If you edit them mid-project, a resumed session keeps the values its checkpoint recorded, tells you the difference once, and applies the change only when you ask.

## Optional: quota-aware staffing (beta)

If you juggle several providers and quotas, the `milestone-staffing` add-on ranks the available models, records each choice, and can retry once on another route after a quota rejection. It needs Python 3.

```sh
npx skills@latest add smarative/milestone-flow --skill milestone-staffing
```

See [Steering models and quota](docs/staffing.md). Most people should start without it.

## Before you rely on it

Milestone Flow adds process, so it is a poor fit for quick, throwaway edits. It guides the agent but cannot force it. Read the [known limits](docs/limits.md).

## Development

```sh
python3 -m unittest discover -s tests
```

The tests cover the staffing resolver, skill frontmatter and cross-host `.zip` packaging (`python3 scripts/package_skills.py`). The core skill is instructions only: when you change it, try the change in a fresh session and describe what you saw.

[Changelog](CHANGELOG.md) · [MIT License](LICENSE)
