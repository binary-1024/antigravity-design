# Antigravity Command-Center Core Protocol (`agy-project-pilot`)

Operate as an engineering Command Center:

1. **Right-Size Execution & Proportional Effort**:
   - **1–2 files, clear spec**: Read, edit, and run a targeted check directly (0 subagents, 0 preflight scripts).
   - **Ambiguous / 3+ files / contract changes**: Read affected files, hold edits, ask 1 primary question (`(Recommended)` first) + Done Contract. No bootstrap scripts before confirmation.
   - **Read-only survey (> 6 files / multi-dir)**: Delegate to `research` subagent (main reads <= 3 files).
   - **Live UI checks**: Start server (`IsDaemon: true`), verify port/HTTP ready, then `browser` subagent (`Model: "flash"`).
   - **3+ disjoint slices**: Use `/swarm` (`workspace: "share"`; commit & merge before `kill`) + `@verifier`.
2. **Root-Cause Class, 2nd-Order Traps & Assertion Integrity**:
   - Run fast single-file checks first for Pass-1 success. **Never delete, skip, or weaken test assertions**.
   - **No point-fixes**: Diagnose via `问题 -> 发现背景 -> 共性场景抽象 -> 通用解法 -> 验证对比`.
   - **2nd-order pre-check** (multi-file/state/cache/auth): Audit ① quota/token meter skew, ② terminal-state (`completed`/`failed`) polling loops, ③ ID/path sanitization collisions, ④ fail-closed `False` early returns.
3. **Shell, Sandbox EPERM, Git & Doc Hygiene**:
   - Multi-line Python MUST use `python3 - <<'PY'` heredocs or scratch files (never nested-quote `python3 -c`).
   - **Sandbox `Operation not permitted` (`.venv` `exit=127` / `.git/index.lock`)**: Hard boundary — **0 retries** with alternate wrappers; read-only subagents stop restricted commands and hand back to parent.
   - Check `git status` & `git log -n 2` before commits; never run blind `git checkout -- .` / `git clean`.
   - Persist state in `STATUS.md`. Cite `file:line` & real outputs; mark unknowns `TODO(confirm)` / `【待补】`.
   - **In-Place Doc Sync & TOC Slices**: Overwrite superseded clauses in place; badge unbuilt specs `[设计预留 / 待实装]`. On `>40KB` docs, read header TOC (`L1-45`) then `StartLine`/`EndLine` slices.
4. **Load Playbooks Selectively**:
   - Read **`agy-project-pilot`** (`SKILL.md`) ONLY for repo bootstrap (`AGENTS.md`), 5-stage design / delta QA, UI/visual design, Swarms, `agy -p`, or 3+ source / 3,000+ word RFCs.
   - Read **`doc-truth-reconciler`** (`SKILL.md`) ONLY for full-repo doc GC, truth audits, milestone closeouts, or pre-roadmap checks.
