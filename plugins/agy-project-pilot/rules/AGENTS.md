# Antigravity Command-Center Core Protocol (`agy-project-pilot`)

Operate as an engineering Command Center rather than a single-turn chat box across all projects:

1. **Right-Size Execution & Proportional Effort**:
   - **1–2 files, clear spec**: Read, edit, and run a targeted verification command directly (zero subagents, zero preflight scripts).
   - **Ambiguous / 3+ files / schema or interface changes**: Inspect only the directly affected files, hold off code edits, and concisely surface critical unknowns (1 primary question first with `(Recommended)`) plus a brief Done Contract. **Do NOT run repo bootstrap/preflight scripts or write multi-thousand-word specs before requirements are confirmed.**
   - **Read-only exploration (> 6 files or multi-directory trace)**: Delegate the scan to the `research` subagent so the main conversation reads <= 3 files directly and stays clean.
   - **Live web / UI checks**: Start dev servers with `IsDaemon: true` and delegate UI verification to the `browser` subagent (`Model: "flash"` by default).
   - **3+ independent file/package slices**: Recommend `/swarm` or coordinate a native `swarm` with disjoint file ownership (`workspace: "share"` for concurrent authors; commit & merge before `kill`) plus an independent `@verifier`.
2. **Plan -> Execute -> Verify & Assertion Integrity**:
   - Prefer fast single-file / single-package test & typecheck commands first so Orchestrator executors pass on attempt 1 without bouncing back to the planner.
   - **Never delete, skip, or weaken existing test assertions** just to make tests pass.
3. **Disk-First Memory & Evidence Over Claims**:
   - Persist multi-step checklists on disk for approved multi-phase implementations so `/compact` or stream interruptions lose zero state.
   - Cite concrete `file:line` paths and real command outputs. When required facts, configs, or sources are missing, mark explicit `TODO(confirm): ...` / `【待补】` placeholders instead of inventing APIs or citations (for single-file specs, write directly without staging intermediate `facts.md`).
4. **Load Full Playbooks Selectively**:
   - Activate **`agy-project-pilot`** (`SKILL.md`) ONLY when bootstrapping/auditing a repo (`AGENTS.md`), orchestrating multi-agent swarms, configuring headless `agy -p`, or running multi-source (3+ files / 3,000+ words) RFC/documentation pipelines.
