---
name: repo-bootstrap-and-design
description: >-
  Guides repository environment preflight, lean project-specific `AGENTS.md`
  bootstrapping, 0-to-1 5-stage system design, post-feature differential review,
  product-grade UI / interactive visualizations, multi-worker `/swarm` planning,
  and large multi-source (3+ files or 3,000+ words) technical RFCs (项目环境探针与
  AGENTS.md 初始化、初始化新仓库、从零设计项目结构、0到1五阶段架构设计、前端可视化规范、Swarm 分工编排与长篇技术方案).
  Activate ONLY when bootstrapping or initializing a repository (`git` / `AGENTS.md` / preflight check),
  starting a 0-to-1 system or 5-stage design or post-feature diff check, designing UI /
  visualizations, planning swarms, or authoring large multi-source RFCs.
  Do NOT activate for trivial edits, initial ambiguity clarification, short single-file
  specs, general Antigravity CLI/IDE help, 1-to-N methodology or problem-class bug
  remediation design (use `systemic-design-and-remediation`), full-repo code quality
  evaluation (use `code-health-auditor`), living documentation drift cleanup (use
  `doc-truth-reconciler`), or Agent dataset / blind-benchmark contract checks (use
  `agent-data-and-bench-guard`).
---

# Repo Bootstrap & Design Workflows (`repo-bootstrap-and-design`)

Core routing, pre-commit side-effect checks, sandbox boundaries, and living-doc hygiene are already active in global `rules/AGENTS.md`. This skill provides **only the incremental bootstrap scripts and specialized forward-design SOPs** that should never sit in always-on context.

---

## 1. Repository Preflight & Project-Specific Bootstrap

Run these zero-dependency scripts **ONLY** when explicitly bootstrapping a repository (`AGENTS.md`, `docs/design/`, or `docs/spec-<topic>/`) or checking unfamiliar build/runtime readiness before approved multi-file implementation — **never** during initial requirement clarification or single-file spec drafting.

> **Exact Script Paths** (`.../skills/repo-bootstrap-and-design/scripts/`, **not** the plugin root):
> - Global install: `~/.gemini/config/plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/`
> - Workspace override (if present): `.agents/skills/repo-bootstrap-and-design/scripts/`

1. **Zero-mutation preflight probe** ([preflight_check.py](./scripts/preflight_check.py) — checks path safety, Git/worktree state, polyglot test runners, non-login shell `PATH` gaps, `.venv` execution status, and total rule token budget including global rules):
   ```bash
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/preflight_check.py --root .
   ```
2. **Scaffold lean, project-specific `AGENTS.md` & optional suites** ([init_agy_project.py](./scripts/init_agy_project.py) — writes **only** repo-specific map, `.venv`-aware fast test commands, and subshell `PATH` without duplicating global `rules/AGENTS.md`):
   ```bash
   # Preview first (non-destructive; pass `--force` only when intentionally overwriting an existing AGENTS.md):
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/init_agy_project.py --target . --dry-run
   # Add `--with-design-suite` for 0-to-1 systems (`docs/design/01..05-*.md` + `docs/STATUS.md`)
   # Add `--with-spec-dir <topic>` for large (3+ source / 3,000+ words) fact-locked RFCs (`docs/spec-<topic>/`)
   ```
   When legacy `.cursorrules` or `CLAUDE.md` exist in the repo, fold their **project-specific** build/test/architecture conventions into the generated `AGENTS.md` (`<= 2.5 KB`, plain Markdown, zero YAML frontmatter).

---

## 2. Specialized Workflow Runbooks (Strict On-Demand Gate)

Load at most the single runbook matching the active task (for Antigravity product/CLI docs use built-in `antigravity-guide`; for customization precedence use built-in `agy-customizations`; for 1-to-N methodology, mechanism, or problem-class root-cause remediation design use `systemic-design-and-remediation`; for codebase architecture/reliability/test evaluation use `code-health-auditor`; for full-repo doc GC use `doc-truth-reconciler`; for Agent case/data contracts or blind benchmarks use `agent-data-and-bench-guard`):

- **Read [5-Stage Architecture Sync & Delta QA](./references/architecture-sync-and-delta-qa.md) ONLY when** kicking off a 0-to-1 multi-stage system (`docs/design/01..05`), recording systemic root-cause & pre-commit risk ADRs, or running a post-feature differential review.
- **Read [Product UI & Visualization Craft](./references/ui-and-visual-craft.md) ONLY when** designing frontend pages, high-cardinality/deep-graph visualizations, interactive HTML widgets, or Figma layouts.
- **Read [Swarm & Subagents Playbook](./references/swarm-and-subagents-playbook.md) ONLY when** choosing between `research` / `self(share)` / `/swarm` or slicing disjoint file ownership before parallel execution.
- **Read [Project Memory & Fact-Locked Specs](./references/project-memory-and-rules.md) ONLY when** curating repo-specific `AGENTS.md` boundaries or running the 4-stage `02-notes/facts.md` anti-hallucination pipeline on 3+ source files / 3,000+ words.
