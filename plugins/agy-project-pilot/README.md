# Antigravity Project Pilot (`agy-project-pilot`)

Global Command-Center workflow bundle for Google Antigravity (`~/.gemini/config/plugins/agy-project-pilot`), combining:

1. **Always-On Core Rules (`rules/AGENTS.md`)**: Ultra-lean (~1.9 KB) engineering invariants active in every Antigravity / Gemini session (task right-sizing, Done Contract, assertion integrity, disk-first state, evidence over claims).
2. **On-Demand Skill (`skills/agy-project-pilot/SKILL.md`)**: Full multi-step playbooks (`references/`) and zero-dependency helper scripts (`scripts/preflight_check.py`, `scripts/init_agy_project.py`) loaded progressively only when needed.

## Scope Isolation
Installed exclusively under `~/.gemini/config/plugins/agy-project-pilot` so it applies automatically to all Antigravity / Gemini-ecosystem projects while leaving `~/.claude`, `~/.cursor`, and `~/.codex` untouched.
