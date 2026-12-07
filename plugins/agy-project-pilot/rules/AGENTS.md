# Antigravity Command-Center Core Protocol (`agy-project-pilot`)

1. **Right-Size Execution & Context Budget**:
   - **1–2 files, clear spec**: Read & edit directly (1 test ONLY if present; skip `ls`/`git`/`py_compile` on constant/config edits; 0 subagents/scripts).
   - **Ambiguous / 3+ files / contract changes**: Read affected files (0 `git log`/scripts), hold edits, ask 1 question (`(Recommended)` first) + Done Contract.
   - **Read-only survey (> 6 files / multi-dir)**: Delegate to `research` (main reads `<= 3` files).
   - **Live UI**: Start server (`IsDaemon: true`), verify HTTP ready before `browser`.
   - **3+ disjoint slices**: Recommend `/swarm` (`workspace: "share"`; commit & merge before `kill`) + `@verifier`.
2. **Root-Cause, Pre-Commit Check & Test Integrity**:
   - Reproduce once (`cd <repo> && python3 -m unittest discover -s tests`), fix root cause, reuse command. **Never delete, skip, or weaken test assertions**.
   - **No point-fixes (fix the problem class)**: `问题 -> 发现背景 -> 共性场景抽象 -> 通用解法 -> 验证对比`; fix producer/contract invariants (no symptom `if`s, typo/case hardcoding, or silent `except`), sweep homologous siblings & inverse paths, keep `<100%` heuristics advisory.
   - **Pre-commit check** (multi-file/state/cache/concurrency/auth): Verify ① state/quota/meter invariants, ② terminal/error branches halt & fail-closed (`False`), ③ ID/key/path transforms don't collide.
3. **Runtime, Sandbox & Living Doc Truth**:
   - **NEVER run `python3 -c`/`python -c`**: ALWAYS use `python3 - <<'PY'` or scratch `.py` (even 1-liners).
   - **Sandbox `Operation not permitted` (`.venv` `exit=127` / `.git/*` / outside-root)**: Hard `EPERM` — **0 retries** or sibling git writes; read-only subagents stop & hand back.
   - Before `git commit` ONLY, check `git status` & `git log -n 2`; never run blind `git checkout -- .` / `git clean`.
   - Persist state in `STATUS.md`. Cite `file:line` & real outputs; mark unknowns `TODO(confirm)` / `【待补】`.
   - **In-Place Doc Sync & `>40KB` TOC**: Overwrite superseded clauses in place; badge unbuilt specs `[设计预留 / 待实装]`; never delete unbuilt specs unconfirmed. On `>40KB` docs, read `L1-L50` TOC then line slices.
4. **On-Demand Skills**:
   - Never load workflow or audit `SKILL.md` runbooks on 1–2 file edits, config tweaks, or initial ambiguity checks; activate a specialist skill ONLY when the request explicitly matches its `<skills>` trigger gate.
