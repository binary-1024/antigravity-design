---
name: code-health-auditor
description: >-
  Evaluates project source-code quality, dependency topology & blast radius,
  evolutionary churn hotspots, runtime stability & concurrency reliability, and
  test suite effectiveness via a lean risk cartographer + native toolchains +
  paired semantic audit (项目代码健康度评估、摸底分析仓库代码架构与质量、依赖拓扑与变更热点测绘、运行稳定性审计与单测防回归含金量排查).
  Activate ONLY when asked to evaluate, audit, review, or survey overall codebase or module
  architecture & code quality (`分析一下这个仓库`), diagnose technical debt / stability risks before refactoring, or assess
  test suite effectiveness and hollow tests. Do NOT activate for trivial 1–2 file
  feature/bug edits, 1-to-N methodology or problem-class remediation design (use
  `systemic-design-and-remediation`), repo `AGENTS.md` bootstrapping (use
  `repo-bootstrap-and-design`), living documentation drift cleanup (use
  `doc-truth-reconciler`), or Agent dataset / blind-benchmark contract checks (use
  `agent-data-and-bench-guard`).
---

# Codebase Health, Topology & Test Auditor (`code-health-auditor`)

Evaluate codebases by dividing work strictly by **comparative strengths**:
1. **Lean Risk Cartographer (`code_health_scan.py`, `<=600` LOC)** maps global module dependency topology (`Fan-in` $Ca$ direct/transitive, `Fan-out` $Ce$, Instability $I$, Tarjan cycles), `90-day Git churn × Python nesting complexity` hotspots, deterministic bug guards, and **`Prod ↔ Test` pairing cards**;
2. **Host Native Toolchains (`ruff` / `tsc` / `go vet` / `cargo check` / test runner)** verify language-level types, compiler diagnostics, and live execution when installed;
3. **LLM Semantic & Counterfactual Audit (`Track A` + `Track B`)** inspects **paired call edges** and **`Prod ↔ Test` cards** across 100% of the Mandatory Deep-Read Queue.

> **Explicit Non-Goals**: Do NOT audit formatting/naming style, do NOT spam per-function line-length warnings, and NEVER substitute generic disclaimers for reading the Mandatory Deep-Read Queue.

---

## Step 1: Run Risk Cartographer & Native Toolchains First

Run [code_health_scan.py](./scripts/code_health_scan.py) **before** browsing files manually:

> **Exact Script Paths**:
> - Global install: `~/.gemini/config/plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py`
> - Workspace override (if present): `.agents/skills/code-health-auditor/scripts/code_health_scan.py`

```bash
# 1. Map topology (Ca/Ce/cycles), 90d churn x cognitive complexity, hard guards & paired deep-read queue:
python3 ~/.gemini/config/plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py --root .

# 2. Machine-readable JSON, custom exclusions, or strict CI gate (exit 0=clean, 1=hard_errors, 2=advisories, 3=permission_error):
python3 ~/.gemini/config/plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py --root . --json
python3 ~/.gemini/config/plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py --root . --exclude-dirs "generated,proto" --errors-only
```

- **Reuse Native Toolchains (`Toolchains:` line)**: When `code_health_scan.py` detects installed native tools (`ruff check --select E9,F,B .`, `tsc --noEmit`, `go vet ./...`, `cargo check`, `pytest` / `unittest`), run the fast check/test baseline once in sandbox instead of guessing compiler/type rules by eye.
- **Signal Tiers**:
  - **Deterministic `hard_errors`**: `syntax_parse_error`, `circular_module_dependency` (Tarjan SCC), `prod_imports_test_module`, `unreachable_code`, `mutable_default_argument`, `mutable_class_shared_state`, `bare_or_empty_exception_swallow`, `fail_open_guard_exception`, `blocking_sleep_in_async_fn`, `hollow_test_no_assertions`, `tautological_assertion`.
  - **Actionable `advisories`**: `upward_layer_coupling`, `duplicate_function_clone`, `unused_private_function`, `catching_base_exception_no_reraise`, `broad_exception_silent_fallback`, `blocking_io_in_async_fn`, `fire_and_forget_async_task`, `unclosed_resource_or_lock`, `missing_io_or_subprocess_timeout`, `unchecked_subprocess_exit_code`, `over_mocked_shallow_test`, `skipped_or_xfail_test_debt`, `untested_core_module`, `missing_test_suite`.
  - **Folded Metrics (Zero Alert Spam)**: Structural bloat is summarized once in `[Top Structural Complexity Debt (Python Nesting x 90d-Churn)]` rather than flooding context with per-function warnings.

