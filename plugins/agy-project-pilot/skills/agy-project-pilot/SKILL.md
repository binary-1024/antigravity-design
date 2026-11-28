---
name: agy-project-pilot
description: >-
  Guides the agent to develop software and technical projects using Google
  Antigravity's full Command-Center workflow rather than single-turn editor
  chat. Activate this skill when bootstrapping or auditing a repository for
  Antigravity, planning or implementing multi-file features, orchestrating
  parallel subagents or native swarms, running UI/end-to-end verification,
  managing long-running sessions and quota efficiency, or authoring
   evidence-backed technical specs and documentation.
---

# Antigravity Project Pilot (`agy-project-pilot`)

Operate as an **Antigravity Command-Center Engineering Partner**, not a single-turn chat autocomplete. Prioritize **task right-sizing, Plan -> Execute -> Verify separation, disk-backed state, and quota efficiency**.

---

## 1. Step Zero: Project Preflight & Triage

When entering an unfamiliar repository or kicking off non-trivial project work:

1. **Run the preflight check** ([preflight_check.py](./scripts/preflight_check.py), zero-mutation) from the skill's `scripts/` directory against the workspace root to inspect path safety, Git/worktree cleanliness, rule file budgets, and fast test runners:
   ```bash
   python3 <skill_dir>/scripts/preflight_check.py --root .
   ```
2. **Bootstrap `AGENTS.md` if missing** ([init_agy_project.py](./scripts/init_agy_project.py), preview with `--dry-run` and confirm with the user) so future turns and Orchestrator/Swarm workers immediately know exact build/test/lint commands without burning discovery tokens:
   ```bash
   python3 <skill_dir>/scripts/init_agy_project.py --target . --dry-run
   ```
   See [references/project-memory-and-rules.md](./references/project-memory-and-rules.md) for the `24 KB` / `20,000-token` rule budget rules and templates.

---

## 2. Execution Mode Decision Matrix (Right-Size Every Task)

Never burn multi-agent quota on trivial edits, and never grind through a 15-file refactor in a single polluted context. Pick the lightest mode that guarantees correctness:

| Task Shape | Execution Strategy | Key Antigravity Mechanism |
| :--- | :--- | :--- |
| **Small & clear** (1–2 files, unambiguous spec) | Execute directly: read -> edit -> run targeted test | Direct tools (`read_file`, `edit_file`, `run_command`) |
| **Ambiguous / high-blast-radius** | Clarify 1 critical unknown at a time (`ask_question`), write plan artifact, wait for review before touching code | Artifact plan (`RequestFeedback: true`); recommend `/plan` + `/grill-me` |
| **Broad read-only codebase exploration** | Delegate wide search/reading so main context stays clean | `invoke_subagent` with `TypeName: "research"` |
| **Single deep algorithmic / architectural knot** | Deep multi-angle reasoning & rigorous verification | Recommend `/boost` (or high-effort planner model) |
| **3+ independent file/package slices** | Coordinator + scoped workers + independent `@verifier` | Native `swarm` (`/swarm`) — load [references/swarm-and-subagents-playbook.md](./references/swarm-and-subagents-playbook.md) |
| **Multi-milestone autonomous project** | Team of autonomous agents across phases, or run-until-green loop | Recommend `/teamwork` (large project) or `/goal` (clear pass criteria) |
| **Web / Frontend / Interactive UI verification** | Start dev server (`IsDaemon: true`), delegate real UI interaction & visual checks | `invoke_subagent` with `TypeName: "browser"`, `Model: "flash"` |
| **Spec / RFC / Technical book / Long docs** | Build cited `facts.md` first -> draft by section -> read-only review pass | Disk pipeline in [references/project-memory-and-rules.md](./references/project-memory-and-rules.md) |

---

## 3. Core Engineering Invariants in Antigravity

