---
name: agy-project-pilot
description: >-
  Guides the agent through advanced Google Antigravity Command-Center workflows.
  Activate ONLY when bootstrapping or auditing a repository (`AGENTS.md` /
  preflight check), starting a 0-to-1 5-stage system design or post-feature
  delta review, designing product-grade UI / interactive visualizations,
  orchestrating multi-worker swarms, configuring headless `agy -p`, or authoring
  large multi-source (3+ files or 3,000+ words) technical RFCs. Do NOT activate
  for trivial edits, initial ambiguity clarification, or short single-file specs.
---

# Antigravity Project Pilot (`agy-project-pilot`)

Operate as an **Antigravity Command-Center Engineering Partner**. Match process weight strictly to task complexity: **right-size execution, separate Plan -> Execute -> Verify, fix root-cause classes rather than point symptoms, persist multi-phase state to disk, and conserve quota**.

---

## 1. Repository Audit & Bootstrap (Run Only When Applicable)

Run the helper scripts **ONLY** when explicitly auditing/bootstrapping a repository (`AGENTS.md` / design suite) or preparing an unfamiliar repo for approved multi-file / Swarm implementation — **never** during initial requirement clarification or single-file spec drafting.

> **Exact Script Paths** (`.../skills/agy-project-pilot/scripts/`, **not** the plugin root):
> - Global install: `~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/`
> - Workspace override (if present): `.agents/skills/agy-project-pilot/scripts/`

1. **Zero-mutation preflight check** ([preflight_check.py](./scripts/preflight_check.py) — checks path safety, Git/worktree state, non-login shell `PATH` gaps, rule budgets, and fast test runners):
   ```bash
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/preflight_check.py --root .
   ```
2. **Bootstrap `AGENTS.md` & optional 5-stage design suite** ([init_agy_project.py](./scripts/init_agy_project.py) — auto-injects detected subshell `PATH` and targeted test commands):
   ```bash
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/init_agy_project.py --target . --dry-run
   # Add `--with-design-suite` for 0-to-1 systems (`docs/design/01..05-*.md` + `docs/STATUS.md`)
   ```

---

## 2. Execution Mode Decision Matrix (Right-Size Every Task)

| Task Shape | Execution Strategy | Key Antigravity Mechanism |
| :--- | :--- | :--- |
| **Small & clear** (1–2 files, unambiguous spec) | Read -> edit -> run targeted test directly (zero scripts/subagents) | Direct tools (`read_file`, `edit_file`, `run_command`) |
| **Ambiguous / high-blast-radius** | Read only affected files, ask #1 blocking question (`(Recommended)` first) + concise Done Contract (< 1,500 words); wait before editing | `ask_question` or concise prompt; recommend `/plan` + `/grill-me` |
| **0-to-1 System / Milestone Governance / Delta QA** | 5-stage `docs/design/01..05` + Walking Skeleton (`M0`) + in-place same-turn sync + post-feature diff/coverage gate | Read [references/architecture-sync-and-delta-qa.md](./references/architecture-sync-and-delta-qa.md) |
| **Full-Repo Doc GC / Truth Audit / Pre-Roadmap Hygiene** | Deterministic 5-layer `doc_truth_scan.py` + 4D semantic audit + 3-way truth triage (`原地覆写` / `[设计预留 / 待实装]` / `疑似实现缺失`) | Read sibling skill [doc-truth-reconciler](../doc-truth-reconciler/SKILL.md) |
| **Product UI / Visualization / Figma Design** | 4-state scale matrix + structurally distinct drafts + anti-AI-template craft + preserve proven domain widgets | Read [references/ui-and-visual-craft.md](./references/ui-and-visual-craft.md) |
| **Broad read-only exploration** (> 6 files or multi-dir trace) | Delegate scan/trace so main context reads <= 3 files directly | `invoke_subagent` with `TypeName: "research"` |
| **3+ independent file/package slices** | Coordinator + scoped `share` workers + independent `@verifier` | Native `swarm` (`/swarm`) — read [references/swarm-and-subagents-playbook.md](./references/swarm-and-subagents-playbook.md) |
| **Single deep knot / Multi-milestone autonomy** | Deep reasoning or run-until-green autonomous execution | Recommend `/boost`, `/teamwork`, or `/goal` |
| **Web / Frontend live verification** | Start server (`IsDaemon: true`), verify port/HTTP 200 first, then delegate UI checks | `invoke_subagent` with `TypeName: "browser"`, `Model: "flash"` |
| **Short 1–2 file spec** vs **Large multi-source RFC** | Short: write directly with `file:line` + `TODO(confirm)`. Large (3+ sources / 3,000+ words): stage `facts.md` first | For large docs only, read [references/project-memory-and-rules.md](./references/project-memory-and-rules.md) |

