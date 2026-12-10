---
name: agent-data-and-bench-guard
description: >-
  Audits and hardens Agent-facing case/evidence contracts, code/patch/log truncation
  envelopes, dataset/audit ledgers, and blind evaluation benchmarks (面向 Agent 的案件/证据契约文档、
  批量数据审计台账与确定性证据契约、评测统计报表分母与差值勾稽核验、代码与日志截断信封、数据集流水线与盲测防泄题体检). Activate ONLY when designing or auditing
  Agent case dossiers / deterministic audit ledgers / JSONL-Markdown contracts, building code/diff/log slicers or tool
  output wrappers, constructing or auditing evaluation benchmarks & metric reports (`benchmarks/`, `corpus/`,
  `field_trials/`), or running batch dataset writes across symlinks / untracked directories.
  Do NOT activate for ordinary Web/CLI/backend feature edits, 0-to-1 repository `AGENTS.md`
  bootstrapping or forward architecture design (use `repo-bootstrap-and-design`), 1-to-N
  methodology or problem-class remediation design (use `systemic-design-and-remediation`),
  general codebase quality audits (use `code-health-auditor`), or general Code-to-Spec doc GC
  (use `doc-truth-reconciler`).
---

# Agent Data Contracts & Benchmark Guard (`agent-data-and-bench-guard`)

Prevent YAML/JSONL schema drift, silent code/log truncation (missing omission markers that make cut files look complete), inner code-fence escapes, benchmark answer leakage, stack-frame redaction damage, and symlink data loss across Agent datasets and evaluation suites. *(For 0-to-1 repo bootstrap use `repo-bootstrap-and-design`; for 1-to-N methodology or benchmark-badcase root-cause remediation design use `systemic-design-and-remediation`; for general codebase quality audits use `code-health-auditor`; for Code-to-Spec living architecture doc drift use `doc-truth-reconciler`.)*

---

## Layer 1: Deterministic Pre-Scan (Run Before Auditing or Bulk-Writing Datasets)

Run [agent_data_bench_scan.py](./scripts/agent_data_bench_scan.py) to separate **100% objective `hard_errors`** from **semantic `advisories`**:

> **Exact Script Paths**:
> - Global install: `~/.gemini/config/plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py`
> - Workspace override (if present): `.agents/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py`

```bash
# Full scan (auto-detects contracts, slicers, shell/python writers, data dirs, and benchmarks):
python3 ~/.gemini/config/plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py --root .

# Structured JSON, custom dir names, or strict CI gate (`--errors-only` exits 0 when `hard_errors == 0`, else 1):
python3 ~/.gemini/config/plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py --root . --json
python3 ~/.gemini/config/plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py --root . --mode auto --bench-dirs "<dir1,dir2>" --data-dirs "<dir3>"
python3 ~/.gemini/config/plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py --root . --errors-only
```

