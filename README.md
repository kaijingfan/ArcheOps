# ArcheOps

Production-oriented AI skills for auditing and building web service engineering baselines.

> Repository type: this is a **skill/documentation asset repository**, not a runnable web service.

## Why ArcheOps

ArcheOps packages practical engineering SOPs as reusable AI skills. It is built for teams that can already ship something that works, but want clearer standards for making services safer, more testable, easier to operate, and easier to hand off.

Each skill supports two working modes:

- `audit`: inspect an existing project and return prioritized findings
- `build tips`: provide a concrete implementation path, with patterns and examples

## What You Get

- engineering baseline guidance for production-oriented web services
- structured checklists with `P0 / P1 / P2` prioritization
- scenario-specific modules for conditional concerns such as monitoring, deployment, and docs
- real examples grounded in actual project refactoring patterns
- installable local skills plus repository-level validation tooling

## Skill Suite

| Skill | Focus | Status |
|------|-------|--------|
| `sop-build` | service design, configuration, APIs, persistence, error handling, operational readiness | `mature` |
| `sop-test` | test strategy, fixtures, mocks, CI gates, integration and E2E quality | `mature` |
| `sop-monitor` | logs, metrics, traces, alerts, dashboards, SLO thinking, incident readiness | `mature` |
| `sop-deploy` | CI/CD, rollout safety, migrations, ingress, shared storage, release workflows | `mature` |
| `sop-docs` | README quality, onboarding, architecture docs, runbooks, collaboration docs | `mature` |

## Quick Start

Install all skills into Codex:

```bash
python3 scripts/install_local_skills.py
```

Install specific skills only:

```bash
python3 scripts/install_local_skills.py sop-build sop-test
```

Validate repository integrity:

```bash
python3 scripts/validate_skills.py
```

Enable local commit gates:

```bash
pre-commit install
pre-commit run --all-files
```

## Repository Layout

```text
claude/skills/
├── sop-build/
├── sop-test/
├── sop-monitor/
├── sop-deploy/
└── sop-docs/
```

Each skill follows the same structure:

```text
skill-name/
├── SKILL.md
└── references/
    ├── audit-checklist.md
    ├── build-tips.md
    ├── stack-*.md
    ├── conditional-*.md
    └── examples/
```

## Highlights

### `sop-build`

- `P0 / P1 / P2` layering for launch blockers, baseline engineering, and maturity improvements
- scenario modules for K8s, Redis, SSE, and concurrency-sensitive systems
- `14` real-world examples covering refactors such as module boundaries, storage design, config hygiene, shutdown handling, and concurrency safety

### `sop-test`

- test baseline guidance for unit, integration, API, and E2E quality
- practical patterns for `pytest`, `Vitest`, and `Playwright`
- `9` real-world examples covering fixtures, SSE, state machines, concurrency, and environment isolation

### `sop-monitor`

- observability guidance spanning logs, metrics, traces, alerts, dashboards, and runbooks
- conditional modules for async job systems and AI/science workloads
- `3` examples for symptom-first alerting, queue backlog response, and GPU pipeline visibility

### `sop-deploy`

- deployment guidance for CI/CD flow, migration safety, ingress, cron jobs, and shared storage
- scenario modules for rollout-sensitive infrastructure choices
- `2` examples focused on deploy script safety and migration-aware rollout sequencing

### `sop-docs`

- documentation guidance for README quality, docs structure, onboarding, API docs, and cross-team collaboration
- conditional modules for API-heavy projects and cross-team environments
- `3` examples for markdown lint setup, README bootstrap, and slimming overloaded `CLAUDE.md`

## Maturity Model

| Skill | Maturity | Notes |
|------|----------|-------|
| `sop-build` | mature | Content-complete, with conditional modules and examples |
| `sop-test` | mature | Content-complete, with conditional modules and examples |
| `sop-monitor` | mature | Content-complete, with conditional modules and examples |
| `sop-deploy` | mature | Content-complete, with conditional modules and examples |
| `sop-docs` | mature | Content-complete, with conditional modules and examples |

See [MATURITY_RUBRIC.md](./MATURITY_RUBRIC.md) for the upgrade criteria behind `draft` and `mature`.

## Supporting Docs

- [INSTALL.md](./INSTALL.md): installation, validation, and local workflow
- [MATURITY_RUBRIC.md](./MATURITY_RUBRIC.md): maturity rules and promotion criteria
- [RELEASE_NOTES.md](./RELEASE_NOTES.md): summary of the current baseline release
- [FINAL_AUDIT.md](./FINAL_AUDIT.md): final repository audit and handoff conclusion
- [TEAM_SUMMARY.md](./TEAM_SUMMARY.md): concise team-facing summary
- [PROGRESS.md](./PROGRESS.md): change log for the repository hardening work

## Intended Audience

ArcheOps is especially useful for:

- small teams moving from prototype to production
- AI-for-science teams with limited service engineering experience
- maintainers who need a reusable review baseline across multiple projects
- teams that want practical guidance instead of abstract best-practice lists

## Design Principles

- prioritize before optimizing: `P0` first, then `P1`, then `P2`
- keep scenario-specific rules modular instead of forcing one stack on every project
- prefer examples from real project work over template-heavy guidance
- make the repository easy to install, validate, review, and extend

## 中文说明

ArcheOps 是一套面向生产级 Web 服务工程化的 AI skill 仓库，重点帮助团队把“能跑”的项目推进到“可审计、可测试、可运维、可交付”的状态。

如果你希望先看中文材料，建议阅读顺序：

1. [TEAM_SUMMARY.md](./TEAM_SUMMARY.md)
2. [INSTALL.md](./INSTALL.md)
3. [FINAL_AUDIT.md](./FINAL_AUDIT.md)
4. 各 skill 下的 `SKILL.md`
