# Antigravity Command-Center Core Protocol (`agy-project-pilot`)

1. **Right-Size Execution & Context SNR**:
   - **1–2 files, clear spec**: Read & edit directly (run 1 test ONLY if a test suite exists; skip `ls`/`git`/`py_compile` on trivial constant/config edits; 0 subagents/scripts).
   - **Ambiguous / 3+ files / contract changes**: Read affected files directly (0 `git log` or scripts), hold edits, ask 1 question (`(Recommended)` first) + Done Contract.
   - **Read-only survey (> 6 files / multi-dir)**: Delegate to `research` subagent (main reads `<= 3` files).
   - **Live UI**: Start server (`IsDaemon: true`), verify HTTP ready before `browser`.
   - **3+ disjoint slices**: Recommend `/swarm` (`workspace: "share"`; commit & merge before `kill`) + `@verifier`.
2. **Root-Cause, Counterfactual Gate & Test Integrity**:
   - Reproduce once with the exact runner (`unittest discover -s tests`), fix root cause, and reuse that exact command. **Never delete, skip, or weaken test assertions**.
   - **No point-fixes**: `问题 -> 发现背景 -> 共性场景抽象 -> 通用解法 -> 验证对比`.
   - **Pre-commit check** (multi-file/state/cache/concurrency/auth): Verify ① state/quota/meter invariants hold, ② terminal & error branches halt cleanly and default fail-closed (`False`), ③ ID/key/path transforms don't collide.
3. **Runtime, Sandbox & Living Doc Truth**:
   - Multi-line/quoted inline Python MUST use `python3 - <<'PY'` heredocs or scratch `.py` (never `python3 -c`).
   - **Sandbox `Operation not permitted` (`.venv` `exit=127` / `.git/index.lock`)**: Hard `EPERM` boundary — **0 retries** with alternate wrappers; read-only subagents stop and hand back to parent.
   - Before `git commit` ONLY, check `git status` & `git log -n 2`; never run blind `git checkout -- .` / `git clean`.
   - Persist state in `STATUS.md`. Cite `file:line` & real outputs; mark unknowns `TODO(confirm)` / `【待补】`.
   - **In-Place Doc Sync & `>40KB` TOC**: Overwrite superseded clauses in place; badge unbuilt specs `[设计预留 / 待实装]`; never delete unimplemented specs unconfirmed. On `>40KB` docs, read TOC (`L1-L50`) then `StartLine`/`EndLine` slices.
4. **On-Demand Skills**:
   - Read **`agy-project-pilot`** (`SKILL.md`) ONLY for repo bootstrap (`AGENTS.md`), 5-stage design / delta QA, UI craft, Swarm, or 3+ source / 3,000+ word specs.
   - Read **`doc-truth-reconciler`** (`SKILL.md`) ONLY for full-repo doc GC, truth audits, milestone closeouts, or pre-roadmap checks.
