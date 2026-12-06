# Parallel Decomposition: Subagents vs Workflow vs `/swarm`

Load this sheet **ONLY** when choosing a multi-agent execution topology or slicing disjoint file ownership. *(When inside an active `/swarm` session, rely directly on the host's built-in `native_swarm` and `swarm_pane` skills for board, Overview, and worker lifecycle mechanics — do not add an obsolete `narrator` unless explicitly requested.)*

---

## 1. Topology Selection Matrix (Context Isolation vs Write Concurrency)

| Task Topology | Right Mechanism | Isolation & Cost Principle |
| :--- | :--- | :--- |
| **Read-only scan/trace across `> 6` files** | `invoke_subagent(TypeName: "research")` | Compresses noisy multi-file reads into a `< 1 KB` synthesis; keeps parent context SNR high |
| **1 isolated write/build subtask** | `invoke_subagent(TypeName: "self", Workspace: "share")` | Dedicated context + isolated worktree without board coordination overhead |
| **Uniform fan-out / staged pipeline** (e.g. audit 20 modules -> aggregate) | `run_workflow` (read built-in `run-workflow` skill first) | Deterministic Python orchestration (`parallel` / `pipeline`) over homogeneous slices |
| **`3+` disjoint interactive code slices + adversarial review** | Recommend user `/swarm` (`workspace: "share"` authors + read-only `@verifier`) | Shared board handoffs + independent verifier context that defeats self-review confirmation bias |

---

## 2. Three High-Failure Traps to Prevent in Parallel Slicing

1. **Disjoint File Ownership**: Partition slices by non-overlapping files/packages (`orders-api`, `billing-worker`, `auth-middleware`). Shared interface types must be locked in `M0` by one owner *before* parallel fan-out.
2. **Commit & Merge Before `kill` (Data-Loss Guard)**: `swarm{action: "kill"}` permanently deletes a worker's `share` or `branch` workspace. Always verify the worker committed and merged its branch into the main working copy *before* killing it.
3. **Independent `@verifier` Context**: Never let an author grade its own multi-file concurrency/security change; assign a read-only `@verifier` (and remind the user they may request a cross-model `@verifier` for high-assurance audits).
