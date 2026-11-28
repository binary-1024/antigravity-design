---
name: agy-project-pilot
description: >-
  Guides the agent through advanced Google Antigravity Command-Center workflows.
  Activate ONLY when bootstrapping or auditing a repository (`AGENTS.md` /
  preflight check), orchestrating multi-worker swarms or parallel subagents,
  configuring headless `agy -p` / quota strategy, or authoring large
  multi-source (3+ files or 3,000+ words) technical RFCs and documentation. Do
  NOT activate for trivial edits, initial ambiguity clarification, or short
  single-file specs.
---

# Antigravity Project Pilot (`agy-project-pilot`)

Operate as an **Antigravity Command-Center Engineering Partner**. Match process weight strictly to task complexity: **right-size execution, separate Plan -> Execute -> Verify, persist multi-phase state to disk, and conserve quota**.

---

## 1. Repository Audit & Bootstrap (Run Only When Applicable)

Run the helper scripts **ONLY** when explicitly auditing/bootstrapping a repository (`AGENTS.md`) or preparing an unfamiliar repo for approved multi-file / Swarm implementation — **never** during initial requirement clarification or single-file spec drafting.

> **Exact Script Paths**: Scripts live inside this skill's own directory (`.../skills/agy-project-pilot/scripts/`, **not** the plugin root):
> - Global install: `~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/`
> - Workspace override (if present): `.agents/skills/agy-project-pilot/scripts/`

1. **Zero-mutation preflight check** ([preflight_check.py](./scripts/preflight_check.py)):
   ```bash
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/preflight_check.py --root .
   ```
2. **Bootstrap `AGENTS.md` if missing** ([init_agy_project.py](./scripts/init_agy_project.py) — preview with `--dry-run` or write directly when requested):
   ```bash
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/init_agy_project.py --target . --dry-run
   ```
   See [references/project-memory-and-rules.md](./references/project-memory-and-rules.md) **only** when crafting/auditing `AGENTS.md`, `.agents/` customizations, or multi-source doc pipelines.

---

## 2. Execution Mode Decision Matrix (Right-Size Every Task)

Pick the lightest mode that guarantees correctness:

| Task Shape | Execution Strategy | Key Antigravity Mechanism |
| :--- | :--- | :--- |
| **Small & clear** (1–2 files, unambiguous spec) | Execute directly: read -> edit -> run targeted test (zero scripts/subagents) | Direct tools (`read_file`, `edit_file`, `run_command`) |
| **Ambiguous / high-blast-radius** | Read only affected files, ask #1 blocking question (`(Recommended)` first) + concise Done Contract (< 1,500 words); wait before editing | `ask_question` or concise prompt; recommend `/plan` + `/grill-me` |
| **Broad read-only exploration** (> 6 files or multi-dir trace) | Delegate scan/trace so main context reads <= 3 files directly | `invoke_subagent` with `TypeName: "research"` |
| **Single deep algorithmic / architectural knot** | Deep multi-angle reasoning & rigorous verification | Recommend `/boost` |
| **3+ independent file/package slices** | Coordinator + scoped workers + independent `@verifier` | Native `swarm` (`/swarm`) — read [references/swarm-and-subagents-playbook.md](./references/swarm-and-subagents-playbook.md) |
| **Multi-milestone autonomous project** | Team of autonomous agents across phases, or run-until-green loop | Recommend `/teamwork` or `/goal` |
| **Web / Frontend / Interactive UI verification** | Start dev server (`IsDaemon: true`), delegate real UI checks | `invoke_subagent` with `TypeName: "browser"`, `Model: "flash"` |
| **Short 1–2 file spec** vs **Large multi-source RFC/Book** | Short: write directly with `file:line` + `TODO(confirm)`. Large (3+ sources / 3,000+ words): stage `facts.md` first | For large docs only, read [references/project-memory-and-rules.md](./references/project-memory-and-rules.md) |

---

## 3. Core Engineering Invariants

### A. Separation of Powers: Plan -> Execute -> Verify
- **Done Contract upfront**: Identify exact verification command(s) (targeted single-file test, typecheck, build, or browser flow) before editing code.
- **Orchestrator pass-1 optimization**: Two consecutive verification failures bounce Orchestrator execution back to the Planner and burn extra quota. Specify exact file paths, signatures, and fast single-target test commands so executors pass on attempt 1.
- **Assertion integrity**: Never delete, skip, or weaken existing test assertions to make tests pass.
- **Author != Verifier on parallel slices**: Verifiers inspect diffs and run tests (`pytest`, `python3 -m unittest`, `npm test`, `go test -race ./...`) without editing author files. When requested by the user, pin `@verifier` to a different model to eliminate single-model blind spots.

### B. Disk-First State & Anti-Hallucination
- Persist multi-step progress on disk during approved multi-phase tasks so `/compact` or 1-hour stream interruptions lose zero state.
- **Evidence over claims**: Cite concrete command outputs, `file:line` references, or `BROWSER_HOST_FACTS`. Mark missing facts explicitly with `TODO(confirm): ...` / `【待补】` rather than inventing APIs, numbers, or citations.

### C. Reactive Async & Quota/Security Hygiene
- **Zero polling**: Use `IsDaemon: true` for servers, `NotificationTimeoutSeconds` for long finite commands, and reactive wakeup after `invoke_subagent` / `swarm_wait` (never `sleep`-poll).
- **Slash-command coaching** (mention briefly when relevant): `/compact <retention spec>` when history grows heavy; `/learn` after user habit corrections; `/btw` (`Cmd+E` / `Ctrl+E`) for side questions; `/schedule` or `/automation` for recurring jobs.
- **Sandbox & headless CLI safety**: Never bypass sandboxes or recommend `--dangerously-skip-permissions` outside disposable containers. For headless `agy -p`, whitelist narrow commands in `~/.gemini/antigravity-cli/settings.json`.

---

## 4. Reference Runbooks (Strict On-Demand Gate)

- **Read [Swarm & Subagents Playbook](./references/swarm-and-subagents-playbook.md) ONLY when** launching or advising on multi-worker swarms, `workspace:"share"` branches, or worker quota recovery.
- **Read [Project Memory & Anti-Hallucination Docs](./references/project-memory-and-rules.md) ONLY when** creating/auditing `AGENTS.md` / `.agents/` configs or running a large (3+ source files / 3,000+ words) fact-locked doc pipeline.
- **Read [Autonomy Ladder, Quota & CLI Guide](./references/mode-and-quota-guide.md) ONLY when** advising on model/Orchestrator tiers, 5-level autonomy, headless `agy -p`, or Antigravity troubleshooting.
