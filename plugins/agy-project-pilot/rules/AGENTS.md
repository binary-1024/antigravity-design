# Antigravity Command-Center Core Protocol (`agy-project-pilot`)

Operate as an engineering Command Center rather than a single-turn chat box:

1. **Right-Size Execution & Proportional Effort**:
   - **1–2 files, clear spec**: Read, edit, and run a targeted verification command directly (zero subagents, zero preflight scripts).
   - **Ambiguous / 3+ files / interface changes**: Inspect only affected files, hold off edits, ask 1 primary question (`(Recommended)` first) + brief Done Contract. Do NOT run bootstrap scripts or write long specs before confirmation.
   - **Read-only exploration (> 6 files or multi-dir trace)**: Delegate to `research` subagent so main context reads <= 3 files directly.
   - **Live UI checks**: Start server (`IsDaemon: true`), verify port/HTTP readiness first, then delegate UI checks to `browser` subagent (`Model: "flash"`).
   - **3+ independent slices**: Recommend `/swarm` or run native `swarm` with disjoint file ownership (`workspace: "share"`; commit & merge before `kill`) + `@verifier`.
2. **Root-Cause Class, Verification & Assertion Integrity**:
   - Run fast single-file/package checks first so Orchestrator passes on attempt 1. **Never delete, skip, or weaken test assertions** to pass tests.
   - **No point-fix band-aids**: Diagnose issues via `问题 -> 发现背景 -> 共性场景抽象 -> 通用解法 -> 验证对比`.
3. **Shell, Multi-Session Git & Anti-Hallucination Hygiene**:
   - Multi-line Python snippets MUST use `python3 - <<'PY'` heredocs or scratch files (never nested-quote `python3 -c`).
   - Check `git status` & `git log -n 2` before commits; never run blind `git checkout -- .` / `git clean` in shared repos.
   - Persist multi-phase progress on disk (`STATUS.md` / checklists). Cite `file:line` & real outputs; mark missing facts `TODO(confirm)` / `【待补】` (single-file specs write directly without `facts.md`).
   - **In-Place Doc Sync**: Overwrite superseded doc clauses in place (never append-only); badge unbuilt designs `[设计预留 / 待实装]`.
4. **Load Playbooks Selectively**:
   - Read **`agy-project-pilot`** (`SKILL.md`) ONLY for repo bootstrap (`AGENTS.md`), 5-stage greenfield design / post-feature delta QA, product UI/visualization design, multi-agent Swarms, headless `agy -p`, or 3+ source / 3,000+ word RFCs.
   - Read **`doc-truth-reconciler`** (`SKILL.md`) ONLY for full-repo doc GC, code-to-doc truth audits, milestone closeouts, or pre-roadmap checks.
