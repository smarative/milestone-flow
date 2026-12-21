# Working on this repository

This repository is the only place to edit the skills. Installed copies (`~/.agents/skills/milestone-flow`, `~/.agents/skills/milestone-staffing`, and the per-host directories installers link) are artifacts: never edit them directly, because untracked edits there are lost on the next install and cannot be reviewed. Edit here, run the tests, then install or sync.

## Layout

- `skills/milestone-flow/` — the core skill, installed verbatim
- `skills/milestone-staffing/` — the staffing add-on, installed verbatim
- `.agents/skills.json` — discovery manifest so Antigravity loads `skills/` when opening or attaching this repo
- `scripts/package_skills.py` — builds clean `<skill>.zip` bundles for Claude.ai, Claude Desktop, ChatGPT and remote uploads
- `tests/` — the resolver and cross-host portability test suites and fixtures
- `docs/` — user-facing guides

## Verify

```sh
python3 -m unittest discover -s tests
```

Full resolver and portability suite, about 15 seconds, standard library only. It must pass before any commit.

## Release checklist

The `Skill revision` lines in both skills' SKILL.md files, the CHANGELOG section, and the git tag are one logical version: move them together. Tag as `v<revision>` (pushing a `v*` tag attaches `milestone-flow.zip` and `milestone-staffing.zip` to the GitHub Release).
