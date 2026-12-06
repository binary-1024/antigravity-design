# 5-Stage Design Governance, Systemic Root-Cause & Delta QA

Load this runbook **ONLY** when starting a **0-to-1 / multi-milestone system**, recording **systemic root-cause & pre-commit ADRs**, or running a **post-feature differential review (Delta QA)**.

---

## 1. Five-Stage Design-Before-Code (`0 -> 1` Systems)

Scaffold the design suite via `init_agy_project.py --with-design-suite`:

```text
docs/
├── STATUS.md                          # Compact session anchor (< 80 lines): Goal, Active Milestone, Next 3 Actions
└── design/
    ├── README.md                      # Suite index + Same-Turn Propagation Matrix
    ├── 01-feasibility-analysis.md     # Constraints, build vs no-build trade-offs, fallbacks, risks
    ├── 02-architecture-design.md      # Module boundaries, lifecycle phases, state machines, invariants
    ├── 03-solution-design.md          # Core algorithms, protocols, edge-case & failure handling
    ├── 04-detailed-dev-design.md      # Exact file paths, schemas, function signatures, CLI/config flags
    └── 05-verification-design.md      # Test/benchmark matrix (minimal/realistic/malformed) & Done Contract
```

### Living-Contract Execution Sequence
1. **Blueprint Consistency Pass**: Audit `01..05` for cross-file contradictions *before* writing production modules.
2. **Walking Skeleton (`M0`) First**: Ship the thinnest end-to-end runnable spine (`M0`) to prove contracts before deepening `M1..Mn`.
3. **Same-Turn Propagation & In-Place Overwrite**:
   - **Overwrite In Place**: Replace superseded clauses directly inside `§1..§N` (log brief rationale under `## 变更记录`) — never leave obsolete body rules contradicted by tail `## Mn` patches.
   - **Planned Isolation**: Badge unbuilt designs **`[设计预留 / 待实装]`** (`[Planned / Unimplemented]`).
   - **`> 40 KB` Header TOC Slices**: Maintain `<!-- agy-toc:start -->` via `doc_truth_scan.py --root . --sync-toc`; read `L1–L50` first, then `StartLine`/`EndLine` slices (split docs `> 100 KB` by subdomain).
   - **Propagation Chain**: `01 (constraints)` -> `02 (boundaries/states)` -> `03 (algorithms)` -> `04 (paths/signatures)` -> `05 (tests/gates)`.

---

## 2. Five-Step Systemic Root-Cause & Three-Item Pre-Commit Check

To prevent narrow tunnel-vision point-fixes, follow the 5-step systemic root-cause flow (`问题 -> 发现背景 -> 共性场景抽象 -> 通用解法 -> 验证对比`) and run the 3-item pre-commit side-effect check **before** locking in multi-file code:

1. **问题陈述（Problem）**：精确描述失效现象与 `file:line` / 复现输出。
2. **发现背景（Context）**：说明目标链路与触发输入边界。
3. **共性场景抽象（Class of Issue）**：归纳同类机制缺陷的充要条件，严禁只修单一测试样例。
4. **通用解法（Systemic Fix）**：在契约、状态机或公共基础设施层根治整类问题。
5. **验证对比 + 提交前三项隐性副作用必查清单（Pre-Commit Side-Effect Check）**：给出单测/覆盖率前后对比，并逆向核查相邻不变量是否被破坏（附高频事故形态）：
   - **检查 ① · 状态与计量守恒（如计量与熔断耦合）**：引入缓存复用（KV-Cache）、上下文折叠或重试后，配额账本/限流器是否误按 `1:1` 累加导致虚胖误熔断？事务部分失败是否破坏幂等性？
   - **检查 ② · 终态与异常边界闭合（如终态轮询死循环 & Fail-Closed 默认值）**：进入终态（`completed`/`failed`/`cancelled`）后订阅或 `useEffect` 是否确实停止？超时、未就绪或解析异常的早退分支，鉴权/命中判定是否一律显式默认 **`False`**（Fail-Closed）？
   - **检查 ③ · 标识与路径单射无碰撞（如标识清洗碰撞）**：将 URI/任务 ID 映射为文件名、锁名或缓存 Key 时，`scan:a` 与 `scan/a` 清洗后是否会撞名串号或跨任务误取消？

---

## 3. Post-Feature Differential Review Gate (Delta QA)

Before closing out a milestone, run an independent verification pass (ideally via a fresh `@verifier` context on large changes):

1. **Diff & Assertion Audit**: Check `git status --short` + `git log -n 3 --oneline`; verify `removed_asserts <= added_asserts` and zero new `skip`/`xfail` masks.
2. **Branch & Malformed-Input Coverage**: Measure line + branch coverage on touched modules across `minimal`, `realistic`, and `malformed/degraded` inputs.
3. **Full-Repo Code, Truth & Data-Plane Audit**: At milestone closeout or after paradigm shifts, run `code-health-auditor` (`code_health_scan.py --root . --errors-only`) on touched subsystems and `doc-truth-reconciler` (`doc_truth_scan.py --root . --errors-only`) to guarantee `hard_errors=0` and refresh `L3` status/evaluation docs; if the milestone touched Agent case contracts, code/log slicers, datasets, or evaluation benchmarks, also run `agent-data-and-bench-guard` (`agent_data_bench_scan.py --root . --errors-only`).
