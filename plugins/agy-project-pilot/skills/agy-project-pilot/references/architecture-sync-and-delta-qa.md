# 5-Stage Design Governance, Root-Cause ADR & Post-Feature Delta QA

Load this runbook when starting a **0-to-1 / multi-milestone system**, establishing **Design-Before-Code governance**, recording **architectural / root-cause decisions**, or executing a **post-feature differential review (Delta QA)**.

---

## 1. Five-Stage Design-Before-Code & Walking Skeleton (`0 -> 1` Systems)

For non-trivial new systems or major subsystem rewrites, never jump straight into scattered module coding. Scaffold the design suite via `init_agy_project.py --with-design-suite` and enforce this sequence:

```text
docs/
├── STATUS.md                          # Compact session anchor (< 80 lines): Goal, Current Milestone, Next 3 Actions
└── design/
    ├── README.md                      # Suite index + Same-Turn Propagation Matrix
    ├── 01-feasibility-analysis.md     # Constraints, build vs no-build trade-offs, tool fallbacks, risks
    ├── 02-architecture-design.md      # Module boundaries, lifecycle phases, state machines, hard invariants
    ├── 03-solution-design.md          # Core algorithms, protocols, edge-case & failure handling
    ├── 04-detailed-dev-design.md      # Exact file paths, data schemas, function signatures, CLI/config flags
    └── 05-verification-design.md      # Unit/integration/benchmark matrix (minimal/realistic/malformed) & Done Contract
```

### Execution Discipline
1. **Multi-Pass Blueprint Review**: Audit `01..05` for internal consistency, extensibility, and failure modes *before* writing production modules.
2. **Walking Skeleton (`M0`) First**: Implement the thinnest end-to-end runnable pipeline (`M0`) to prove module wiring and contracts, then deepen individual modules iteratively (`M1..Mn`).
3. **Same-Turn Living Sync & In-Place Overwrite Rule (Zero Append-Only Rot)**:
   Code and design docs must never drift, and **early normative sections must never contradict late milestone sections**:
   - **Overwrite In Place**: Whenever implementation findings or architectural shifts supersede an earlier rule/signature, **update and replace the normative body clause in place** (`§1..§N`) in addition to appending a dated `## 变更记录 (Changelog)` note — **never** leave obsolete rules standing in early sections while merely appending a new `## Mn Update` section at the bottom.
   - **Explicit Planned Isolation**: Any designed module, endpoint, or config not yet implemented in `src/` MUST carry an explicit **`[设计预留 / 待实装]`** (`[Planned / Unimplemented]`) badge so future sessions never mistake blueprints for live code.
   - **Propagation Chain**:
     - Scope / environment / constraint change -> `01` -> `02..05`
     - Module boundary / state transition change -> `02` -> `03..05`
     - Algorithm / fallback / heuristic change -> `03` -> `04..05`
     - File path / schema / signature / CLI flag change -> `04` -> `05`
     - Test tier / benchmark gate change -> `05`
4. **Compact Recovery Anchor (`docs/STATUS.md`)**: Update `docs/STATUS.md` at the end of every milestone so `/compact` or parallel sessions recover full context in a single file read without re-reading all design docs.

---

## 2. Five-Part Root-Cause & Decision Protocol (Zero Point-Fixes)

Whenever diagnosing a non-trivial bug, design flaw, or unexpected benchmark failure, **never ship a narrow single-case band-aid (point-fix)**. Structure both your analysis and any recorded ADR / decision log in 5 parts:

1. **问题是什么（Problem）**：一句话精确陈述失效现象或能力缺口（附 `file:line` 或复现输出）。
2. **背景与触发路径（Context）**：在推进什么目标/功能、什么输入条件下暴露了该问题。
3. **定性与共性场景抽象（Class of Issue）**：判断它是孤立笔误，还是一类共性场景（如：非登录子 Shell 环境缺失、异步上下文断链、空集合/极端规模边界、跨进程竞争）？归纳出触发此类问题的通用条件。
4. **通用解决方案（Systemic Fix）**：在架构/契约/公共基础设施层一次性根治这一类场景，并自查是否引入新的耦合或特判硬编码。
5. **实测与回归效果（Verified Impact）**：给出修复前后的单测、覆盖率或基准对比证据。

---

## 3. Post-Feature Differential Review Gate (Delta QA)

Passing tests at a single point in time can hide localized coverage drops, untested branches, silent behavior regressions, or doc drift. Before closing out a milestone or merging a major feature:

1. **Multi-Session & Git Diff Audit**:
   - Run `git status --short` and `git log -n 3 --oneline` first to detect concurrent commits from any parallel user session (never overwrite sibling work).
   - Verify **Assertion Integrity**: `removed_asserts <= added_asserts` across test files, and zero newly added `skip` / `xfail` masks.
   - Verify **Design Sync**: Any behavior/signature change under `src/` has matching updates in `docs/design/` (if used) and `docs/STATUS.md`.
2. **Branch & Edge-Tier Coverage Check**:
   - Check line **and branch** coverage on newly touched modules (`pytest --cov --cov-branch`, `vitest --coverage`, `go test -cover`), covering `minimal`, `realistic`, and `malformed/degraded` inputs.
3. **Milestone Closeout Full-Repo Truth Audit (`doc-truth-reconciler`)**:
   - At milestone closeout, after paradigm shifts, or before roadmap planning, run sibling skill [`doc-truth-reconciler`](../../doc-truth-reconciler/SKILL.md) (`doc_truth_scan.py --root .`) across all 5 doc layers (`L1..L5`) to purge stale `L3` evaluation/pain-point summaries, phantom symbols, and append-only contradictions.
4. **A/B Baseline Regression Check (When Benchmarks Exist)**:
   - Compare accuracy, pass rate, latency, and step/token cost against the previous milestone baseline to confirm zero silent regressions.
