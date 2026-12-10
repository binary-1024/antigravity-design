---
name: doc-truth-reconciler
description: >-
  Full-repository code-to-documentation truth reconciliation and garbage collection
  (全仓文档账实核对、核查当前项目进展与文档状态漂移、清理过期文档/废弃方法论、里程碑封板文档体检、规划前过期文档清查).
  Activate ONLY when reconciling stale docs against codebase ground truth, purging
  append-only contradictions or abandoned paradigms, auditing current project progress vs `L3` evaluation /
  roadmap / `STATUS.md` drift before next-step planning, closing out a milestone,
  or onboarding an existing repository's docs (`reconcile stale docs`, `doc GC`, `audit doc drift`).
  Do NOT activate for trivial 1-file code edits, initial feature ambiguity clarification,
  0-to-1 repository `AGENTS.md` bootstrapping or forward system design (use `repo-bootstrap-and-design`),
  1-to-N methodology or problem-class bug remediation design (use `systemic-design-and-remediation`),
  source-code quality / test effectiveness audits (use `code-health-auditor`),
  or Agent dataset/slicer/blind-benchmark audits (use `agent-data-and-bench-guard`).
---

# Documentation Truth Reconciler & GC (`doc-truth-reconciler`)

Eliminate **stale-doc context drift** across all 5 documentation layers (`L1` entry/subdir rules, `L2` design specs, `L3` evaluation/roadmap/status summaries, `L4` subdir READMEs & config templates, `L5` skill docs) with a strict **Static-vs-Semantic Split**: Python computes exact AST/Git facts, and the Agent performs semantic 3-way triage. *(For 0-to-1 repo bootstrap or forward design use `repo-bootstrap-and-design`; for 1-to-N methodology or root-cause remediation design use `systemic-design-and-remediation`; for source-code architecture/reliability/test evaluation use `code-health-auditor`; for Agent dataset contracts, code/log slicers, or blind benchmarks use `agent-data-and-bench-guard`.)*

---

## Layer 1: Deterministic Ground-Truth Pre-Scan (Always Run First)

Run [doc_truth_scan.py](./scripts/doc_truth_scan.py) before reading docs manually:

> **Exact Script Paths**:
> - Global install: `~/.gemini/config/plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py`
> - Workspace override (if present): `.agents/skills/doc-truth-reconciler/scripts/doc_truth_scan.py`

1. **Inspect recent commits (`git log --oneline -n 25`)** to spot abandoned route/library terms (e.g., `tree-sitter`, `legacy-rpc`).
2. **Run the 5-layer scanner** (pass `--deprecated-terms` when abandoned paradigms exist):
   ```bash
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py --root .
   # Structured report separating `hard_errors` vs semantic `advisories`:
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py --root . --deprecated-terms "<term1,term2>" --json
   # Refresh exact `L<start>-L<end>` header Section Line Maps (`L1-L50`) on >40KB docs:
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py --root . --sync-toc
   ```

### Finding Tiers: `hard_errors` vs `advisories` (Never Make Dummy Edits!)
`doc_truth_scan.py` separates findings into two distinct tiers:
- **Deterministic `hard_errors` (`tier: "error"` — MUST reach `0`)**:
  - `dead_path` & `line_anchor_oob`: Broken Markdown links, missing local module/script paths (including fenced shell commands), or out-of-bounds `#Lxx` anchors.
  - `phantom_symbol` (explicit calls `fn()` & repo CLI `--flags`): Cross-checked against AST/declaration symbols (ignoring string literals in tests/comments so negative sync tests never blind the scanner).
  - `deprecated_term_leak`: Abandoned paradigm terms appearing outside `Changelog` / `[历史方案 / 已废弃]` scopes.
  - `missing_large_doc_toc` & `stale_large_doc_toc`: Living docs `>= 40 KB` lacking an up-to-date `<!-- agy-toc:start -->` Section Line Map (`> 100 KB`: split by subdomain).
- **Semantic `advisories` (`tier: "advisory"` — Reading Spotlights, NOT Blind Gates)**:
  - `blame_append_only_skew`: Tail milestone/changelog section updated while **zero** normative body sections were updated in recent commits. Inspect those early sections for contradictions — **if an early section is still 100% accurate, leave it untouched (never make no-op edits just to advance `git blame`)**.
  - `stale_l3_doc`: `L3` evaluation/status/roadmap docs lagging behind subsequent code commits.
  - Bare prose identifier hints (`snake_case` / `PascalCase` without `()` in normative docs): Verify against renames; legitimate external SDK/metric fields need no change or may carry `[外部字段 / 示例]`.

---

## Layer 2: Scale-Aware 4D Audit & Three-Way Truth Triage

- **Scale Partitioning**: Reconcile `<= 6` doc assets directly; for `> 6` doc assets, fan out read-only inspection across `research` subagents by layer (`L1+L5`, `L2`, `L3+L4`) before editing.
- **Mandatory Three-Way Truth Triage (Never Erase Unbuilt Requirements!)**:
  Code is ground truth for **Implemented Reality**, not all **Intended Requirements**. Classify every doc-vs-code gap before editing:

| Bucket | Evidence Pattern | Required Action |
| :--- | :--- | :--- |
| **1. Superseded / Deprecated** | `git log` or newer sections show the design moved to a new mechanism | **Overwrite in place** in `§1..§N` (optionally log 1 line under `## 变更记录` or `[历史方案 / 已废弃]`). |
| **2. Planned / Unimplemented** | Deferred milestone or future module explicitly planned for later | Preserve the spec and add **`[设计预留 / 待实装]`** (`[Planned / Unimplemented]`) on the heading or item. |
| **3. Suspected Code Gap / Regression** | Doc states an active business/security requirement with **no** deprecation record or future-milestone deferral, yet code lacks it | **NEVER delete or downgrade to `[待实装]` silently!** Keep the requirement intact in the doc (or annotate `[账实冲突：疑似实现缺失，待人工拍板]`) and surface it prominently to the user. |

- **Refresh `L3` Summaries & Metrics**: Move solved pain points out of active bottleneck lists into `已闭环`, and re-verify module/test counts and commit anchors from real command output.

---

## Layer 3: Post-Reconciliation Verification

1. **Zero Hard-Error Gate**: Re-run `doc_truth_scan.py --root . --errors-only` (with the same `--deprecated-terms`) and confirm **`hard_errors=0`** (and `active_findings=0` once stale `L3` docs and true append-only conflicts are resolved).
2. **Reconciliation Ledger**: Report changes grouped by `原地覆写冲突条款` / `修复幽灵符号与死路径` / `标注 [设计预留 / 待实装]` / `刷新 L3 指标` / **`[账实冲突：疑似实现缺失，待人工拍板]`**.
3. **Optional Sync Test**: Where appropriate, add lightweight `test_*_doc_sync.py` assertions guarding high-risk contract tables.
