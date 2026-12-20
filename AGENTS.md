# Working on this repository

This repository is the only place to edit the skills. Installed copies (`~/.agents/skills/milestone-flow`, `~/.agents/skills/milestone-staffing`, and the per-host directories installers link) are artifacts: never edit them directly, because untracked edits there are lost on the next install and cannot be reviewed. Edit here, run the tests, then install or sync.

## Layout

- `skills/milestone-flow/` — the core skill, installed verbatim
- `skills/milestone-staffing/` — the staffing add-on, installed verbatim
- `tests/` — the resolver test suite and fixtures
- `docs/` — user-facing guides

## Verify

```sh
python3 tests/test_staffing.py
```

Full resolver suite, about 15 seconds, standard library only. It must pass before any commit.

## Release checklist

The `Skill revision` lines in both skills' SKILL.md files, the CHANGELOG section, and the git tag are one logical version: move them together. Tag as `v<revision>`.