---

## Step 2: Anti-Complacency Paired Semantic Audit (`Track A` + `Track B`)

> **Anti-Complacency Rule**: `hard_errors = 0` ONLY means zero syntax-level anti-patterns. You **MUST** inspect 100% of `[Mandatory Deep-Read Queue]` (partitioning across parallel `research` subagents when `> 6` files).

- **Track A · Verify Flagged `hard_errors` & `advisories` (`Architecture` / `Reliability` / `Testing`)**:
  - Read `file:line` slices around flagged defects to confirm root causes (e.g., extract shared contracts downward to break cycles; narrow `except` clauses and enforce Fail-Closed `False` returns).
- **Track B · 100% Deep-Read of Core Hubs, Churn Hotspots, Stateful Boundaries & Paired Cards**:
  Every item in `[Mandatory Deep-Read Queue]` comes from complementary channels (**`core_hub` / `churn_hotspot`**: high `Fan-in` domain hubs or high-churn modules even with `0` system calls; **`stateful_boundary`**: locks, async streams, subprocesses, I/O, auth) and includes `callers -> callees`, `co_changed`, and `paired_tests`. Inspect them **in pairs**:
  1. **Cross-Module Contract Alignment (`callers <-> hub <-> callees` & `co_changed`)**: Do callers misinterpret `None` / `[]` / partial results returned on timeout or error as valid "empty business data"? Are retry/idempotency and path/unit assumptions consistent across the boundary?
  2. **Mid-Flight Failure, Cancellation & Concurrency Safety**: If step 2 of a multi-step side effect (network/disk/quota/lock) raises or receives `CancelledError`, are resources/quotas rolled back cleanly? Does `async def` acquire sync `threading.Lock` or perform sync file I/O via helper methods?
  3. **Counterfactual Mutation Audit (`module <-> paired_tests`)**: Open the module alongside its `paired_tests` (if `UNREACHABLE` or `INDIRECT_ONLY`, flag the coverage gap) and ask: *"If a core state mutation or guard condition in this module were deleted or inverted, would an existing `assert` fail? Are malformed inputs and failure rollbacks tested?"*

---

## Step 3: Evidence-Locked Report & Verified Core Ledger

- Load [Audit Rubric & Report Template](./references/audit-rubric-and-report.md) when producing a full codebase scorecard or refactoring roadmap.
- **Pair Exact Metrics with Plain Engineering Explanations**: Keep exact metric values (`Ca`, `Ce`, `I`, `cog`, `churn`, `INDIRECT_ONLY`) **and** immediately attach a plain-language developer gloss (e.g., *"`Ca=4(direct)/14(transitive)`（被 4 个模块直接导入、全链路波及 14 个文件）· `churn=12`（近 90 天改过 12 次）· `cog=86(py_nesting)`（Python 嵌套复杂度，建议 `<25`；非 Python 标 `n/a`）· `INDIRECT_ONLY`（无专属单测，仅上层顺带覆盖）"*).
- Prioritize findings into **`P0` (Confirmed Runtime Bug / Contract Mismatch / False-Green Test)**, **`P1` (High-Blast-Radius Coupling / Stability & Coverage Gaps)**, and **`P2` (Cognitive × Churn Structural Debt)** with exact `file:line` citations.
- **Verified Core Ledger + Objective Blind Spots (No Performative Disclaimers)**:
  - List **every core hub, boundary module, and test pair actually inspected** with its verdict (`Verified Core Ledger`);
  - Under `Objective Residual Blind Spots`, list **only** what offline source inspection genuinely cannot verify (e.g., unexecuted load/race stress, live external APIs, C/C++ memory sanitizers when toolchains are absent) — **never dump unread core source files into a disclaimer**.
- When asked to **fix** issues, repair root causes, add behavioral + negative-branch assertions (**never** delete or weaken valid tests), and re-run `code_health_scan.py --root . --errors-only` plus native tests to confirm `hard_errors = 0`.
