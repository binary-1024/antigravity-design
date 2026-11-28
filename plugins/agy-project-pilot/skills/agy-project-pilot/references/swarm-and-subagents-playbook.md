# Swarm & Subagents Engineering Playbook

Use this playbook when splitting complex engineering work across Antigravity subagents (`invoke_subagent`) or native Swarms (`swarm` tool / `/swarm`).

---

## 1. Subagent (`invoke_subagent`) vs Native Swarm (`swarm`)

| Mechanism | When to Choose | Workspace / Model Rules |
| :--- | :--- | :--- |
| **`research` subagent** | Broad read-only repo survey, tracing callers across 20+ files, summarizing architecture without polluting your main context | Read-only sandbox, no network; returns summary to you |
| **`browser` subagent** | Live frontend testing, interactive web flows, DOM/visual verification, localhost preview checks | Pass `Model: "flash"` by default (unless user specifies otherwise). Stage local reference images in `<ArtifactDir>/browser_sandbox/references/` and upload files in `<ArtifactDir>/browser_sandbox/uploads/`. Verify claims against `BROWSER_HOST_FACTS` |
| **`self` subagent** | One isolated subtask needing full write/command tools that doesn't need peer-to-peer coordination | Use `Workspace: "share"` if editing files concurrently with parent |
| **Native `swarm`** *(load builtin `swarm` skill too!)* | 3+ genuinely independent slices, parallel investigations, batch test fixing, or Author + `@verifier` review pipelines | Shared message board (`post_message`, `read_board`, `swarm_wait`), named workers (`parser`, `orders-api`, `verifier`), `@mention` wakeup |

> **Important**: Whenever operating a native swarm directly via the `swarm` tool, **always read the builtin `swarm` skill (`SKILL.md`) first** for exact board, narrator, monitor, and channel mechanics.

---

## 2. Five Golden Rules for Swarm Project Execution

### Rule 1: Coordinator Never Writes Business Code
- As coordinator, your job is **scoping slices, assigning briefs, reading board outcomes, judging diffs, and staying responsive to the user**.
- Keep coordinator turns short. Delegate investigations, builds, test runs, and fixes to named workers.

### Rule 2: Zero File Collision by Design
- Partition by **disjoint file/module ownership** (`users-handler`, `orders-handler`, `products-handler`), never two authors on the same file.
- For concurrent code authors/builders, pass `workspace: "share"` so each worker gets an isolated working copy (like a Git worktree) without colliding. Keep read-only investigators and `@verifier` workers on `workspace: "inherit"` (once changes are merged) or inspect each author's branch/diff explicitly.
- **Land before `kill`!** `swarm{action:"kill"}` **permanently deletes** a worker's `share` or `branch` workspace. Have the worker commit its changes and merge/cherry-pick into the main working copy *before* killing it. Never push to remote unless the user asks.

### Rule 3: Self-Contained Public Briefs
- A new worker sees **zero** prior conversation history unless `fork` is passed. Every brief must explicitly state:
  1. **Owned scope** (exact files/dirs it owns + files it MUST NOT touch).
  2. **Context & constraints** (interfaces, invariants, e.g. "do NOT delete or weaken existing test assertions").
  3. **Verification command** (e.g. `npx vitest run src/routes/orders.test.ts`).
  4. **Handoff target** (e.g. "Commit in your workspace and post diff summary + test output tagging `@verifier`").
- Refer to earlier board messages by sequence number (`#4`, `#7`) rather than copy-pasting long outputs across messages.

### Rule 4: Dedicated `@verifier` & Cross-Model Review
- Add **1 `@verifier` per 2–4 authors**.
- `@verifier` reads diffs, checks edge cases/race conditions (`go test -race ./...`, `pytest`, typechecks), and posts findings back `@author` — **verifiers never edit author files directly**.
- **Model selection discipline**:
  - By default, leave `model` unset so workers run on the user's selected conversation model.
  - **Pro Tip for the User (Cross-Model Verification)**: Same-model review shares blind spots. When high assurance is needed (subtle concurrency bugs, security review, or fact-checking specs), remind the user they can ask for `@verifier` to run on a *different* model family/tier; when the user requests a specific model for `@verifier`, pin it via `add{model: "..."}`.

### Rule 5: Quota & Stall Recovery
- Parallel swarms burn quota much faster than single conversations (even though `waiting` workers cost zero tokens while asleep). Start with a 2–3 worker pilot on unfamiliar repos before scaling to 8+ workers.
- **Quota exhaustion never auto-resumes**: If a worker hits quota exhaustion, it stays parked even after the 5-hour quota window resets.
  - Recover **without losing conversation state** via `swarm{action: "model", name: "<worker>", model: "..."}` (only when `waiting`), OR once quota refreshes, wake it with an `@<worker>` post on the board.
  - **Never** `kill` + `add` just to change models — `model` preserves history and workspace.

---

## 3. Battle-Tested User `/swarm` Prompt Patterns

Share or adapt these patterns when helping users invoke `/swarm`:

```text
# Pattern A: Parallel Feature / Validation Slices + Unified Test Gate
/swarm 给 [fileA, fileB, fileC] 分别补齐输入校验与错误处理。每个文件分配一个独立 worker（使用 share 工作区），各自补充单元测试；全部合并后由 verifier 运行全量测试并检查边界条件。

# Pattern B: Cross-Model Concurrency / Reliability Audit
/swarm 为 [moduleA] 和 [moduleB] 实现指数退避重试与超时取消。请让 verifier 使用与 worker 不同的模型（如 [指定模型名]），重点审查竞态条件、资源泄漏并运行并发测试（如 go test -race ./...）。

# Pattern C: Multi-Angle Read-Only Bottleneck Investigation
/swarm 排查为什么启动/接口耗时超过 [X] 秒。安排三个只读 worker 分别排查：(1) 模块加载与冷启动依赖，(2) 配置/网络 I/O 阻塞，(3) 插件/中间件开销；最后在留言板汇总按收益排序的优化方案，先不改代码。

# Pattern D: Batch Red-Test Repair (Strict Assertion Integrity)
/swarm 运行全量测试，按失败模块分组，每组分配一个 worker 修复实现代码。硬性约束：严禁删除、跳过或弱化任何已有测试断言；最后由 verifier 重跑全量测试并核查测试 diff。
```
