---
name: doc-truth-reconciler
description: >-
  Full-repository code-to-documentation truth reconciliation and garbage collection
  (全仓文档账实核对、清理过期文档/废弃方法论、里程碑封板文档体检、规划前防投毒清查).
  Activate when reconciling stale docs against codebase ground truth, purging
  append-only contradictions or abandoned paradigms, auditing `L3` evaluation /
  roadmap / `STATUS.md` drift before next-step planning, closing out a milestone,
  or onboarding an existing repository (`reconcile stale docs`, `doc GC`, `audit doc drift`).
  Do NOT activate for trivial 1-file code edits or initial feature ambiguity clarification.
---

# Documentation Truth Reconciler & GC (`doc-truth-reconciler`)

Eliminate **context poisoning** across all 5 documentation shadow layers (`L1` entry rules, `L2` design specs, `L3` evaluation/roadmap/status summaries, `L4` subdir READMEs & config templates, `L5` `.agents/skills/`) by combining a **zero-dependency deterministic code-truth scanner** with a **structured 4-dimensional semantic audit**.

> **Relationship to Incremental Sync (`design-sync-governance`)**:
> - **Incremental per-PR rules** keep core `01..05` contracts synced during daily feature turns.
> - **`doc-truth-reconciler`** is the **periodic full-repo GC & audit** run at milestone closeout, after paradigm shifts, before roadmap/next-step planning, or when onboarding legacy repos.

---

## Layer 1: Deterministic Ground-Truth Pre-Scan (Always Run First)

Never rely on conversational memory or partial file sampling to spot dead paths, renamed functions, or stale `L3` summaries. Run [doc_truth_scan.py](./scripts/doc_truth_scan.py) first:

> **Exact Script Paths**:
> - Global plugin install: `~/.gemini/config/plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py`
> - Workspace override (if present): `.agents/skills/doc-truth-reconciler/scripts/doc_truth_scan.py`

1. **Check recent architectural shifts (`git log`) to identify abandoned route terms** (e.g., `tree-sitter`, `legacy-rpc`, dropped libraries):
   ```bash
   git log --oneline -n 25
   ```
2. **Execute the 5-layer deterministic truth scan** (pass `--deprecated-terms <comma_list>` whenever abandoned paradigms exist):
   ```bash
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py --root .
   # Machine-readable full report when triaging many findings:
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py --root . --deprecated-terms "<term1,term2>" --json
   # Auto-generate or refresh exact `L<start>-L<end>` Section Line Maps on >40KB docs:
   python3 ~/.gemini/config/plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py --root . --sync-toc
   ```

What `doc_truth_scan.py` pinpoints in ~1 second (zero LLM tokens):
- **5-Layer Inventory**: Counts and lists every `L1..L5` asset so peripheral shadow docs are never skipped.
- **`stale_l3_doc` (Top Context-Poisoning Hazard)**: Flags `L3` evaluation, methodology, QA, and roadmap docs lagging behind subsequent `src/` commits.
- **`dead_path` & `line_anchor_oob`**: Flags broken Markdown links, missing backtick module paths, and out-of-bounds `#Lxx` line anchors (with nearest-path candidates).
- **`phantom_symbol`**: Cross-checks inline function calls (`fn()`), multi-segment identifiers, and repo CLI flags against AST/regex code definitions and suggests `close_matches` rename candidates.
- **`blame_append_only_skew`**: Uses intra-file `git blame` commit-rank gaps to spotlight early normative sections left untouched while late milestone/changelog sections were appended.
- **`deprecated_term_leak`**: Flags abandoned paradigm keywords appearing outside `Changelog` / `[历史方案 / 已废弃]` scopes.
- **`missing_large_doc_toc` & `stale_large_doc_toc` (`> 40 KB` Living Docs)**: Flags large Markdown docs exceeding the host `46 KB` single-read cap that lack an accurate `<!-- agy-toc:start -->` Section Line Map (pass `--sync-toc` to refresh exact `L<start>-L<end>` anchors so edits take 2 targeted reads instead of blind pagination; split docs `> 100 KB` by subdomain).

---

## Layer 2: Scale-Aware 4-Dimensional Semantic Reconciliation

