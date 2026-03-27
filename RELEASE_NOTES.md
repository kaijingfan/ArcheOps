# Release Notes

## 2026-03-27 — Skill Baseline Hardening and Maturity Closure

This release turns ArcheOps from a partially structured skill repository into a consistently validated, installation-ready, maturity-governed asset library.

## Highlights

### 1. Repository delivery workflow is now complete

Added or strengthened the repository-level delivery path:

- installation guide: [`INSTALL.md`](./INSTALL.md)
- local installation script: `scripts/install_local_skills.py`
- repository validator: `scripts/validate_skills.py`
- manifest-based maturity tracking: `claude/skills/manifest.yaml`
- pre-commit integration for structure validation

Result:

- local installation is documented and scriptable
- repository structure is automatically validated
- maturity metadata is no longer informal

### 2. All five core skills are now `mature`

Current state:

| Skill | Status |
|------|--------|
| `sop-build` | `mature` |
| `sop-test` | `mature` |
| `sop-monitor` | `mature` |
| `sop-deploy` | `mature` |
| `sop-docs` | `mature` |

This was achieved by filling the three previously weaker skills:

- `sop-monitor`
  - added async job and AI/science conditional modules
  - added 3 worked examples
- `sop-deploy`
  - added 4 conditional modules
  - added 2 worked examples
- `sop-docs`
  - added 2 conditional modules
  - added 3 worked examples

### 3. Maturity is now governed by explicit policy

Added:

- [`MATURITY_RUBRIC.md`](./MATURITY_RUBRIC.md)

The rubric now defines:

- what `draft` means
- what `mature` means
- minimum example coverage
- minimum scenario-module coverage
- required `SKILL.md` sections
- upgrade and downgrade rules

### 4. Validation rules are stricter and more meaningful

`scripts/validate_skills.py` now verifies:

- manifest and local skill directory alignment
- required files
- relative markdown link validity
- maturity banner alignment
- required `SKILL.md` sections
- `mature` skills have at least 2 examples
- `mature` skills have at least 1 `conditional-*` or `stack-*` module

## Why This Matters

Before this release:

- some skills were structurally present but not deep enough to be trusted as mature references
- maturity labels were partly judgment-based
- repository validation did not enforce enough of the real delivery contract

After this release:

- skill maturity is explicit, reviewable, and enforceable
- all core skills are rich enough to be used as production-oriented guidance
- installation, validation, and documentation entry points are coherent

## Recommended Post-Release Use

For maintainers:

1. run `python3 scripts/validate_skills.py` after structural changes
2. use [`MATURITY_RUBRIC.md`](./MATURITY_RUBRIC.md) before changing any maturity label
3. keep `README.md`, `manifest.yaml`, and `SKILL.md` in sync when updating a skill

For consumers:

1. install with `python3 scripts/install_local_skills.py`
2. consult [`README.md`](./README.md) for the skill index
3. consult [`MATURITY_RUBRIC.md`](./MATURITY_RUBRIC.md) if you need to understand maturity expectations
