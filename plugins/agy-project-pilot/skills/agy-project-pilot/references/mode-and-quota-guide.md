# Autonomy Ladder, Quota Optimization & CLI Headless Guide

Reference guide for advising users on Antigravity surfaces, model/Orchestrator strategy, slash commands, headless CLI (`agy`), and common pitfalls.

---

## 1. Right-Sizing Surfaces & Layouts

Antigravity shares one unified agent backend and account state across surfaces:
- **Antigravity Desktop App** (Primary Command Center): Supports parallel workspaces, Scheduled Tasks, Subagents/Swarm board, Artifacts pane, and top-bar `Open IDE` handoff.
  - **Interface Layouts** (`Settings > General > Interface Layout`):
    - `Software Engineering`: Shows diffs, terminals, and engineering panels; supports importing rules/skills/MCP from Claude Code, Codex, Cursor, and Gemini CLI (or via builtin `migrate-agent-settings` skill).
    - `Knowledge Work`: Hides raw code diffs/terminals for research, product specs, and long-form writing while retaining **100% identical underlying agent capabilities**.
- **Antigravity IDE**: VS Code-based standalone editor with inline lenses and sidebar agent; use official `Chinese (Simplified) Language Pack` if localized UI is needed.
- **Antigravity CLI (`agy`)**: Fast terminal TUI and scriptable `-p` headless runner (`~/.gemini/antigravity-cli/settings.json`).
- **Remote Agents & SSH**: Cloud-hosted Remote Agents (`antigravity.google.com/remote`) or SSH remote Linux hosts for lid-closed execution.

---

## 2. Model & Quota Strategy (Why Orchestrator Wins Daily Work)

- **Orchestrator Mechanics**:
  1. **Planner model** (e.g. Neon, or Carbon on Ultra/Enterprise) performs read-only exploration and writes the execution plan.
  2. **Executor model** (e.g. Hydrogen) edits files and runs verification commands.
  3. **Dynamic fallback**: If verification fails twice consecutively, an interface behaves unexpectedly, or an uncovered design fork appears, control automatically returns to the Planner to revise the plan.
  - *Benchmark impact*: Near-flagship success rate on Terminal-Bench 4.1 while using **~24% less quota** and running **~19% faster**.
- **Practical Quota Rules**:
  - Default daily engineering to **Orchestrator**; reserve standalone `High` / `Extra` (`xhigh` in CLI) thinking tiers for gnarly architectural knots or deep root-cause analysis; route routine mechanical edits to fast execution models.
  - Switching models mid-turn only takes effect on the **next** turn.
  - Quota scales with **actual agent work (tokens + tool turns)**, not user message count (5-hour rolling refresh + weekly cap on Pro/Ultra; check via Settings or CLI `/usage`, `/credits`; no BYOK quota bypass).
  - Avoid unofficial third-party status-bar extensions that perform multi-account switching, auto-wakeup, or quota pre-warming, as they risk account ToS flags.

---

## 3. The 5-Level Autonomy Ladder & Slash Commands

Note: Agents **cannot** execute UI slash commands themselves; **recommend** the matching slash command to the user when it fits their workflow:

| Level | Mode | User Slash Commands & Habits |
| :--- | :--- | :--- |
| **L1 · Interactive** | Direct turn-by-turn edits | Small, well-specified tasks (< 3 files) |
| **L2 · Spec-First** | Clarify & review plan first | `/plan` + `/grill-me` (one question at a time with recommended defaults; annotate plan before execution) |
| **L3 · Outcome-Driven** | Autonomous loop until green | `/goal <explicit pass criteria>` (runs until tests/deliverables pass without stopping for micro-confirmations) |
| **L4 · Scheduled** | Recurring background ops | `/schedule "<cron>"` (in-thread timer/cron) or `/automation` (managed recurring background workflow) |
| **L5 · Lid-Closed / Multi-Agent** | Parallel & off-device | `/swarm` (parallel slices), `/boost` (hard problem), `/teamwork` (large multi-agent project), Remote Agents / SSH |

### Context & Evolution Multipliers
- **`/btw`** (or select terminal text + `Cmd+E` / `Ctrl+E`): Side-panel read-only tangent Q&A without polluting the main conversation context.
- **`/compact <retention spec>`**: Compress long sessions *before* context degrades, explicitly naming what to retain (architecture decisions, touched files, remaining TODOs) and what to discard (dead-end logs).
- **`/learn`**: Promote a correction made during the session into a permanent Rule or Skill (requires user approval).

---

## 4. Headless CLI (`agy -p`) Safe Configuration

 Pitfall: Running `agy -p "prompt"` in non-interactive scripts has no human to click permission prompts — unapproved tools are rejected and often yield `no output produced` (also note: the prompt **must** follow `-p`, never as a bare positional arg).

**Safe Solution**: Whitelist only narrow, required commands in `~/.gemini/antigravity-cli/settings.json`:

```json
{
  "permissions": {
    "allow": [
      "command(git status)",
      "command(git diff*)",
      "command(npm test*)",
      "command(pytest*)"
    ]
  }
}
```

Never recommend `--dangerously-skip-permissions` except inside ephemeral, throwaway container/VM sandboxes.

---

## 5. High-Frequency Troubleshooting Quick Check

1. **Workspace path errors in terminal/subagents**: Check for spaces or non-ASCII (e.g. Chinese) characters in parent folder names when legacy CLI tools fail to quote paths; prefer clean ASCII repo paths (`~/work/my-app`).
2. **`Sorry, this account is ineligible` / Region unavailable**: Requires 18+ personal Google account in a supported region (Workspace accounts lack personal tier features/Auto permissions). Underlying account country mismatches require Google's Country Association form; sudden regression after working usually means a proxy node routed through an unsupported region (e.g. HK).
3. **`The stream was interrupted` on 1h+ tasks**: Long continuous download/build/generation tasks may hit token refresh boundaries. Because progress is saved on disk, simply instruct the agent to resume from the local checklist/files.
4. **Community App localization glitches**: Antigravity App updates roughly weekly; if third-party localization patches (`antigravity-hans` / `asar` injectors) break UI panels (e.g. Swarm board), restore stock English UI first before debugging.