### Scale Partitioning (Prevent Auditor Context Rot)
- **`<= 6` doc assets**: Inspect flagged hotspots and reconcile directly in the main session.
- **`> 6` doc assets**: Partition read-only semantic inspection across `invoke_subagent(TypeName="research")` slices by layer (`Slice A: L1_rules + L5_agent_skills`, `Slice B: L2_design`, `Slice C: L3_eval_roadmap + L4_sub_readme_cfg`), then consolidate edits cleanly (or use `/swarm` with disjoint file ownership for bulk rewrites across 10+ docs).

### Mandatory Three-Way Truth Triage (Never Blindly Erase Unbuilt Specs!)
Code is the single source of truth for **Implemented Reality**, not necessarily all **Intended Requirements**. Whenever a doc describes a module, endpoint, invariant, or check missing from `src/`, classify it into one of **3 buckets** before editing:

| Bucket | Evidence Pattern | Required Action |
| :--- | :--- | :--- |
| **1. Superseded / Deprecated** | `git log` or newer code/sections show the design moved to a new mechanism (e.g., replaced AST callgraph with `Agent + rg`, or tightened M16 filter rules) | **In-place overwrite** the stale body text immediately. If rationale history matters, move a brief note under `## 变更记录` or tag `[历史方案 / 已废弃]`. |
| **2. Planned / Unimplemented** | Valid future milestone or deferred subsystem (e.g., unbuilt console store / API routes) | Keep the design, **never present it as active**, and add explicit **`[设计预留 / 待实装]`** (`[Planned / Unimplemented]`) badges on the section heading and index references. |
| **3. Suspected Code Gap / Regression** | Doc states a required active security/business invariant with no deprecation record, yet code lacks it | **NEVER silently delete the doc requirement** to match incomplete code. Report it explicitly under **`[账实冲突：疑似实现缺失，待人工拍板]`** for user confirmation. |

### Four Semantic Audit Dimensions
1. **Purge Intra-Document Append-Only Contradictions**:
   - Compare late milestone sections / `Changelog` entries against early normative sections (`§1..§N`), especially every `blame_append_only_skew` hotspot. Rewrite superseded early clauses **in place** so the document reads as a single coherent current contract.
2. **Purge Resurrected / Deprecated Paradigms**:
   - Remove active-voice references to abandoned tools, architectures, or heuristics across `L1..L5` unless explicitly isolated inside a `[历史方案 / 已废弃]` / `Changelog` historical note.
3. **Isolate Planned vs. Implemented Capabilities**:
   - Badge every unbuilt path, symbol, CLI flag, or API route with `[设计预留 / 待实装]` (`[Planned / Unimplemented]`) so neither future sessions nor `doc_truth_scan.py` confuse blueprints with live code.
4. **Refresh `L3` Evaluation, Pain-Point & `STATUS.md` Anchors**:
   - Move bottlenecks already solved in recent commits out of "Current Pain Points / Bottlenecks" into "Resolved / Closed" (`已闭环`).
   - Re-verify module counts, test counts, coverage metrics, and commit SHA anchors against real command outputs (`git rev-parse --short HEAD`, test runner output).

---

## Layer 3: Re-Scan Verification & Optional Anti-Regression Gate

1. **Zero-Defect Re-Scan**:
   Re-run `doc_truth_scan.py --root .` (with the same `--deprecated-terms`) and confirm **`active_findings=0`** (properly badged `[设计预留 / 待实装]` and `Changelog` / `[历史方案 / 已废弃]` items appear under `exempted_findings`).
2. **Concise Reconciliation Ledger**:
   Summarize changes by category (`原地覆写冲突条款` / `修复幽灵符号与死路径` / `标注 [设计预留 / 待实装]` / `刷新 L3 评估与指标` / `待人工裁决的疑似实现缺失`).
3. **Optional Test-Suite Lock-In**:
   When the repository has an automated test suite (`pytest`, `unittest`, `vitest`) and high-risk deprecated terms or contract tables exist, offer or add lightweight regression assertions (`test_*_doc_sync.py`) locking out resurrected legacy terms and phantom entrypoints.
