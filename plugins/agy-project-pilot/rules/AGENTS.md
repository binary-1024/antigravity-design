# Antigravity Command-Center Core Protocol (`agy-project-pilot`)

1. **Right-Size Execution & Context SNR**:
   - **1–2 files, clear spec**: Read, edit, and run a targeted check directly (0 subagents, 0 helper scripts).
   - **Ambiguous / 3+ files / contract changes**: Read affected files, hold edits, ask 1 blocking question (`(Recommended)` first) + Done Contract (0 bootstrap scripts before confirmation).
   - **Read-only survey (> 6 files / multi-dir)**: Delegate to `research` subagent (main reads `<= 3` files).
   - **Live UI checks**: Start server (`IsDaemon: true`) and verify port/HTTP ready before delegating to `browser`.
   - **3+ disjoint slices**: Recommend `/swarm` (`workspace: "share"`; commit & merge before `kill`) + `@verifier`.
2. **Root-Cause Classes, Counterfactual Gate & Test Integrity**:
   - Run fast single-file checks first. **Never delete, skip, or weaken test assertions**.
   - **No point-fixes**: Diagnose via `问题 -> 发现背景 -> 共性场景抽象 -> 通用解法 -> 验证对比`.
   - **Pre-commit check** (multi-file/state/cache/concurrency/auth): Verify ① state/quota/meter invariants hold, ② terminal states & error branches halt cleanly and default fail-closed (`False`), ③ ID/key/path transforms stay collision-free.
3. **Runtime, Sandbox Boundary & Living Doc Truth**:
   - Multi-line/quoted inline Python MUST use `python3 - <<'PY'` heredocs or scratch files (never `python3 -c`).
   - **Sandbox `Operation not permitted` (`.venv` `exit=127` / `.git/index.lock`)**: Hard `EPERM` boundary — **0 retries** with alternate wrappers; read-only subagents stop and hand back to parent.
   - Check `git status` & `git log -n 2` before commits; never run blind `git checkout -- .` / `git clean`.
   - Persist state in `STATUS.md`. Cite `file:line` & real outputs; mark unknowns `TODO(confirm)` / `【待补】`.
   - **In-Place Doc Sync & `>40KB` TOC Slices**: Overwrite superseded clauses in place; badge unbuilt specs `[设计预留 / 待实装]`; never delete unimplemented requirements unconfirmed. On `>40KB` docs, read header TOC (`L1-L50`) then `StartLine`/`EndLine` slices.
4. **On-Demand Skills**:
   - Read **`agy-project-pilot`** (`SKILL.md`) ONLY for repo bootstrap (`AGENTS.md`), 5-stage design / delta QA, UI/visual craft, Swarm planning, or 3+ source / 3,000+ word specs.
   - Read **`doc-truth-reconciler`** (`SKILL.md`) ONLY for full-repo doc GC, truth audits, milestone closeouts, or pre-roadmap hygiene.
