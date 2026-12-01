# Antigravity Project Pilot (`agy-project-pilot`)

Global Command-Center workflow bundle for Google Antigravity (`~/.gemini/config/plugins/agy-project-pilot`), combining:

1. **Always-On Core Rules (`rules/AGENTS.md`)**: Ultra-lean (< 2.5 KB) engineering invariants active in every Antigravity / Gemini session (task right-sizing, Done Contract, assertion integrity, in-place doc sync, disk-first state, evidence over claims).
2. **Command-Center Workflow Skill (`skills/agy-project-pilot/SKILL.md`)**: On-demand playbooks (`references/`) and zero-dependency bootstrap scripts (`skills/agy-project-pilot/scripts/preflight_check.py`, `skills/agy-project-pilot/scripts/init_agy_project.py`).
3. **Doc Truth Reconciler & GC Skill (`skills/doc-truth-reconciler/SKILL.md`)**: Deterministic 5-layer code-to-doc truth scanner (`skills/doc-truth-reconciler/scripts/doc_truth_scan.py`) + 4D semantic audit and 3-way truth triage for milestone closeouts, paradigm shifts, and pre-roadmap hygiene.

## Scope Isolation
Installed exclusively under `~/.gemini/config/plugins/agy-project-pilot` so it applies automatically to all Antigravity / Gemini-ecosystem projects while leaving `~/.claude`, `~/.cursor`, and `~/.codex` untouched.
