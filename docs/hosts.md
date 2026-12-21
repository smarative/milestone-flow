# Host setup and troubleshooting

Milestone Flow uses the standard `SKILL.md` package format. Most recognition problems come from *where* a host looks for skills, how `npx skills` picks targets when run inside an agent, or how a client reloads its slash-command list.

## CLI and IDE agents (`npx skills@latest`)

Run the installer from a normal terminal with `@latest`:

```sh
npx skills@latest add smarative/milestone-flow --skill milestone-flow
```

Add `-g` to install across all projects on your machine. Two installer behaviors matter across hosts:

1. **Always include `@latest`.** Older cached versions of `npx skills` (before `1.12.1`) write global skills only to `~/.agents/skills/` and skip linking `~/.gemini/config/skills/` for Antigravity.
2. **Pass `-a` when an agent runs the command for you.** When `npx skills` runs inside an agent terminal (Antigravity, Claude Code, Codex, Cursor or Devin), it auto-detects that single host and skips linking every other host on your machine. Name your hosts explicitly when installing from inside an agent or setting up a multi-agent repository:

   ```sh
   npx skills@latest add smarative/milestone-flow --skill milestone-flow -a antigravity -a claude-code -a codex
   ```

## Web, desktop and remote uploads (`.zip`)

Cloud and desktop apps that do not read local dotfiles accept a zipped skill folder with `<skill-name>/SKILL.md` at the archive root. Download `milestone-flow.zip` from [GitHub Releases](https://github.com/smarative/milestone-flow/releases/latest) (or build it from a clone with `python3 scripts/package_skills.py`):

- **Claude.ai and Claude Desktop:** open **Settings → Capabilities → Skills** and upload `milestone-flow.zip`.
- **ChatGPT and the OpenAI API:** upload `milestone-flow.zip` in the Skills picker (`$` or Skills settings), or attach it to an API container environment.
- **Antigravity Web / Remote:** local `~/.agents/skills/` folders are not mounted in remote sessions. Commit `.agents/skills/milestone-flow` to the repository, or upload `milestone-flow.zip` under **Customizations → Skills**.

The optional `milestone-staffing` add-on runs a local Python 3 script, so install it only in environments with shell and Python 3 access.

## Where each host looks and how to invoke

Plain-language activation (`Use the milestone-flow skill...`) works in every host, even when a client hides slash commands. Explicit handles work too:

| Host | Project path | Global path | Explicit handle / reload |
| --- | --- | --- | --- |
| **Antigravity** (App, CLI, IDE) | `.agents/skills/` (or `.agents/skills.json`) | `~/.gemini/config/skills/`, `~/.agents/skills/` | `/milestone-flow` · reload CLI with `/skills reload` (not `/skills list`) |
| **Antigravity in T3 Code** | `.agents/skills/` (or `.agents/skills.json`) | `~/.gemini/config/skills/` only | `/milestone-flow` · reload T3 Code with `/reload-skills` or a new thread |
| **Claude Code** | `.claude/skills/` | `~/.claude/skills/` | `/milestone-flow` · start a new session after linking |
| **Claude.ai / Claude Desktop** | — | Upload `milestone-flow.zip` | Name `milestone-flow` in your prompt |
| **OpenAI Codex** (CLI, IDE, App) | `.agents/skills/` | `~/.agents/skills/` (legacy: `$CODEX_HOME/skills`) | `$milestone-flow` (or `/skills`) |
| **ChatGPT** (Web, Desktop, API) | `.agents/skills/` (Desktop) | Upload `milestone-flow.zip` or `~/.agents/skills/` | `@milestone-flow` or name `milestone-flow` |
| **Gemini CLI** | `.agents/skills/` (`v0.28.0+`), `.gemini/skills/` (older) | `~/.agents/skills/` (`v0.28.0+`), `~/.gemini/skills/` (older) | `/milestone-flow` · upgrade to `v0.28.0+` or link `~/.gemini/skills/` |
| **Cursor / GitHub Copilot** | `.agents/skills/` | `~/.agents/skills/` | `/milestone-flow` or name `milestone-flow` |
| **Windsurf / Devin** | `.windsurf/skills/` · `.devin/skills/` | `~/.codeium/windsurf/skills/` · `~/.config/devin/skills/` | Pass `-a windsurf` or `-a devin` when installing |

## Common pitfalls

- **Missing from `/` in T3 Code (or isolated `--gemini-dir` Antigravity profiles).** T3 Code launches Antigravity with an isolated profile whose `config/skills.json` reads `~/.gemini/config/skills/`, not `~/.agents/skills/`. Re-run `npx skills@latest add smarative/milestone-flow --skill milestone-flow -g -a antigravity`, or link the existing folder directly:

  ```sh
  mkdir -p ~/.gemini/config/skills
  ln -s ../../../.agents/skills/milestone-flow ~/.gemini/config/skills/milestone-flow
  ```

  On Windows PowerShell:

  ```powershell
  New-Item -ItemType Directory -Force "$HOME\.gemini\config\skills" | Out-Null
  New-Item -ItemType Junction -Path "$HOME\.gemini\config\skills\milestone-flow" -Target "$HOME\.agents\skills\milestone-flow"
  ```

  Then run `/reload-skills` in T3 Code (typing `/skills reload` inside T3 Code sends a chat message instead of reloading the client) or open a new thread.

- **Missing in Claude Code on a project that already has `.agents/skills/`.** Claude Code reads `.claude/skills/`, not `.agents/skills/`. Run `npx skills@latest add smarative/milestone-flow --skill milestone-flow -a claude-code` at the repository root and commit `.claude/skills/milestone-flow` alongside `.agents/skills/milestone-flow`.

- **Installed, listed in `/skills`, but does not auto-trigger.** Antigravity shares a 20,000-token customization budget across user skills, custom subagents, workflows and MCP tools, evicting the largest descriptions first to name-only entries when exceeded; Codex CLI also drops skill descriptions once global installs exceed its budget. Invoke `/milestone-flow` (`$milestone-flow` in Codex) or name `milestone-flow` explicitly, and keep `~/.gemini/config/skills/` limited to skills you actively use rather than mirroring hundreds of global skills. Also avoid linking the same skill into both `~/.agents/skills/` and legacy `~/.codex/skills/` on current Codex builds.

- **Working on a clone of this repository.** This repository keeps its source packages in `skills/` and registers them in `.agents/skills.json`, so Antigravity discovers them automatically when you open or attach the repository.
