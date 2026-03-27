# Install ArcheOps Skills

This repository ships reusable AI skills under `claude/skills/`.

## What This Repo Is

ArcheOps is a **skill/documentation repository**, not a runnable web service. It does not provide an API server, database, or deployable application runtime.

## Install Into Codex

Install all local skills into `~/.codex/skills`:

```bash
python3 scripts/install_local_skills.py
```

Install only selected skills:

```bash
python3 scripts/install_local_skills.py sop-build sop-test
```

Overwrite an existing installed skill:

```bash
python3 scripts/install_local_skills.py sop-build --force
```

Install into a custom destination:

```bash
python3 scripts/install_local_skills.py --dest /path/to/skills
```

## Validate The Repo

Run the repository validator before publishing changes:

```bash
python3 scripts/validate_skills.py
```

If you use pre-commit locally, install hooks once:

```bash
pre-commit install
```

Then run the full local gate before publishing larger edits:

```bash
pre-commit run --all-files
python3 scripts/validate_skills.py
```

This checks:

1. manifest and skill directory consistency
2. required files for each skill
3. relative Markdown links outside fenced code blocks
4. whether each `SKILL.md` banner matches manifest maturity
5. whether each `SKILL.md` contains the required core sections
6. whether mature skills include at least 2 examples
7. whether mature skills include at least 1 scenario module (`conditional-*` or `stack-*`)

## Installed Skills

The current repository manifest lives in:

`claude/skills/manifest.yaml`

It records each skill's maturity:

- `mature`: ready for real use
- `draft`: useful, but still incomplete

The upgrade criteria for these labels are documented in:

`MATURITY_RUBRIC.md`

## Restart Requirement

After installing or updating a skill, restart Codex so the new skill definitions are loaded.
