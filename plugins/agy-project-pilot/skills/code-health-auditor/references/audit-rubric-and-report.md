# Codebase Evaluation Rubric, Paired Audit Checklist & Report Template

Load this reference **ONLY** when producing a structured codebase health scorecard, pre-refactoring risk assessment, or prioritized remediation roadmap.

---

## 1. Four-Dimension Grading Rubric (`A` / `B` / `C` / `D`)

Base grades on **all three truth sources**: `code_health_scan.py` topology/hotspots, native toolchain/test execution, and Track-B paired semantic inspection:

| Dimension | `A` (Healthy) | `B` (Watch) | `C` (At Risk) | `D` (Critical Debt) |
| :--- | :--- | :--- | :--- | :--- |
| **1. Architecture & Blast Radius** (`Ca` / `Ce` / Cycles) | Acyclic imports, high-`Ca` hubs are lean & low-instability ($I \le 0.3$), clean layer direction | Minor helper clones or localized high-`Ce` orchestrators; zero upward leaks | Foundation modules importing `api/cli/ui`, unstable high-`Ca` hubs ($Ca \ge 5, I \ge 0.7$) | Active circular import cycles, unparseable modules, or prod importing test code |
| **2. Evolutionary Hotspots** (`Cognitive × 90d Churn`) | High-churn modules keep low cognitive nesting (`cog < 20`); low hidden co-change friction | High complexity confined to stable low-churn modules (frozen parsers/adapters) | Active hotspots combining high 90d churn (`>= 5` commits) with deep cognitive nesting (`cog >= 35`) or shotgun co-changes | Multi-hundred-line deeply nested functions modified constantly without modular seams |
| **3. Runtime Stability & State Integrity** | Atomic state transitions, narrow errors, Fail-Closed guards, bounded timeouts, non-blocking async | Isolated missing timeouts in offline CLI scripts; broad `except` logs & degrades safely | Unlogged silent `None`/`[]` error disguise, sync lock/file I/O inside `async` helpers, partial-failure resource leaks | Bare `except: pass`, Fail-Open auth guards (`return True`), shared mutable class/default state, mid-flight state corruption |
| **4. Test Effectiveness** (`Prod ↔ Test` Pairing) | All high-`Ca` hubs have direct tests killing counterfactual branch/error mutations + green run | Happy-path assertions solid; 1–2 secondary modules or negative rollback branches under-tested | High-`Ca` hubs only indirectly reached (`INDIRECT_ONLY`), heavy mock-call-only tests, or high skip ratio | `0` tests, failing suite, zero-assertion hollow tests, tautological `x == x`, or `UNREACHABLE` core hubs |

---

## 2. Track-B Paired Semantic Checklist (3 High-Leverage Probes)

For every entry in `[Mandatory Deep-Read Queue]`, inspect the module **together with** its `callers`/`callees` and `paired_tests`:

1. **Boundary & Contract Honesty (`Caller <-> Hub <-> Callee`)**:
   - Trace error/empty return values across the call edge: if `callee` catches an error and returns `[]` or `None`, does `caller` mistake infrastructure failure for "0 items found" and persist a false-clean state?
   - If `co_changed` lists a frequent co-modified partner without a direct import, check for duplicated constants/schemas that drift if one side is forgotten.
2. **Rollback, Cancellation & Async Hygiene**:
   - Check multi-step operations (allocate resource / increment quota -> validate / execute -> persist): if step 2 raises or `asyncio.CancelledError` (`BaseException`) arrives, is step 1 cleaned up or rolled back?
   - Check `async def` methods calling synchronous helper methods that acquire `threading.Lock` or perform blocking disk/subprocess I/O on the event loop.
3. **Counterfactual Mutation Probe (`Module <-> Paired Tests`)**:
   - Pick the module's 2 most critical branches/invariants and ask: *"If I deleted this state update or flipped this guard condition, which specific `assert` in `paired_tests` would fail?"* If none, report a shallow-test gap even when line coverage looks green.

---

## 3. Standard Evaluation Report Structure

Keep reports concise, evidence-locked (`file:line`), backed by an explicit verification ledger, and **pair exact metrics with plain developer explanations** — retain `Ca`, `Ce`, `I`, `cog`, `churn`, `INDIRECT_ONLY` alongside an intuitive gloss (e.g., *"`Ca=4(direct)/14(transitive)`（直接被 4 个模块导入、传递波及 14 个文件）· `churn=12`（近 90 天改 12 次）· `cog=86(py_nesting)`（Python 嵌套复杂度，建议 `<25`；非 Python 标 `n/a`）· `INDIRECT_ONLY`（无专属单测）"*):

1. **Executive Scorecard**: Scale (`prod LOC`, `test LOC`, native toolchain/test run result) + 4 Dimension Grades (`Topology`, `Hotspots`, `Stability`, `Testing`) + 2-sentence synthesis.
2. **`P0` Confirmed Runtime Bugs, Contract Mismatches & False-Green Tests**: Exact `file:line`, failure trigger, blast radius (`Ca`), and root-cause fix.
3. **`P1` High-Priority Stability, Coupling & Test-Depth Gaps**: Exact `file:line` across high-`RiskPriority` hubs/boundaries and missing negative/mutation test cases.
4. **`P2` Evolutionary Hotspot & Complexity Refactoring Seams**: Top `Cognitive × Churn` hotspots worth splitting (explicitly deprioritizing frozen low-churn files).
5. **Verified Core Ledger & Objective Residual Blind Spots (Mandatory)**:
   - **Verified Core Ledger**: Table/list of 100% of Mandatory Deep-Read Queue modules + paired tests inspected and their concrete verdicts;
   - **Objective Residual Blind Spots**: Language toolchains not installed locally, live concurrency/load stress, or external service contracts that cannot be verified from offline source alone.