### Finding Tiers: `hard_errors` vs `advisories`
- **Deterministic `hard_errors` (`tier: "error"` — MUST reach `0`)**:
  - `unclosed_frontmatter` & `oversized_frontmatter`: Markdown YAML Frontmatter missing closing `---` or exceeding `80` lines.
  - `yaml_backslash_wrap`, `yaml_unquoted_bool_trap`, `yaml_unquoted_colon_trap` & `yaml_unquoted_scalar_trap`: Line-wrapped YAML scalars (`\`), bare `yes/no/on/off`, unquoted mid-value `: ` / `#`, leading-zero octals (`0123`), or float-mangled version strings (`1.10`) outside block scalars (`|`/`>`).
  - `malformed_jsonl_row`, `jsonl_schema_type_drift`, `jsonl_frontmatter_drift` & `broken_artifact_pointer`: Invalid JSONL rows, cross-row field type drift (`int` vs `str`), JSONL-vs-Frontmatter mismatch, or `{path, sha256}` pointers whose file is missing or hash-mismatched.
  - `unclosed_markdown_fence` & `markdown_inner_fence_collision`: Unclosed Markdown code blocks or inner ```` ```lang ```` fences colliding inside a 3-backtick outer fence.
  - `bench_verdict_leak_in_id_or_path` & `bench_provenance_or_oracle_exposed`: Agent-visible benchmark `case_id` / `source_root` / target folder carrying answer suffixes (`_vuln`, `_patched`, `_fixed`, `_reachable`, `_blocked`), `*PROVENANCE*.json` / `*.oracle.json` inside targets, or `oracles` symlinks in run dirs.
  - `cross_dir_symlink_snapshot_blindspot`, `broken_symlink` & `rmtree_dereferenced_symlink_target`: Corpus/target symlinks escaping repo or aliasing canonical benchmark trees, or `shutil.rmtree(p.resolve())` / `rm -rf "$DIR/"` traversing symlinks to wipe real files.
- **Semantic `advisories` (`tier: "advisory"` — Review Spotlights, NOT Blind Gates)**:
  - `json_multiline_escape_bloat`, `oversized_case_markdown` (`> 36 KB`), `markdown_extreme_line_length` (`> 2,000` chars) & `unstructured_large_md_case_dump`.
  - `yaml_dump_missing_width`: `yaml.dump` / `safe_dump` without `width>=1000` (defaults to 80-col wrapping).
  - `envelope_line_range_desync`, `lexicographical_diff_truncation` & `head_slice_without_omission_marker`.
  - `static_code_fence_interpolation`, `raw_decode_without_binary_guard` & `high_entropy_ascii_blob` (large inline Hexdump/Base64 blobs).
  - `bench_parametric_memory_side_channel` (`CVE-*` or GitHub issue/PR/commit URLs in blind benchmarks) & `unsafe_issue_hash_redaction_regex` (`#\d+` without stack-frame guard).
  - `unversioned_corpus_overwrite_risk` & `unguarded_rmtree_symlink_risk`.

---

## Layer 2: Core Engineering Rules (1–7 & 3b)

### 1. Dual-Layer Data Contract (JSONL for Machines + Frontmatter `.md` for Agents)
- **Pitfall**: Pure `.md` tables silently drift in types/nulls; pure `.json`/`.jsonl` escapes multi-line code/logs as `\n`, breaking line-based `read_file(StartLine, EndLine)` and `grep -n`.
- **Standard**: Keep batch state in **JSONL + Pydantic/JSON Schema** as the single source of truth; generate per-case **YAML Frontmatter + Markdown** views and assert 100% field equivalence at build time; store large raw artifacts via verified `{path, sha256, size_bytes}` pointers.

### 2. First-Screen 80-Line Budget & Zero-Wrap YAML Serialization
- **Pitfall**: Oversized headers push content past `L1-L80`; default `yaml.dump` (`width=80`) inserts line breaks; unquoted `yes/no/on/off`, `: `, ` #`, `0123`, or `1.10` corrupt values.
- **Standard**: Keep Frontmatter **`<= 80` lines**; always pass **`width=4096`** to YAML exporters; quote strings containing `: `, `#`, leading zeros, version numbers, or boolean words.

### 3 & 3b. Causal Priority Slicing, Explicit Omission Pointers & Envelope Line-Range Sync
- **Pitfall**: Head-only `lines[:N]` or alphabetical diff caps let `CHANGELOG`/`tests/` or startup `stdout` crowd out `src/` fixes and tail crash/ASan stacks; an outer wrapper claiming `lines="L100-L450"` when the inner slicer stopped at `L299` (`Rule 3b`) makes the model believe `L300-L450` is empty.
- **Standard**:
  - **Diffs & Logs**: Rank **`production src > build/headers > tests/docs`** with `±5` hunk context + enclosing function signature; skip pre-error `stdout` and preserve tail crash/sanitizer/compiler frames.
  - **Omission, Caps & Envelope Sync (`Rule 3b`)**: Keep single-case `.md` views **`<= 36 KB`** and lines **`<= 2,000` chars**; append `... [N lines omitted -> see <path>] ...` whenever anything is cut; set outer wrapper `start_line`/`end_line` to the **actual returned lines**, never the unclamped request.

### 4. Dynamic Code Fences (`max(3, k + 1)`) & Binary / Hexdump Noise Guard
- **Pitfall**: Hardcoded ```` ``` ```` breaks when raw text contains ```` ``` ````; raw binary `.decode(errors="replace")` or multi-KB Base64/Hexdumps waste ~1 token per 2 chars.
- **Standard**: Scan longest backtick run $k$ and wrap with **`"`" * max(3, k + 1)`** (or 128-bit Nonce XML tags in prompts); check first `64` bytes + printable ratio before decoding, and replace binary payloads or large Hexdump/Base64 dumps with a 64-byte header summary + `{path, sha256}` pointer.

### 5. One-Way Blind Benchmark Projection, Safe Redaction & Environment Guardrails
- **Pitfall**: Leaving `_vuln`/`_patched` in `case_id`/`source_root`, leaving `UPSTREAM_PROVENANCE.json` in `targets/`, or keeping `CVE-*` / GitHub issue URLs leaks answers from model memory — while naive `#\d+` redaction destroys `#368 0x7ffd...` crash stack frames, and deleting canonical `oracles/` destroys ground truth.
- **Standard**:
  - Project neutral IDs (`case_001` / `S01-GH`); keep canonical `oracles/` & provenance strictly outside `source_root` (**never** delete canonical `oracles/` — relocate or unlink stray copies/symlinks inside targets/runs!).
  - Scrub `CVE-\d{4}-\d{4,7}` and `github.com/.../(issues|pull|commit)` in blind targets; guard stack frames when scrubbing issue numbers via `r"(?<![A-Za-z0-9_])#(\d+)\b(?!\s*0x[0-9a-fA-F])"`.
  - Isolate Agent-callable **diagnostic trial scripts** from sealed **official grading scripts**, and declare explicit negative environment guardrails (e.g. `build_policy: static_only`, `network: disabled`, `vcs_history: stripped`) so Agents don't burn turns on futile full-repo builds.

### 6. Symlink `realpath` Resolution & Snapshot Verification Before Bulk Writes / Cleanup
- **Pitfall**: Git only tracks symlink strings, not external target files; editing through `.field_trial_runs/.../targets -> benchmarks/targets`, calling `shutil.rmtree(p.resolve())`, or running `rm -rf "$DIR/"` permanently destroys canonical files.
- **Standard**: Check `p.is_symlink()` and `os.path.realpath(p)` before batch writes or cleanup; **unlink symlinks (`p.unlink()`) instead of `rmtree`-ing or editing through them**; require clean `git ls-files` tracking or a verified `manifest.json` / `SHA256SUMS` lock before in-place corpus overwrites.

### 7. Evaluation Metric Report Reconciliation & Polar-Label Exact Match
- **Pitfall**: Computing `round(new - base, 2)` creates `0.01pp` visual mismatches against rounded table cells (`92.28% -> 93.94%` displaying `+1.65%`); bare acronyms (`FDR`/`FPR`) hide shifting denominators; substring checks (`"受影响)" in label`, `"reachable" in status`) misclassify negative polar labels (`"不受影响)"`, `"not_reachable"`).
- **Standard**: Assert display-level delta reconciliation (`round(round(new, 2) - round(base, 2), 2)`), expose explicit plain-language numerator/denominator funnel formulas (`N_total -> N_valid -> N_evaluated`), and classify polar verdict/truth labels strictly via exact set/enum membership (`label in {...}`), never substring `in`.
