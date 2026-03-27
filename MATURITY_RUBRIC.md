# Skill Maturity Rubric

This document defines how ArcheOps classifies skill maturity. The goal is to make maturity upgrades repeatable and reviewable, rather than based on intuition.

## Why This Exists

`draft` and `mature` are not cosmetic labels. They communicate whether a skill is only structurally usable, or whether it is complete enough to recommend as a production-oriented reference.

This rubric is the source of truth for maturity decisions. When `SKILL.md`, `manifest.yaml`, and this file conflict, update the repository so they converge before publishing.

## Level Definitions

### `draft`

Use `draft` when a skill is already usable, but still missing coverage depth in one or more important dimensions.

A `draft` skill must have:

- `SKILL.md`
- `references/audit-checklist.md`
- `references/build-tips.md`
- a manifest entry in `claude/skills/manifest.yaml`
- a maturity banner in `SKILL.md`
- passing repository validation

A `draft` skill may still be missing:

- enough examples to cover common usage patterns
- condition modules for important stack/scenario branches
- enough content density to be a stable production reference

### `mature`

Use `mature` when a skill is production-oriented, internally consistent, and rich enough to be reused without requiring the user to invent key missing pieces.

A `mature` skill must satisfy all `draft` requirements, plus:

1. **Complete core guidance**
   - `audit-checklist.md` is not a stub and clearly covers P0 / P1 / P2 or an equivalent priority structure
   - `build-tips.md` contains practical implementation guidance, not only principles

2. **Branch coverage**
   - at least one scenario module exists:
     - `references/conditional-*.md`, or
     - `references/stack-*.md`

3. **Worked examples**
   - at least **2** example files exist under `references/examples/`
   - examples describe realistic before/after decisions, not only abstract advice

4. **Consistent skill contract**
   - `SKILL.md` includes these sections:
     - `Overview`
     - `Workflow`
     - `Audit`
     - `Build Tips`
     - `Output Requirements`

5. **Repository alignment**
   - maturity banner matches `manifest.yaml`
   - links resolve
   - repository validation passes

## Upgrade Checklist

Before changing a skill from `draft` to `mature`, verify:

- [ ] examples >= 2
- [ ] scenario modules >= 1
- [ ] `SKILL.md` sections are complete
- [ ] `audit-checklist.md` and `build-tips.md` are no longer skeletal
- [ ] `manifest.yaml`, `README.md`, and `SKILL.md` all describe the same maturity
- [ ] `python3 scripts/validate_skills.py` passes

## Downgrade Rule

If a `mature` skill loses required examples, required scenario coverage, or validation alignment, it should be downgraded back to `draft` until repaired.

## Current Interpretation Notes

- Example count alone is not enough for `mature`, but it is a minimum gate.
- A long file is not automatically mature; usefulness and structure matter more than raw length.
- The rubric is intentionally conservative. A smaller number of trustworthy `mature` skills is better than inflating maturity labels.
