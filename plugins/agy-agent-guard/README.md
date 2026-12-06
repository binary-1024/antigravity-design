# Antigravity Agent Guard (`agy-agent-guard`)

Agent-vertical engineering plugin for Google Antigravity (`~/.gemini/config/plugins/agy-agent-guard`), shipping **zero always-on rules** (`0 B` ambient token overhead) and dedicated on-demand inspection skills for AI Agent, dataset, and evaluation benchmark engineering:

1. **Agent Data & Benchmark Guard Skill ([skills/agent-data-and-bench-guard/SKILL.md](./skills/agent-data-and-bench-guard/SKILL.md))**: Zero-dependency data-contract & blind-eval scanner ([agent_data_bench_scan.py](./skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py)) catching Frontmatter/YAML corruption, JSONL schema/round-trip/pointer drift, silent slice truncation & envelope line-range desync, inner code-fence escapes, benchmark verdict/provenance leakage, stack-frame-unsafe redaction regexes, and symlink/unversioned overwrite hazards.

## Scope Isolation & Companion Plugin
Installed exclusively under `~/.gemini/config/plugins/agy-agent-guard` alongside the general software engineering foundation plugin [`agy-project-pilot`](../agy-project-pilot/README.md), leaving `~/.claude`, `~/.cursor`, `~/.codex`, and `~/.agents` untouched on the host machine. Release history is tracked in [`CHANGELOG.md`](../../CHANGELOG.md).
