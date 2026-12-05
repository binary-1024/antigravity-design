# Antigravity Project Pilot (`agy-project-pilot`)

First-principles Command-Center plugin for Google Antigravity (`~/.gemini/config/plugins/agy-project-pilot`), combining:

1. **Always-On Micro-Kernel (`rules/AGENTS.md`)**: High-SNR (`< 2.5 KB`, zero frontmatter) routing priors, pre-commit counterfactual checks, sandbox `EPERM` zero-retry circuit breakers, and living-doc hygiene without duplicating host system prompts.
2. **Command-Center Workflow Skill (`skills/agy-project-pilot/SKILL.md`)**: Pure-delta on-demand runbooks (`references/`) and polyglot bootstrap scripts (`skills/agy-project-pilot/scripts/preflight_check.py`, `skills/agy-project-pilot/scripts/init_agy_project.py`).
3. **Doc Truth Reconciler & GC Skill (`skills/doc-truth-reconciler/SKILL.md`)**: Neuro-symbolic 5-layer scanner (`skills/doc-truth-reconciler/scripts/doc_truth_scan.py`) separating deterministic `hard_errors` from semantic `advisories`, paired with 3-way truth triage (`原地覆写` / `[设计预留 / 待实装]` / `[疑似实现缺失，待人工拍板]`).
4. **Agent Data & Benchmark Guard Skill (`skills/agent-data-and-bench-guard/SKILL.md`)**: `6+1` law data-plane & blind-eval scanner (`skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py`) catching Frontmatter/YAML corruption, JSONL schema/round-trip/pointer drift, silent slice truncation & envelope line-range desync, inner fence escapes, benchmark verdict/provenance leakage, stack-frame-unsafe redaction regexes, and symlink/unversioned overwrite hazards.

## Scope Isolation
Installed exclusively under `~/.gemini/config/plugins/agy-project-pilot` so it applies to Antigravity / Gemini workspaces while leaving `~/.claude`, `~/.cursor`, and `~/.codex` untouched.
