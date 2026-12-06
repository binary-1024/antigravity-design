# Antigravity Project Pilot (`agy-project-pilot`)

General software engineering foundation plugin for Google Antigravity (`~/.gemini/config/plugins/agy-project-pilot`), combining:

1. **Compact Always-On Core Rules ([rules/AGENTS.md](./rules/AGENTS.md))**: Lightweight (`<= 2.5 KB`, zero frontmatter) task-routing rules, pre-commit side-effect checks, sandbox `EPERM` zero-retry circuit breakers, living-doc hygiene, and universal on-demand skill discipline without hardcoding skill lists.
2. **Repo Bootstrap & Design Workflow Skill ([skills/repo-bootstrap-and-design/SKILL.md](./skills/repo-bootstrap-and-design/SKILL.md))**: Polyglot bootstrap scripts ([preflight_check.py](./skills/repo-bootstrap-and-design/scripts/preflight_check.py), [init_agy_project.py](./skills/repo-bootstrap-and-design/scripts/init_agy_project.py)) and on-demand workflow guides (`references/`).
3. **Code Health, Topology & Test Auditor Skill ([skills/code-health-auditor/SKILL.md](./skills/code-health-auditor/SKILL.md))**: Lean `<= 600` LOC codebase risk cartographer ([code_health_scan.py](./skills/code-health-auditor/scripts/code_health_scan.py)) mapping module dependency topology (`Ca`/`Ce`/`Instability` & Tarjan cycles), `90-day Git churn × Cognitive Complexity` hotspots, `Prod ↔ Test` pairing cards, and deterministic reliability/test guards, paired with native toolchains and anti-complacency semantic deep-read.
4. **Doc Truth Reconciler & GC Skill ([skills/doc-truth-reconciler/SKILL.md](./skills/doc-truth-reconciler/SKILL.md))**: AST + Git 5-layer doc scanner ([doc_truth_scan.py](./skills/doc-truth-reconciler/scripts/doc_truth_scan.py)) separating deterministic `hard_errors` from semantic `advisories`, paired with 3-way truth triage (`原地覆写` / `[设计预留 / 待实装]` / `[疑似实现缺失，待人工拍板]`).

## Scope Isolation & Companion Plugin
Installed exclusively under `~/.gemini/config/plugins/agy-project-pilot` (leaving `~/.claude`, `~/.cursor`, `~/.codex`, and `~/.agents` untouched). For AI Agent dataset contracts, slice envelopes, and blind-benchmark guards, pair with companion plugin [`agy-agent-guard`](../agy-agent-guard/README.md). Release history is tracked in [`CHANGELOG.md`](../../CHANGELOG.md).