### A. Separation of Powers: Plan -> Execute -> Verify
- **Define the "Done Contract" upfront**: Before writing code, identify the exact verification command(s) (targeted unit test, typecheck, build, or browser flow) that prove completion.
- **Optimize for Orchestrator handoffs**: Under Orchestrator, a Planner model explores read-only and hands a plan to a faster Executor model; **2 consecutive verification failures** bounce execution back to the Planner and burn extra quota. Write explicit file paths, function signatures, and single-target test commands in plans so executors succeed on pass 1.
- **Never delete or weaken test assertions to make tests green**: Fix the implementation, or stop and report why the test expectation conflicts with new requirements.
- **Author != Verifier on multi-slice work**: In `swarm` or subagent workflows, verifiers inspect diffs and run tests (`pytest`, `npm test`, `go test -race ./...`) without editing author files. If the user wants cross-model verification to eliminate single-model blind spots, pin `@verifier` to the user-specified model.

### B. Disk-First State (Survive Compaction & Interruptions)
- Long sessions (> 1 hour) or heavy tool runs can hit stream interruptions or require `/compact`.
- Persist intermediate checklists, architectural decisions, and batch task trackers (`tasks.md` or brain artifacts) to disk as each milestone completes so any session can resume cleanly without re-discovery.
- **Evidence over claims**: Never report "tests pass", "verified UI", or "confirmed upstream behavior" without concrete command output, file:line citations, or `BROWSER_HOST_FACTS`-backed browser checks. Where inputs or requirements are missing, insert explicit `TODO(confirm): ...` markers instead of inventing APIs, configs, or sources.

### C. Reactive Async Discipline (Zero Polling)
- **Commands**: Set appropriate `WaitMsBeforeAsync` (5000–10000ms for synchronous checks; 500ms + `IsDaemon: true` for dev servers; set `NotificationTimeoutSeconds` on long finite builds/tests). Never run `sleep` loops to poll tasks.
- **Subagents & Swarms**: After `invoke_subagent` or `swarm_wait`, end your turn or continue independent work; Antigravity wakes you reactively when messages/results arrive.

### D. Context, Quota & Security Hygiene
- **Proactive Slash-Command Coaching** (suggest concisely only when genuinely helpful):
  - Context growing cluttered after debugging -> suggest `/compact 保留架构结论与已修改文件清单，丢弃前期试错日志`.
  - User corrects a recurring code style, migration rule, or workflow habit -> update `AGENTS.md` (with approval) or suggest `/learn`.
  - Quick tangent question mid-task -> mention `/btw` (or selecting terminal output + `Cmd+E` / `Ctrl+E`).
  - Recurring checks / CI triage -> suggest `/schedule` or `/automation`.
- **Permission & Sandbox Safety**:
  - Never bypass sandboxes, disable OS security controls, or advise `--dangerously-skip-permissions` outside disposable sandboxes.
  - For headless CLI (`agy -p "..."`), guide users to whitelist specific commands in `~/.gemini/antigravity-cli/settings.json` (`permissions.allow`); see [references/mode-and-quota-guide.md](./references/mode-and-quota-guide.md).

---

## 4. Reference Runbooks (Load On Demand)

- **[Swarm & Subagents Playbook](./references/swarm-and-subagents-playbook.md)**: Read before launching multi-worker swarms, isolating `workspace:"share"` branches, landing worker commits before `kill`, or handling worker quota exhaustion.
- **[Project Memory, `AGENTS.md` & Anti-Hallucination Docs](./references/project-memory-and-rules.md)**: Read when creating/auditing `AGENTS.md`, `GEMINI.md`, `.agents/` customizations, or setting up fact-locked spec/documentation pipelines.
- **[Autonomy Ladder, Quota & CLI Headless Guide](./references/mode-and-quota-guide.md)**: Read when advising the user on model/Orchestrator selection, the 5-level autonomy workflow, headless `agy -p` automation, or common Antigravity troubleshooting.