---

## 3. Core Engineering & Runtime Invariants

### A. Root-Cause Classes, Verification & Assertion Integrity
- **Done Contract & Pass-1 Optimization**: Identify fast single-file/package test commands before editing so Orchestrator executors pass on attempt 1 without bouncing back to the Planner.
- **Assertion Integrity**: Never delete, skip, or weaken existing test assertions to make tests pass.
- **Systemic Fixes over Point Band-Aids**: Structure non-trivial bug/design analyses around `1.问题 -> 2.发现背景 -> 3.共性场景抽象 -> 4.通用机制解法 -> 5.实测对比`.

### B. Shell, Daemon & Multi-Session Git Hygiene (Eliminate Runtime Friction)
- **Non-Login Shell `PATH`**: Antigravity `run_command` spawns fresh non-login `zsh` shells that often omit `~/.local/bin` or `/opt/homebrew/bin` (`uv`, `rg`, `node`, `pnpm`, `go`). Export required `PATH` directories explicitly (and record them in project `AGENTS.md`).
- **No Quoted `python3 -c` Gymnastics**: Any inline Python > 3 lines or containing quotes/f-strings MUST use `python3 - <<'PY'` heredocs or `<ArtifactDir>/scratch/*.py` to avoid zsh quoting and Python 3.9 f-string `SyntaxError`s.
- **Sandbox `Operation not permitted` Zero-Retry Rule**: On macOS Seatbelt sandboxes (e.g., read-only subagents or restricted `/Volumes/...` mounts), blocked `.venv/bin/python` execution exits `127` with `Operation not permitted`, and blocked Git index writes fail on `.git/index.lock: Operation not permitted`. Treat any `Operation not permitted` / `Permission denied` as a hard sandbox boundary — **never retry with alternate flags/wrappers (`0` retries)** and never attempt to bypass the sandbox; read-only subagents must stop restricted commands immediately and return verification commands to the parent session.
- **Zero Task Polling & Daemon Readiness**: Set `NotificationTimeoutSeconds` on long finite commands instead of polling `manage_task(list/status)`. After starting a daemon server (`IsDaemon: true`), confirm port/HTTP readiness before telling the user it is live.
- **Multi-Session Git Safety**: Parallel conversations may work in the same repo. Always inspect `git status --short` and `git log -n 2` before committing, stage explicit paths rather than blind `git add .` when untracked sibling work exists, and never run destructive `git checkout -- .` or `git clean -fd` without confirmation.

### C. Disk-First State & Anti-Hallucination
- Maintain a compact `docs/STATUS.md` (or checklist artifact) across long multi-turn projects so `/compact` or disk/stream interruptions recover state in 1 read.
- Cite concrete `file:line` paths and real command outputs; mark missing facts with `TODO(confirm)` / `【待补】`.

---

## 4. Reference Runbooks (Strict On-Demand Gate)

- **Read [5-Stage Architecture Sync & Delta QA](./references/architecture-sync-and-delta-qa.md) ONLY when** kicking off a 0-to-1 multi-stage system, setting up `docs/design/` sync governance, writing 5-part root-cause ADRs, or running a post-feature differential review.
- **Read [Product UI & Visualization Craft](./references/ui-and-visual-craft.md) ONLY when** designing frontend pages, data/graph visualizations, interactive HTML demos, or Figma layouts.
- **Read [Swarm & Subagents Playbook](./references/swarm-and-subagents-playbook.md) ONLY when** launching or advising on multi-worker swarms, `workspace:"share"` branches, or worker quota recovery.
- **Read [Project Memory & Anti-Hallucination Docs](./references/project-memory-and-rules.md) ONLY when** creating/auditing `AGENTS.md` / `.agents/` configs or running a large (3+ source files / 3,000+ words) fact-locked doc pipeline.
- **Read [Autonomy Ladder, Quota & CLI Guide](./references/mode-and-quota-guide.md) ONLY when** advising on model/Orchestrator tiers, 5-level autonomy, headless `agy -p`, or Antigravity troubleshooting.
