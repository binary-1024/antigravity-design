#!/usr/bin/env python3
"""Zero-Dependency Agent Data Contract & Benchmark Guard Scanner (`agent_data_bench_scan.py`).

Layer-1 deterministic + AST scanner for `agent-data-and-bench-guard`:
Separates findings into two strict severity tiers so heuristics never force blind edits:
  - `tier: "error"` (`hard_errors` — 100% deterministic violations):
      * `unclosed_frontmatter` / `oversized_frontmatter` (> 80 lines)
      * `yaml_backslash_wrap` / `yaml_unquoted_bool_trap` / `yaml_unquoted_colon_trap` / `yaml_unquoted_scalar_trap`
      * `malformed_jsonl_row` / `jsonl_schema_type_drift` / `jsonl_frontmatter_drift` / `broken_artifact_pointer`
      * `unclosed_markdown_fence` / `markdown_inner_fence_collision`
      * `bench_verdict_leak_in_id_or_path` / `bench_provenance_or_oracle_exposed`
      * `cross_dir_symlink_snapshot_blindspot` / `broken_symlink` / `rmtree_dereferenced_symlink_target`
  - `tier: "advisory"` (`advisories` — review spotlights for context-aware Agent triage):
      * `json_multiline_escape_bloat` / `oversized_case_markdown` / `markdown_extreme_line_length` / `unstructured_large_md_case_dump`
      * `yaml_dump_missing_width`
      * `envelope_line_range_desync` / `lexicographical_diff_truncation` / `head_slice_without_omission_marker`
      * `static_code_fence_interpolation` / `raw_decode_without_binary_guard` / `high_entropy_ascii_blob`
      * `bench_parametric_memory_side_channel` / `unsafe_issue_hash_redaction_regex`
      * `unversioned_corpus_overwrite_risk` / `unguarded_rmtree_symlink_risk`

Compatible with Python 3.9+ standard library only (zero third-party packages).
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterator

IGNORE_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".hypothesis",
    ".tox",
    "dist",
    "build",
    "out",
    ".next",
    ".nuxt",
    ".idea",
    ".vscode",
    ".upstream_cache",
    "studio_bundles",
    ".baselines",
}

RUN_HISTORY_DIRS = {".runs", "_runs", ".field_trial_runs", ".eval_runs"}

DEFAULT_BENCH_DIR_NAMES = {
    "benchmarks",
    "vulhub_benchmarks",
    "field_trials",
    "corpus",
}

DEFAULT_CORPUS_DIR_NAMES = {
    "data",
    "case_docs",
    "cases",
    "datasets",
}

CASE_DOC_DIR_HINTS = {
    "data",
    "case_docs",
    "cases",
    "datasets",
    "corpus",
    "dossiers",
    "benchmarks",
    "vulhub_benchmarks",
    "field_trials",
}

LIVING_DOC_NAMES = {
    "readme.md",
    "skill.md",
    "agents.md",
    "claude.md",
    "status.md",
    "changelog.md",
}

LOCK_AND_INDEX_JSON_NAMES = {
    "package-lock.json",
    "composer.lock",
    "npm-shrinkwrap.json",
    "snapshot.json",
    "binding.json",
    "compile_commands.json",
    "pyrightconfig.json",
    "tsconfig.json",
}

CI_OR_TOOL_YAML_NAMES = {
    "pnpm-lock.yaml",
    "pnpm-workspace.yaml",
    ".gitlab-ci.yml",
    "mkdocs.yml",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
    ".pre-commit-config.yaml",
    "taskfile.yml",
    "taskfile.yaml",
    "goreleaser.yml",
    "goreleaser.yaml",
    ".golangci.yml",
    ".golangci.yaml",
    ".readthedocs.yaml",
    ".readthedocs.yml",
}

YAML_KEY_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$")
YAML_BLOCK_INDICATOR_RE = re.compile(r"^[|>][+-]?\d*\s*(?:#.*)?$")
YAML_BARE_BOOL_RE = re.compile(r"^(yes|no|on|off|Yes|No|On|Off|YES|NO|ON|OFF)$")
YAML_TRAILING_COMMENT_RE = re.compile(r"\s+#.*$")
YAML_PROSE_KEYS = {
    "title",
    "summary",
    "synopsis",
    "description",
    "reason",
    "error",
    "frame",
    "note",
    "subject",
    "detail",
}
YAML_VERSION_KEYS = {"version", "schema_version", "contract_version", "spec_version", "api_version"}

PSEUDO_YAML_BULLET_BOOL_RE = re.compile(
    r"^\s*-\s+([A-Za-z0-9_.-]+)\s*:\s*(yes|no|on|off)\s*$",
    re.IGNORECASE,
)
FENCE_LINE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})([^\n`]*)$")

HEXDUMP_ROW_RE = re.compile(
    r"^\s*[0-9a-fA-F]{4,8}:?\s+(?:[0-9a-fA-F]{2,4}\s+){6,}[0-9a-fA-F]{2,4}"
)
LONG_HEX_OR_B64_LINE_RE = re.compile(r"^[A-Za-z0-9+/]{64,80}={0,2}$")
INLINE_MASSIVE_BLOB_RE = re.compile(r"(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/]{1024,}={0,2}(?![A-Za-z0-9+/=_-])")
SHA256_HEX_RE = re.compile(r"^(?:sha256:)?([0-9a-fA-F]{64})$")

VERDICT_LEAK_RE = re.compile(
    r"(?:^|[-_/])(vuln|vulnerable|patched|fixed|safe_host|safe_blocked|"
    r"not_reachable|reachable|blocked|exploitable|verified|insufficient|"
    r"false_positive|true_positive)(?:$|[-_/.])",
    re.IGNORECASE,
)

PROVENANCE_OR_ORACLE_FILE_RE = re.compile(
    r"(^upstream_provenance\.json$|\.oracle\.json$|^oracle\.json$|^ground_truth.*\.(?:json|ya?ml|md)$)",
    re.IGNORECASE,
)

CVE_ID_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE)
GH_SIDE_CHANNEL_URL_RE = re.compile(
    r"https?://github\.com/[^\s\"')>]+/(?:issues|pull|commit|security/advisories)[^\s\"')>]*",
    re.IGNORECASE,
)

UNTRUSTED_VAR_HINT_RE = re.compile(
    r"(patch|diff|log|stdout|stderr|snippet|quote|content|body|reason|remediation|note|raw|code|payload)",
    re.IGNORECASE,
)
LINE_ARRAY_TARGET_HINT_RE = re.compile(
    r"(lines|splitlines|log_lines|err_lines|diff_lines|hunks|frames)",
    re.IGNORECASE,
)
TEXT_BUFFER_TARGET_HINT_RE = re.compile(
    r"(err|error|stderr|stdout|comp_err|comp_diag|body|content|patch|diff|log|response|result|"
    r"output|trace|traceback|stack|crash|asan|msan|ubsan|sanitizer|diag)",
    re.IGNORECASE,
)
SYMBOLIC_CAP_NAME_RE = re.compile(
    r"(max_|_max|limit|cap|budget|head_|top_|trunc)",
    re.IGNORECASE,
)
OMISSION_LITERAL_RE = re.compile(
    r"(omitted|truncated|\.\.\.\s*\[|see\s+[<\w./{]|lines\s+dropped|bytes\s+dropped)",
    re.IGNORECASE,
)
CAUSAL_ANCHOR_LITERAL_RE = re.compile(
    r"(AddressSanitizer|MemorySanitizer|UndefinedBehaviorSanitizer|Traceback|Caused by:|SUMMARY:)",
)
ISSUE_HASH_REGEX_RE = re.compile(r"(?<!issue\s)(?<!pull\s)(?<!pr\s)(?<!gh-)#(?:\(\s*)?(?:\\d|\[0-9)")
RMTREE_DANGER_VAR_RE = re.compile(
    r"(target|corpus|case|dataset|bench|trial|work|run|out_dir|dest)",
    re.IGNORECASE,
)
SHELL_RMTREE_SLASH_RE = re.compile(
    r"""^\s*rm\s+-[A-Za-z]*r[A-Za-z]*\s+(?:--\s+)?["']?\$(?:\{[A-Za-z_][A-Za-z0-9_]*\}|[A-Za-z_][A-Za-z0-9_]*)/["']?(?:\s|$|;)"""
)


@dataclass
class Finding:
    tier: str  # "error" | "advisory"
    law: str
    kind: str
    path: str
    line: int
    target: str
    detail: str


def _rel_posix(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _parse_simple_yaml_scalar(raw_val: str) -> Any:
    val = raw_val.strip()
    if not val or val in ("~", "null", "Null", "NULL"):
        return None
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        inner = val[1:-1]
        return inner.replace('\\"', '"').replace("\\'", "'")
    val_clean = YAML_TRAILING_COMMENT_RE.sub("", val).strip()
    if val_clean in ("true", "True", "TRUE"):
        return True
    if val_clean in ("false", "False", "FALSE"):
        return False
    if val_clean.startswith("[") and val_clean.endswith("]"):
        inner = val_clean[1:-1].strip()
        if not inner:
            return []
        return [_parse_simple_yaml_scalar(part) for part in inner.split(",")]
    if re.fullmatch(r"-?(?:0|[1-9]\d*)", val_clean):
        return int(val_clean)
    if re.fullmatch(r"-?\d+\.\d+", val_clean):
        return float(val_clean)
    return val_clean


def _iter_yaml_active_lines(lines: list[str], start_line_no: int = 1) -> Iterator[tuple[int, str]]:
    """Yield `(line_no, raw_line)` outside YAML literal/folded block scalars (`|` / `>`)."""
    block_parent_indent: int | None = None
    for offset, raw_ln in enumerate(lines):
        lno = start_line_no + offset
        stripped = raw_ln.strip()
        if not stripped:
            continue
        indent = len(raw_ln) - len(raw_ln.lstrip(" \t"))
        if block_parent_indent is not None:
            if indent > block_parent_indent:
                continue
            block_parent_indent = None
        if stripped.startswith("#"):
            continue
        km = YAML_KEY_RE.match(stripped)
        if km and YAML_BLOCK_INDICATOR_RE.match(km.group(2).strip()):
            block_parent_indent = indent
            continue
        if stripped.startswith("- ") and YAML_BLOCK_INDICATOR_RE.match(stripped[2:].strip()):
            block_parent_indent = indent
            continue
        yield lno, raw_ln


def _inspect_yaml_scalar_line(
    rel: str,
    lno: int,
    raw_ln: str,
    findings: list[Finding],
) -> None:
    """Inspect a non-block YAML line for line-wraps and unquoted scalar traps (Law 2)."""
    stripped = raw_ln.strip()
    if raw_ln.rstrip().endswith("\\") and not stripped.startswith("#"):
        findings.append(
            Finding(
                tier="error",
                law="Rule 2 (Frontmatter & YAML)",
                kind="yaml_backslash_wrap",
                path=rel,
                line=lno,
                target=stripped[:60],
                detail="YAML scalar uses trailing '\\' line-wrap; export with width=4096 so single-line grep works.",
            )
        )

    km = YAML_KEY_RE.match(stripped)
    if not km:
        return
    key, raw_val = km.group(1), km.group(2).strip()
    if not raw_val:
        return
    if (raw_val.startswith('"') and raw_val.endswith('"')) or (
        raw_val.startswith("'") and raw_val.endswith("'")
    ):
        return
    if raw_val.startswith(("[", "{", "&", "*", "!")):
        return

    # 1) Unquoted `#<digits>` in prose/summary fields gets silently truncated as a YAML comment
    if key.lower() in YAML_PROSE_KEYS and re.search(r"\s+#\d+\b", raw_val):
        findings.append(
            Finding(
                tier="error",
                law="Rule 2 (Frontmatter & YAML)",
                kind="yaml_unquoted_scalar_trap",
                path=rel,
                line=lno,
                target=f"{key}: {raw_val[:50]}",
                detail="Unquoted '#<id>' in descriptive YAML scalar is silently truncated as a comment; quote the value.",
            )
        )
        return

    val_no_comment = YAML_TRAILING_COMMENT_RE.sub("", raw_val).strip()
    if not val_no_comment:
        return

    # 2) Bare YAML 1.1 boolean word (yes/no/on/off)
    if YAML_BARE_BOOL_RE.match(val_no_comment):
        findings.append(
            Finding(
                tier="error",
                law="Rule 2 (Frontmatter & YAML)",
                kind="yaml_unquoted_bool_trap",
                path=rel,
                line=lno,
                target=f"{key}: {val_no_comment}",
                detail="Unquoted YAML 1.1 boolean word (yes/no/on/off); quote scalar or use true/false.",
            )
        )
        return

    # 3) Unquoted mid-value `: ` breaks YAML mapping parsers (`MappingValuesNotAllowedError`)
    if re.search(r":\s", val_no_comment):
        findings.append(
            Finding(
                tier="error",
                law="Rule 2 (Frontmatter & YAML)",
                kind="yaml_unquoted_colon_trap",
                path=rel,
                line=lno,
                target=f"{key}: {val_no_comment[:50]}",
                detail="Unquoted ': ' inside YAML scalar breaks strict YAML parsers; wrap scalar in quotes.",
            )
        )
        return

    # 4) Leading-zero octal/padded ID (`0123`) or float-truncated version (`1.10`)
    if re.fullmatch(r"0\d+", val_no_comment):
        findings.append(
            Finding(
                tier="error",
                law="Rule 2 (Frontmatter & YAML)",
                kind="yaml_unquoted_scalar_trap",
                path=rel,
                line=lno,
                target=f"{key}: {val_no_comment}",
                detail="Unquoted leading-zero number mutates under YAML 1.1 octal / int coercion; quote string IDs.",
            )
        )
    elif key.lower() in YAML_VERSION_KEYS and re.fullmatch(r"\d+\.\d*0", val_no_comment):
        findings.append(
            Finding(
                tier="error",
                law="Rule 2 (Frontmatter & YAML)",
                kind="yaml_unquoted_scalar_trap",
                path=rel,
                line=lno,
                target=f"{key}: {val_no_comment}",
                detail=f"Unquoted version '{val_no_comment}' coerces to float '{float(val_no_comment)}'; wrap in quotes.",
            )
        )


def _parse_yaml_frontmatter_dict(fm_lines: list[str]) -> dict[str, Any]:
    parsed: dict[str, Any] = {}
    current_list_key: str | None = None
    block_skip_indent: int | None = None

    for idx, raw_ln in enumerate(fm_lines):
        stripped = raw_ln.strip()
        if not stripped:
            continue
        indent = len(raw_ln) - len(raw_ln.lstrip(" \t"))
        if block_skip_indent is not None:
            if indent > block_skip_indent:
                continue
            block_skip_indent = None
        if stripped.startswith("#"):
            continue
        if current_list_key and re.match(r"^\s*-\s+", raw_ln):
            item_str = re.sub(r"^\s*-\s+", "", raw_ln).strip()
            parsed[current_list_key].append(_parse_simple_yaml_scalar(item_str))
            continue
        if raw_ln.startswith((" ", "\t")):
            continue

        current_list_key = None
        m = YAML_KEY_RE.match(raw_ln)
        if not m:
            continue
        key, rest = m.group(1), m.group(2).strip()
        if YAML_BLOCK_INDICATOR_RE.match(rest):
            block_skip_indent = indent
            continue
        if rest == "":
            # Peek next non-empty, non-comment line to distinguish list (`- x`) vs nested dict (`k: v`)
            next_non_empty = ""
            for nxt in fm_lines[idx + 1 :]:
                ns = nxt.strip()
                if ns and not ns.startswith("#"):
                    next_non_empty = nxt
                    break
            if re.match(r"^\s*-\s+", next_non_empty):
                parsed[key] = []
                current_list_key = key
            else:
                block_skip_indent = indent
            continue
        parsed[key] = _parse_simple_yaml_scalar(rest)
    return parsed


def _detect_high_entropy_ascii_blob(lines: list[str]) -> tuple[int, str] | None:
    """Return `(line_no, sample_desc)` if text embeds multi-row Hexdump or Base64 dump blocks (Rule 4)."""
    hexdump_streak = 0
    hexdump_start = 0
    b64_streak = 0
    b64_start = 0

    for idx, ln in enumerate(lines, start=1):
        s = ln.strip()
        if "data:image/" in ln:
            hexdump_streak = 0
            b64_streak = 0
            continue
        if HEXDUMP_ROW_RE.match(ln):
            if hexdump_streak == 0:
                hexdump_start = idx
            hexdump_streak += 1
            if hexdump_streak >= 10:
                return hexdump_start, f"hexdump block (>={hexdump_streak} rows)"
        else:
            hexdump_streak = 0

        if LONG_HEX_OR_B64_LINE_RE.match(s):
            if b64_streak == 0:
                b64_start = idx
            b64_streak += 1
            if b64_streak >= 14:
                return b64_start, f"multiline Base64/hex block (>={b64_streak} lines)"
        else:
            b64_streak = 0

        if len(ln) >= 1024:
            m_blob = INLINE_MASSIVE_BLOB_RE.search(ln)
            if m_blob:
                return idx, f"inline Base64/hex blob ({len(m_blob.group(0))} chars)"
    return None


def _is_test_or_eval_code(rel_posix: str) -> bool:
    parts = rel_posix.split("/")
    if any(p in ("tests", "test", "evals", "fixtures") for p in parts):
        return True
    fname = parts[-1]
    return fname.startswith("test_") or fname.endswith("_test.py")


def _scan_markdown_and_yaml(
    root: Path,
    md_files: list[Path],
    yaml_files: list[Path],
    findings: list[Finding],
) -> dict[tuple[str, str], tuple[Path, dict[str, Any]]]:
    """Check Law 2 (frontmatter <=80 lines, YAML wraps/traps), Law 3 (size/line caps) & Law 4 (fences, entropy)."""
    fm_index: dict[tuple[str, str], tuple[Path, dict[str, Any]]] = {}

    for md_path in md_files:
        rel = _rel_posix(md_path, root)
        try:
            st_size = md_path.stat().st_size
            text = md_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = text.splitlines()
        if not lines:
            continue

        body_start_idx = 0
        fm_dict: dict[str, Any] = {}
        # Frontmatter check: line 1 is `---` followed by YAML key-value or comment
        if lines[0].strip() == "---" and len(lines) >= 2 and (
            YAML_KEY_RE.match(lines[1]) or lines[1].strip().startswith("#")
        ):
            close_idx: int | None = None
            for idx in range(1, len(lines)):
                if lines[idx].strip() in ("---", "..."):
                    close_idx = idx
                    break
            if close_idx is None:
                findings.append(
                    Finding(
                        tier="error",
                        law="Rule 2 (Frontmatter & YAML)",
                        kind="unclosed_frontmatter",
                        path=rel,
                        line=1,
                        target="---",
                        detail="YAML Frontmatter opens on line 1 without a closing '---' delimiter.",
                    )
                )
            else:
                body_start_idx = close_idx + 1
                fm_line_count = close_idx + 1
                if fm_line_count > 80:
                    findings.append(
                        Finding(
                            tier="error",
                            law="Rule 2 (Frontmatter & YAML)",
                            kind="oversized_frontmatter",
                            path=rel,
                            line=close_idx + 1,
                            target=f"{fm_line_count} lines",
                            detail=f"Frontmatter spans {fm_line_count} lines (> 80-line first-screen probe budget).",
                        )
                    )
                fm_slice = lines[1:close_idx]
                for lno, fm_ln in _iter_yaml_active_lines(fm_slice, start_line_no=2):
                    _inspect_yaml_scalar_line(rel, lno, fm_ln, findings)

                fm_dict = _parse_yaml_frontmatter_dict(fm_slice)
                obj_id = str(fm_dict.get("case_id") or fm_dict.get("id") or md_path.stem)
                fm_index[(md_path.parent.as_posix(), obj_id)] = (md_path, fm_dict)

        # Rule 3: Per-case Markdown byte budget (`<= 36 KB`) on case/dossier views
        rel_parts = set(rel.split("/")[:-1])
        is_living_doc = (
            md_path.name.lower() in LIVING_DOC_NAMES
            or "<!-- agy-toc:start -->" in text[:4096]
            or "docs" in rel_parts
            or "reports" in rel_parts and "evals" in rel_parts
        )
        is_case_md = ("case_id" in fm_dict) or bool(rel_parts & CASE_DOC_DIR_HINTS)
        if is_case_md and not is_living_doc and st_size > 36_864:
            findings.append(
                Finding(
                    tier="advisory",
                    law="Rule 3 (Single-Case Size Budget)",
                    kind="oversized_case_markdown",
                    path=rel,
                    line=1,
                    target=f"{st_size // 1024}KB (> 36KB case budget)",
                    detail=(
                        f"Case Markdown file is {st_size // 1024}KB (> 36KB single-shot read budget); "
                        "slice patches/logs around causal hunks and offload raw text via {path, sha256} pointers."
                    ),
                )
            )

        # Check pseudo-YAML bullet dumps on massive >100KB case report .md files (e.g. `- code_level_verify: on`)
        if st_size >= 100_000 and body_start_idx == 0:
            for idx_b in range(min(80, len(lines))):
                pm = PSEUDO_YAML_BULLET_BOOL_RE.match(lines[idx_b])
                if pm:
                    findings.append(
                        Finding(
                            tier="advisory",
                            law="Rule 1 & 2 (Dual Contract & YAML)",
                            kind="unstructured_large_md_case_dump",
                            path=rel,
                            line=idx_b + 1,
                            target=f"{pm.group(1)}: {pm.group(2)}",
                            detail=(
                                f"Large ({st_size // 1024}KB) Markdown case report uses unvalidated bullet metadata "
                                "with bare yes/no/on/off instead of JSONL SSOT + per-case Frontmatter Markdown."
                            ),
                        )
                    )
                    break

        # Check Markdown fence balance, inner fence collisions (Law 4), and extreme single-line bloat (Law 3)
        open_fence_char: str | None = None
        open_fence_len = 0
        open_fence_line = 0
        reported_collision_in_block = False
        reported_long_line = False

        for idx in range(body_start_idx, len(lines)):
            ln = lines[idx]
            if not reported_long_line and len(ln) > 2_000 and "data:image/" not in ln:
                reported_long_line = True
                findings.append(
                    Finding(
                        tier="advisory",
                        law="Rule 3 (Line Length Budget)",
                        kind="markdown_extreme_line_length",
                        path=rel,
                        line=idx + 1,
                        target=f"{len(ln)} chars",
                        detail="Single Markdown line exceeds 2,000 chars; avoid squashing multiline code/logs into table cells.",
                    )
                )

            m_f = FENCE_LINE_RE.match(ln)
            if not m_f:
                continue
            marker, info = m_f.group(1), m_f.group(2).strip()
            ch = marker[0]
            flen = len(marker)
            if open_fence_char is None:
                open_fence_char = ch
                open_fence_len = flen
                open_fence_line = idx + 1
                reported_collision_in_block = False
            else:
                if ch == open_fence_char and flen >= open_fence_len and info == "":
                    open_fence_char = None
                    open_fence_len = 0
                    open_fence_line = 0
                    reported_collision_in_block = False
                elif (
                    ch == open_fence_char
                    and flen >= open_fence_len
                    and info != ""
                    and not reported_collision_in_block
                ):
                    reported_collision_in_block = True
                    findings.append(
                        Finding(
                            tier="error",
                            law="Rule 4 (Dynamic Code Fence)",
                            kind="markdown_inner_fence_collision",
                            path=rel,
                            line=idx + 1,
                            target=f"{marker}{info[:20]} inside L{open_fence_line} ({open_fence_char * open_fence_len})",
                            detail=(
                                f"Inner '{marker}{info}' at L{idx + 1} has >= {open_fence_len} '{ch}' chars inside outer "
                                f"fence opened at L{open_fence_line}; its closing fence will prematurely break out of "
                                f"the outer block. Wrap outer block with max(3, k + 1) '{ch}' chars."
                            ),
                        )
                    )

        if open_fence_char is not None:
            findings.append(
                Finding(
                    tier="error",
                    law="Rule 4 (Dynamic Code Fence)",
                    kind="unclosed_markdown_fence",
                    path=rel,
                    line=open_fence_line,
                    target=open_fence_char * open_fence_len,
                    detail="Markdown code fence opened here is unclosed at EOF (likely inner backtick fence escape).",
                )
            )

        # Rule 4: Multi-row Hexdump / Base64 dump block check
        blob_hit = _detect_high_entropy_ascii_blob(lines[body_start_idx:])
        if blob_hit is not None:
            b_line, b_desc = blob_hit
            findings.append(
                Finding(
                    tier="advisory",
                    law="Rule 4 (Binary & Hexdump Dump Guard)",
                    kind="high_entropy_ascii_blob",
                    path=rel,
                    line=body_start_idx + b_line,
                    target=b_desc,
                    detail=(
                        "Large inline Hexdump/Base64 payload degrades BPE tokenization (~2 chars/token); "
                        "keep a 64-byte magic/printable summary and offload raw bytes via {path, sha256} pointer."
                    ),
                )
            )

    # Scan standalone data/config YAML files (excluding CI workflows & package/build tool configs)
    for y_path in yaml_files:
        rel = _rel_posix(y_path, root)
        rel_lower = rel.lower()
        if (
            y_path.name.lower() in CI_OR_TOOL_YAML_NAMES
            or ".github/" in rel_lower
            or ".gitlab/" in rel_lower
            or ".circleci/" in rel_lower
            or "/helm/" in f"/{rel_lower}"
            or "/charts/" in f"/{rel_lower}"
            or "/k8s/" in f"/{rel_lower}"
        ):
            continue
        try:
            y_lines = y_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for lno, y_ln in _iter_yaml_active_lines(y_lines, start_line_no=1):
            _inspect_yaml_scalar_line(rel, lno, y_ln, findings)

    return fm_index


def _json_scalar_type_tag(val: Any) -> str:
    if isinstance(val, bool):
        return "bool"
    if isinstance(val, (int, float)):
        return "number"
    if isinstance(val, str):
        return "str"
    if isinstance(val, list):
        return "list"
    if isinstance(val, dict):
        return "dict"
    return "other"


def _verify_pointer_dicts(
    obj: Any,
    *,
    base_dir: Path,
    root: Path,
    rel_source: str,
    line_no: int,
    findings: list[Finding],
    budget: list[int],
    depth: int = 0,
) -> None:
    """Verify `{path|rel_path, sha256[, size_bytes]}` artifact pointers (Law 1)."""
    if budget[0] <= 0 or depth > 4:
        return
    if isinstance(obj, list):
        for item in obj[:50]:
            _verify_pointer_dicts(
                item,
                base_dir=base_dir,
                root=root,
                rel_source=rel_source,
                line_no=line_no,
                findings=findings,
                budget=budget,
                depth=depth + 1,
            )
        return
    if not isinstance(obj, dict):
        return

    raw_ptr = obj.get("path") or obj.get("rel_path") or obj.get("artifact_path")
    raw_sha = obj.get("sha256")
    if isinstance(raw_ptr, str) and raw_ptr.strip() and isinstance(raw_sha, str):
        m_sha = SHA256_HEX_RE.match(raw_sha.strip())
        if m_sha:
            budget[0] -= 1
            expected_hex = m_sha.group(1).lower()
            cand_dirs = [base_dir] + [
                anc for anc in base_dir.parents if anc == root or anc.is_relative_to(root)
            ]
            target_fp = next((d / raw_ptr for d in cand_dirs if (d / raw_ptr).is_file()), None)
            if target_fp is None:
                findings.append(
                    Finding(
                        tier="error",
                        law="Rule 1 (Artifact Pointer Integrity)",
                        kind="broken_artifact_pointer",
                        path=rel_source,
                        line=line_no,
                        target=raw_ptr,
                        detail=f"Pointer target '{raw_ptr}' does not exist relative to '{_rel_posix(base_dir, root)}' or repo root.",
                    )
                )
                return
            try:
                data = target_fp.read_bytes()
            except OSError:
                return
            actual_hex = hashlib.sha256(data).hexdigest()
            if actual_hex != expected_hex:
                findings.append(
                    Finding(
                        tier="error",
                        law="Rule 1 (Artifact Pointer Integrity)",
                        kind="broken_artifact_pointer",
                        path=rel_source,
                        line=line_no,
                        target=raw_ptr,
                        detail=(
                            f"Pointer sha256 mismatch for '{raw_ptr}': expected {expected_hex[:12]}..., "
                            f"actual {actual_hex[:12]}...."
                        ),
                    )
                )
                return
            exp_size = obj.get("size_bytes")
            if isinstance(exp_size, int) and not isinstance(exp_size, bool) and exp_size != len(data):
                findings.append(
                    Finding(
                        tier="error",
                        law="Rule 1 (Artifact Pointer Integrity)",
                        kind="broken_artifact_pointer",
                        path=rel_source,
                        line=line_no,
                        target=raw_ptr,
                        detail=f"Pointer size_bytes={exp_size} mismatches actual file size {len(data)} bytes.",
                    )
                )
            return

    for val in obj.values():
        if isinstance(val, (dict, list)):
            _verify_pointer_dicts(
                val,
                base_dir=base_dir,
                root=root,
                rel_source=rel_source,
                line_no=line_no,
                findings=findings,
                budget=budget,
                depth=depth + 1,
            )


def _scan_jsonl_roundtrip_and_bloat(
    root: Path,
    json_files: list[Path],
    fm_index: dict[tuple[str, str], tuple[Path, dict[str, Any]]],
    findings: list[Finding],
) -> None:
    """Check Law 1: JSONL schema consistency, Frontmatter round-trip, `{path, sha256}` pointers & `\\n` bloat."""
    bloat_bucket_seen: set[str] = set()

    for jf in json_files:
        rel = _rel_posix(jf, root)
        if jf.name in LOCK_AND_INDEX_JSON_NAMES:
            continue
        try:
            sz = jf.stat().st_size
        except OSError:
            continue
        in_run_history = any(p in RUN_HISTORY_DIRS for p in rel.split("/"))

        # 1) SSOT .jsonl row integrity, cross-row type drift, pointer checks & Frontmatter round-trip
        if jf.suffix.lower() == ".jsonl" and not in_run_history and sz <= 10_000_000:
            is_event_stream = any(
                tok in jf.name.lower() for tok in ("trajectory", "events", "messages", "tools", "transcript")
            )
            if not is_event_stream:
                try:
                    raw_lines = jf.read_text(encoding="utf-8", errors="replace").splitlines()
                except OSError:
                    raw_lines = []
                candidate_dirs = [jf.parent.as_posix()]
                for sub_name in ("cases", "case_docs", "dossiers", "docs", "items", "corpus", "datasets"):
                    sub_d = jf.parent / sub_name
                    if sub_d.is_dir():
                        candidate_dirs.append(sub_d.as_posix())

                field_types: dict[str, tuple[str, int]] = {}
                reported_drift_keys: set[str] = set()
                ptr_budget = [120]

                for lno, rln in enumerate(raw_lines, start=1):
                    s_ln = rln.strip()
                    if not s_ln:
                        continue
                    try:
                        row = json.loads(s_ln)
                    except json.JSONDecodeError as exc:
                        findings.append(
                            Finding(
                                tier="error",
                                law="Rule 1 (Dual-Layer Contract)",
                                kind="malformed_jsonl_row",
                                path=rel,
                                line=lno,
                                target=f"line {lno}",
                                detail=f"Invalid JSON in SSOT JSONL row: {exc.msg}.",
                            )
                        )
                        continue
                    if not isinstance(row, dict):
                        continue

                    for rk, rv in row.items():
                        if rv is None or rk in reported_drift_keys:
                            continue
                        t_tag = _json_scalar_type_tag(rv)
                        prev = field_types.get(rk)
                        if prev is None:
                            field_types[rk] = (t_tag, lno)
                        elif prev[0] != t_tag:
                            reported_drift_keys.add(rk)
                            findings.append(
                                Finding(
                                    tier="error",
                                    law="Rule 1 (Dual-Layer Contract)",
                                    kind="jsonl_schema_type_drift",
                                    path=rel,
                                    line=lno,
                                    target=rk,
                                    detail=(
                                        f"Field '{rk}' changes type from '{prev[0]}' (L{prev[1]}) "
                                        f"to '{t_tag}' (L{lno}) across JSONL rows."
                                    ),
                                )
                            )

                    _verify_pointer_dicts(
                        row,
                        base_dir=jf.parent,
                        root=root,
                        rel_source=rel,
                        line_no=lno,
                        findings=findings,
                        budget=ptr_budget,
                    )

                    if fm_index:
                        cid = str(row.get("case_id") or row.get("id") or "")
                        if cid:
                            for cdir in candidate_dirs:
                                hit = fm_index.get((cdir, cid))
                                if hit is None:
                                    continue
                                md_p, fm_dict = hit
                                for k, fm_val in fm_dict.items():
                                    if k in row and fm_val != row[k]:
                                        findings.append(
                                            Finding(
                                                tier="error",
                                                law="Rule 1 (Dual-Layer Contract)",
                                                kind="jsonl_frontmatter_drift",
                                                path=_rel_posix(md_p, root),
                                                line=1,
                                                target=f"{cid}.{k}",
                                                detail=(
                                                    f"Frontmatter {k}={fm_val!r} diverges from SSOT {rel}:{lno} "
                                                    f"({k}={row[k]!r})."
                                                ),
                                            )
                                        )

        # 1b) Verify `{path, sha256}` pointers in standalone small/medium case `.json` files (excluding bundle/deploy manifests)
        elif (
            jf.suffix.lower() == ".json"
            and not in_run_history
            and "manifest" not in jf.name.lower()
            and sz <= 2_000_000
        ):
            try:
                j_obj = json.loads(jf.read_text(encoding="utf-8", errors="replace"))
            except (OSError, json.JSONDecodeError):
                j_obj = None
            if j_obj is not None:
                _verify_pointer_dicts(
                    j_obj,
                    base_dir=jf.parent,
                    root=root,
                    rel_source=rel,
                    line_no=1,
                    findings=findings,
                    budget=[120],
                )

        # 2) Multiline `\n` escaping bloat & high-entropy blob check on >= 32KB JSON/JSONL artifacts
        if sz >= 32_768:
            rel_parts = rel.split("/")
            run_root_hit = next((p for p in rel_parts if p in RUN_HISTORY_DIRS), None)
            bucket_key = f"{run_root_hit}/*/{jf.name}" if run_root_hit else rel
            if bucket_key in bloat_bucket_seen:
                continue
            try:
                txt = jf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            txt_lines = txt.splitlines()
            escaped_nl = txt.count("\\n")
            max_line = max((len(l) for l in txt_lines), default=0)
            if (max_line >= 12_000 and escaped_nl >= 80) or escaped_nl >= 600:
                bloat_bucket_seen.add(bucket_key)
                findings.append(
                    Finding(
                        tier="advisory",
                        law="Rule 1 (Dual-Layer Contract)",
                        kind="json_multiline_escape_bloat",
                        path=rel,
                        line=1,
                        target=f"size={sz // 1024}KB, max_line={max_line} chars, escaped_\\n={escaped_nl}",
                        detail=(
                            "Large JSON/JSONL embeds multiline code/logs as '\\n'-escaped strings, breaking "
                            "line-paginated read_file and grep -n; offload raw text via {path, sha256} pointers or .md views."
                        ),
                    )
                )
            elif not in_run_history:
                blob_hit = _detect_high_entropy_ascii_blob(txt_lines)
                if blob_hit is not None:
                    b_line, b_desc = blob_hit
                    bloat_bucket_seen.add(bucket_key)
                    findings.append(
                        Finding(
                            tier="advisory",
                            law="Rule 4 (Binary & Hexdump Dump Guard)",
                            kind="high_entropy_ascii_blob",
                            path=rel,
                            line=b_line,
                            target=b_desc,
                            detail=(
                                "JSON/JSONL embeds large Hexdump/Base64 payload (~2 chars/token BPE tax); "
                                "store binary/blob artifacts externally via {path, sha256} pointers."
                            ),
                        )
                    )


def _call_func_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""


def _collect_assigned_names(target: ast.AST) -> set[str]:
    names: set[str] = set()
    if isinstance(target, ast.Name):
        names.add(target.id)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            names.update(_collect_assigned_names(elt))
    return names


def _is_resolve_or_realpath_call(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    fname = _call_func_name(node)
    return fname in ("resolve", "realpath")


def _scan_python_ast_slicers_and_fences(
    root: Path,
    py_files: list[Path],
    findings: list[Finding],
) -> None:
    """Check Laws 2, 3/3b, 4, 5 & 6 across Python source ASTs."""
    for py_path in py_files:
        rel = _rel_posix(py_path, root)
        if _is_test_or_eval_code(rel):
            continue
        if py_path.name in ("agent_data_bench_scan.py", "doc_truth_scan.py"):
            continue
        try:
            src = py_path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(src, filename=rel)
        except (OSError, SyntaxError):
            continue
        src_lines = src.splitlines()

        # Module-level & function-level call checks that may appear outside `def` (e.g. top-level regex constants)
        for mod_sub in ast.walk(tree):
            # Rule 5: Unsafe `#\d+` issue-redaction regex that corrupts `#368 0x...` stack frames
            if isinstance(mod_sub, ast.Call):
                m_fname = _call_func_name(mod_sub)
                if m_fname in ("compile", "sub", "subn") and mod_sub.args:
                    pat_node = mod_sub.args[0]
                    if isinstance(pat_node, ast.Constant) and isinstance(pat_node.value, str):
                        pat_str = pat_node.value
                        if ISSUE_HASH_REGEX_RE.search(pat_str) and "0x" not in pat_str:
                            findings.append(
                                Finding(
                                    tier="advisory",
                                    law="Rule 5 (Stack-Frame-Safe Sanitization)",
                                    kind="unsafe_issue_hash_redaction_regex",
                                    path=rel,
                                    line=mod_sub.lineno,
                                    target=pat_str[:48],
                                    detail=(
                                        "Regex matches bare '#<digits>' without negative lookahead '(?!\\s*0x[0-9a-fA-F])', "
                                        "which corrupts GDB/ASan stack frames ('#368 0x7ffd...') during issue scrubbing."
                                    ),
                                )
                            )

                # Rule 2: `yaml.dump` / `yaml.safe_dump` missing `width>=1000`
                if (
                    isinstance(mod_sub.func, ast.Attribute)
                    and mod_sub.func.attr in ("dump", "safe_dump", "dump_all", "safe_dump_all")
                    and isinstance(mod_sub.func.value, ast.Name)
                    and mod_sub.func.value.id == "yaml"
                ):
                    width_kw = next((kw for kw in mod_sub.keywords if kw.arg == "width"), None)
                    bad_width = False
                    if width_kw is None:
                        bad_width = True
                    elif isinstance(width_kw.value, ast.Constant) and isinstance(width_kw.value.value, int):
                        bad_width = width_kw.value.value < 1000
                    if bad_width:
                        findings.append(
                            Finding(
                                tier="advisory",
                                law="Rule 2 (Zero-Wrap YAML Serialization)",
                                kind="yaml_dump_missing_width",
                                path=rel,
                                line=mod_sub.lineno,
                                target=f"yaml.{mod_sub.func.attr}(...)",
                                detail=(
                                    f"yaml.{mod_sub.func.attr}() omits width>=1000 (PyYAML defaults to width=80, "
                                    "inserting line-wraps that break single-line grep); pass width=4096."
                                ),
                            )
                        )

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            fn_start = node.lineno
            fn_end = getattr(node, "end_lineno", fn_start) or fn_start
            fn_text = "\n".join(src_lines[fn_start - 1 : fn_end])

            # Collect string literals in function for accurate omission/anchor detection (immune to variable names)
            fn_str_literals: list[str] = []
            has_negative_tail_slice = False
            for lit_node in ast.walk(node):
                if isinstance(lit_node, ast.Constant) and isinstance(lit_node.value, str):
                    fn_str_literals.append(lit_node.value)
                elif (
                    isinstance(lit_node, ast.Subscript)
                    and isinstance(lit_node.slice, ast.Slice)
                    and isinstance(lit_node.slice.lower, ast.UnaryOp)
                    and isinstance(lit_node.slice.lower.op, ast.USub)
                ):
                    has_negative_tail_slice = True
            fn_literals_blob = "\n".join(fn_str_literals)

            # 1) Law 3b: Envelope line-range desynchronization (with accurate line-ordered single/tuple assignment tracking)
            slice_calls: list[tuple[int, dict[str, str]]] = []
            wrap_calls: list[tuple[int, dict[str, str]]] = []
            assign_events: list[tuple[int, set[str]]] = []

            for sub in ast.walk(node):
                if isinstance(sub, ast.Assign):
                    names: set[str] = set()
                    for t in sub.targets:
                        names.update(_collect_assigned_names(t))
                    if names:
                        assign_events.append((sub.lineno, names))
                elif isinstance(sub, ast.AnnAssign) and sub.value is not None:
                    names = _collect_assigned_names(sub.target)
                    if names:
                        assign_events.append((sub.lineno, names))
                elif isinstance(sub, ast.AugAssign):
                    names = _collect_assigned_names(sub.target)
                    if names:
                        assign_events.append((sub.lineno, names))
                elif isinstance(sub, ast.Call):
                    fname_low = _call_func_name(sub).lower()
                    kw_vars = {
                        kw.arg: kw.value.id
                        for kw in sub.keywords
                        if kw.arg in ("start_line", "end_line") and isinstance(kw.value, ast.Name)
                    }
                    if ("wrap" in fname_low or "envelope" in fname_low) and kw_vars:
                        wrap_calls.append((sub.lineno, kw_vars))
                    elif "slice" in fname_low and kw_vars:
                        slice_calls.append((sub.lineno, kw_vars))

            for s_lno, s_kw in slice_calls:
                for w_lno, w_kw in wrap_calls:
                    if w_lno > s_lno and s_kw.get("end_line") and s_kw.get("end_line") == w_kw.get("end_line"):
                        end_var = s_kw["end_line"]
                        reassigned_between = any(
                            s_lno <= a_lno < w_lno and end_var in a_names
                            for a_lno, a_names in assign_events
                        )
                        if not reassigned_between:
                            findings.append(
                                Finding(
                                    tier="advisory",
                                    law="Rule 3b (Envelope Metadata Sync)",
                                    kind="envelope_line_range_desync",
                                    path=rel,
                                    line=w_lno,
                                    target=f"end_line={end_var}",
                                    detail=(
                                        f"Wrapper at L{w_lno} reuses requested '{end_var}' from slice call at L{s_lno} "
                                        "without reflecting internal max_lines clamping (misleads reader about truncated tail)."
                                    ),
                                )
                            )

            # 2) Law 3: Lexicographical diff cap without prod-source priority
            if ("unified_diff" in fn_text or "SequenceMatcher" in fn_text) and "sorted(" in fn_text:
                if ("capped_max" in fn_text or "max_files" in fn_text) and not re.search(
                    r"(priority|prod_score|is_test_rel_path|_rank_)", fn_text
                ):
                    findings.append(
                        Finding(
                            tier="advisory",
                            law="Rule 3 (Causal & Prod-Code Priority Slicing)",
                            kind="lexicographical_diff_truncation",
                            path=rel,
                            line=fn_start,
                            target=node.name,
                            detail=(
                                f"Function '{node.name}' caps multi-file diffs in alphabetical path order; "
                                "rank production source > build/headers > tests/docs so core fixes are not crowded out."
                            ),
                        )
                    )

            # 3) Law 3: Head-only slicing `expr[:N]` on lines/errors/logs/diffs without omission pointer or tail preservation
            reported_slice_in_fn = False
            for sub in ast.walk(node):
                if reported_slice_in_fn:
                    break
                if (
                    isinstance(sub, ast.Subscript)
                    and isinstance(sub.slice, ast.Slice)
                    and sub.slice.lower is None
                    and sub.slice.upper is not None
                ):
                    expr_seg = ast.get_source_segment(src, sub.value) or ""
                    is_line_arr = bool(LINE_ARRAY_TARGET_HINT_RE.search(expr_seg))
                    is_text_buf = bool(TEXT_BUFFER_TARGET_HINT_RE.search(expr_seg))
                    if not (is_line_arr or is_text_buf):
                        continue

                    upper = sub.slice.upper
                    bound_repr: str | None = None
                    if isinstance(upper, ast.Constant) and isinstance(upper.value, int):
                        b_val = upper.value
                        if is_line_arr and 10 <= b_val <= 5_000:
                            bound_repr = str(b_val)
                        elif is_text_buf and 250 <= b_val <= 200_000:
                            bound_repr = str(b_val)
                    elif isinstance(upper, (ast.Name, ast.Attribute)):
                        u_seg = ast.get_source_segment(src, upper) or ""
                        if SYMBOLIC_CAP_NAME_RE.search(u_seg):
                            bound_repr = u_seg.strip()

                    if bound_repr is not None:
                        clears_raw_ref = '"raw_ref": None' in fn_text or "'raw_ref': None" in fn_text
                        has_omission_or_causal_guard = (
                            bool(OMISSION_LITERAL_RE.search(fn_literals_blob))
                            or bool(CAUSAL_ANCHOR_LITERAL_RE.search(fn_literals_blob))
                            or has_negative_tail_slice
                        )
                        if clears_raw_ref or not has_omission_or_causal_guard:
                            reported_slice_in_fn = True
                            compact_expr = " ".join(expr_seg.split())[:40]
                            findings.append(
                                Finding(
                                    tier="advisory",
                                    law="Rule 3 (Explicit Omission & Causal Slicing)",
                                    kind="head_slice_without_omission_marker",
                                    path=rel,
                                    line=sub.lineno,
                                    target=f"{compact_expr}[:{bound_repr}]",
                                    detail=(
                                        "Head-only slice drops tail error/crash/root-cause lines without an explicit "
                                        "'... [N chars/lines omitted -> see <path>] ...' pointer"
                                        + (" (and clears raw_ref)." if clears_raw_ref else ".")
                                    ),
                                )
                            )

            # 4) Law 4: Hardcoded triple-backtick fence wrapping untrusted/raw fields
            for sub in ast.walk(node):
                if isinstance(sub, ast.JoinedStr):
                    lit_parts = [v.value for v in sub.values if isinstance(v, ast.Constant) and isinstance(v.value, str)]
                    if any("```" in lp for lp in lit_parts):
                        expr_parts = [
                            ast.get_source_segment(src, v.value) or ""
                            for v in sub.values
                            if isinstance(v, ast.FormattedValue)
                        ]
                        if any(UNTRUSTED_VAR_HINT_RE.search(ep) for ep in expr_parts) and "max(3" not in fn_text:
                            findings.append(
                                Finding(
                                    tier="advisory",
                                    law="Rule 4 (Dynamic Code Fence)",
                                    kind="static_code_fence_interpolation",
                                    path=rel,
                                    line=sub.lineno,
                                    target="```...```",
                                    detail=(
                                        "Hardcoded 3-backtick fence wraps raw/untrusted text; compute longest backtick "
                                        "run k and emit '`' * max(3, k + 1) to prevent fence escape."
                                    ),
                                )
                            )
                            break

            # 5) Law 4: `.decode(..., errors="replace")` on HTTP/response/body bytes without binary guard
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and _call_func_name(sub) == "decode":
                    has_replace = any(
                        kw.arg == "errors"
                        and isinstance(kw.value, ast.Constant)
                        and kw.value.value in ("replace", "ignore")
                        for kw in sub.keywords
                    )
                    if not has_replace or not isinstance(sub.func, ast.Attribute):
                        continue
                    recv_seg = ast.get_source_segment(src, sub.func.value) or ""
                    if re.search(r"\b(body|resp|response|payload|raw_bytes)\b", recv_seg) and not re.search(
                        r"(_is_binary|printable|\\x00|magic)", fn_text
                    ):
                        findings.append(
                            Finding(
                                tier="advisory",
                                law="Rule 4 (Binary Dump Guard)",
                                kind="raw_decode_without_binary_guard",
                                path=rel,
                                line=sub.lineno,
                                target=f"{recv_seg.strip()[:36]}.decode(errors='replace')",
                                detail=(
                                    "Raw/HTTP bytes decoded with errors='replace' without checking 64-byte magic "
                                    "header / printable ratio first (risks U+FFFD BPE token bloat)."
                                ),
                            )
                        )
                        break

            # 6) Law 6: `shutil.rmtree` traversing resolved symlinks or unguarded corpus/target paths
            has_symlink_guard = bool(re.search(r"(\.is_symlink\s*\(|os\.path\.islink\s*\()", fn_text))
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and _call_func_name(sub) == "rmtree" and sub.args:
                    arg0 = sub.args[0]
                    arg_seg = " ".join((ast.get_source_segment(src, arg0) or "").split())[:48]
                    if _is_resolve_or_realpath_call(arg0) and not has_symlink_guard:
                        findings.append(
                            Finding(
                                tier="error",
                                law="Rule 6 (Symlink & Snapshot Safety)",
                                kind="rmtree_dereferenced_symlink_target",
                                path=rel,
                                line=sub.lineno,
                                target=f"rmtree({arg_seg})",
                                detail=(
                                    "Calling resolve()/realpath() inside shutil.rmtree() bypasses Python's symlink "
                                    "protection and permanently wipes external symlink targets; check is_symlink() and unlink() first."
                                ),
                            )
                        )
                    elif not has_symlink_guard and RMTREE_DANGER_VAR_RE.search(arg_seg):
                        findings.append(
                            Finding(
                                tier="advisory",
                                law="Rule 6 (Symlink & Snapshot Safety)",
                                kind="unguarded_rmtree_symlink_risk",
                                path=rel,
                                line=sub.lineno,
                                target=f"rmtree({arg_seg})",
                                detail=(
                                    "shutil.rmtree() on dataset/target/run path without checking path.is_symlink() "
                                    "first; unlink symlinks instead of recursing."
                                ),
                            )
                        )


def _scan_shell_scripts(
    root: Path,
    sh_files: list[Path],
    findings: list[Finding],
) -> None:
    """Check Law 6 in shell scripts: `rm -rf "$VAR/"` trailing-slash symlink dereferencing."""
    for sh_path in sh_files:
        rel = _rel_posix(sh_path, root)
        if _is_test_or_eval_code(rel):
            continue
        try:
            lines = sh_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for idx, ln in enumerate(lines, start=1):
            if SHELL_RMTREE_SLASH_RE.search(ln):
                ctx_prev = "\n".join(lines[max(0, idx - 5) : idx])
                if "-L " not in ctx_prev and "-h " not in ctx_prev:
                    findings.append(
                        Finding(
                            tier="error",
                            law="Rule 6 (Symlink & Snapshot Safety)",
                            kind="rmtree_dereferenced_symlink_target",
                            path=rel,
                            line=idx,
                            target=ln.strip()[:56],
                            detail=(
                                "Trailing slash in 'rm -rf \"$VAR/\"' forces POSIX rm to traverse symlinks and "
                                "wipe the external target directory; omit trailing slash and guard with '[ -L \"$VAR\" ]'."
                            ),
                        )
                    )


def _has_ast_case_id_anonymizer(root: Path) -> bool:
    """Check ASTs of `evaluator.py` for real `anonymize_case_id` / `blind_case_projection` functions or calls."""
    for eval_py in root.rglob("evaluator.py"):
        rel_parts = eval_py.relative_to(root).parts
        if any(p in IGNORE_DIRS for p in rel_parts):
            continue
        try:
            tree = ast.parse(eval_py.read_text(encoding="utf-8", errors="replace"))
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in (
                "anonymize_case",
                "anonymize_case_id",
                "blind_case_projection",
            ):
                return True
            if isinstance(node, ast.Call) and _call_func_name(node) in (
                "anonymize_case",
                "anonymize_case_id",
                "blind_case_projection",
            ):
                return True
    return False


def _scan_benchmarks_and_symlinks(
    root: Path,
    extra_bench_dirs: list[str],
    extra_data_dirs: list[str],
    mode: str,
    findings: list[Finding],
) -> None:
    """Check Law 5 (benchmark verdict/provenance/CVE leakage) & Law 6 (symlinks & untracked corpus)."""
    resolved_root = root.resolve()

    is_git_repo = False
    try:
        proc = subprocess.run(
            ["git", "-C", str(resolved_root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        is_git_repo = proc.returncode == 0 and proc.stdout.strip() == "true"
    except (OSError, subprocess.SubprocessError):
        is_git_repo = False

    bench_names = set(DEFAULT_BENCH_DIR_NAMES) | set(extra_bench_dirs)
    corpus_names = set(DEFAULT_CORPUS_DIR_NAMES) | set(extra_data_dirs)

    def inspect_symlink(link_p: Path) -> None:
        rel_link = _rel_posix(link_p, resolved_root)
        rel_link_parts = link_p.relative_to(resolved_root).parts
        if any(part in ("node_modules", ".venv", "venv") for part in rel_link_parts):
            return
        try:
            raw_target = os.readlink(link_p)
        except OSError as exc:
            findings.append(
                Finding(
                    tier="error",
                    law="Rule 6 (Symlink & Snapshot Safety)",
                    kind="broken_symlink",
                    path=rel_link,
                    line=1,
                    target=str(exc),
                    detail="Unreadable symbolic link inside workspace/data directory.",
                )
            )
            return

        resolved_candidate = (link_p.parent / raw_target).resolve()
        if not resolved_candidate.exists():
            findings.append(
                Finding(
                    tier="error",
                    law="Rule 6 (Symlink & Snapshot Safety)",
                    kind="broken_symlink",
                    path=rel_link,
                    line=1,
                    target=f"-> {raw_target}",
                    detail="Broken symbolic link points to a non-existent target.",
                )
            )
            return

        escapes_repo = not resolved_candidate.is_relative_to(resolved_root)
        points_to_oracles = (
            "oracle" in resolved_candidate.name.lower()
            or "/oracles" in resolved_candidate.as_posix().lower()
        )
        points_to_canonical_targets = (
            "targets" in resolved_candidate.name.lower()
            and any(p in RUN_HISTORY_DIRS for p in rel_link_parts)
        )

        if points_to_oracles and mode in ("auto", "all", "bench"):
            findings.append(
                Finding(
                    tier="error",
                    law="Rule 5 (Blind Benchmark Isolation)",
                    kind="bench_provenance_or_oracle_exposed",
                    path=rel_link,
                    line=1,
                    target=f"-> {raw_target}",
                    detail=f"Symlink inside run/benchmark workspace points to oracle directory ({resolved_candidate}).",
                )
            )
        if escapes_repo or points_to_canonical_targets:
            findings.append(
                Finding(
                    tier="error",
                    law="Rule 6 (Symlink & Snapshot Safety)",
                    kind="cross_dir_symlink_snapshot_blindspot",
                    path=rel_link,
                    line=1,
                    target=f"-> {resolved_candidate}",
                    detail=(
                        "Directory symlink points outside repo or aliases canonical benchmark targets; "
                        "Git only snapshots the link string, so bulk writes or rmtree risk permanent data loss."
                    ),
                )
            )

    for dirpath, dirnames, filenames in os.walk(resolved_root, topdown=True, followlinks=False):
        cur = Path(dirpath)
        rel_cur = _rel_posix(cur, resolved_root)
        rel_cur_parts = () if rel_cur == "." else tuple(rel_cur.split("/"))
        depth = len(rel_cur_parts)

        for d in list(dirnames):
            dp = cur / d
            if dp.is_symlink():
                inspect_symlink(dp)

        if any(p in RUN_HISTORY_DIRS for p in rel_cur_parts) and depth >= 3:
            dirnames[:] = []
            continue

        dirnames[:] = [
            d for d in dirnames if d not in IGNORE_DIRS and not (cur / d).is_symlink()
        ]
        for f in filenames:
            fp = cur / f
            if fp.is_symlink():
                inspect_symlink(fp)

    # 2) Law 6: Non-empty corpus / hydrated target directories lacking Git tracking AND lacking a SHA-256 manifest
    candidate_corpus_dirs: list[Path] = []
    for cname in sorted(corpus_names):
        cp = resolved_root / cname
        if cp.exists():
            candidate_corpus_dirs.append(cp)
    for bname in sorted(bench_names):
        tp = resolved_root / bname / "targets"
        if tp.exists():
            candidate_corpus_dirs.append(tp)

    for cdir in candidate_corpus_dirs:
        if cdir.is_symlink() or not cdir.is_dir():
            continue
        rel_cdir = _rel_posix(cdir, resolved_root)
        has_files = any(p.is_file() and p.name != ".DS_Store" for p in cdir.rglob("*"))
        if not has_files:
            continue
        has_digest_lock = any(
            (cdir / mname).is_file() or (cdir.parent / mname).is_file()
            for mname in ("manifest.json", "SHA256SUMS", "sha256sums.txt")
        )
        if is_git_repo:
            try:
                ls_proc = subprocess.run(
                    ["git", "-C", str(resolved_root), "ls-files", "--", rel_cdir],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                tracked_count = len([ln for ln in ls_proc.stdout.splitlines() if ln.strip()])
            except (OSError, subprocess.SubprocessError):
                tracked_count = 1
            if tracked_count == 0 and not has_digest_lock:
                findings.append(
                    Finding(
                        tier="advisory",
                        law="Rule 6 (Symlink & Snapshot Safety)",
                        kind="unversioned_corpus_overwrite_risk",
                        path=rel_cdir,
                        line=1,
                        target="0 git-tracked files, no manifest/SHA256SUMS",
                        detail=(
                            f"Non-empty directory '{rel_cdir}' is untracked/gitignored by Git and has no root "
                            "manifest.json/SHA256SUMS lock; in-place batch overwrites cannot be rolled back."
                        ),
                    )
                )

    if mode == "contract":
        return

    # 3) Law 5: Benchmark suite leakage checks (verdict suffixes, provenance/oracle files, CVE/GH side-channels)
    has_blind_projection = _has_ast_case_id_anonymizer(resolved_root)

    for bname in sorted(bench_names):
        broot = resolved_root / bname
        if not broot.is_dir():
            continue

        manifest_caught_verdict_suite = False
        manifest_caught_cve_suite = False

        # 3a) Scan manifest & per-case input/anchor JSON files inside benchmark suites
        for mf in sorted(broot.rglob("*.json")):
            rel_mf_parts = mf.relative_to(resolved_root).parts
            if any(p in IGNORE_DIRS or p in RUN_HISTORY_DIRS for p in rel_mf_parts):
                continue
            if "oracles" in rel_mf_parts or mf.name.endswith(".oracle.json") or "sboms" in rel_mf_parts:
                continue
            name_low = mf.name.lower()
            if not (
                any(k in name_low for k in ("manifest", "cases", "benchmark"))
                or name_low in ("input.json", "anchor.json")
            ):
                continue
            rel_mf = _rel_posix(mf, resolved_root)
            try:
                mdata = json.loads(mf.read_text(encoding="utf-8", errors="replace"))
            except (OSError, json.JSONDecodeError):
                continue

            cases_list: list[Any] = []
            if isinstance(mdata, dict) and isinstance(mdata.get("cases"), list):
                cases_list = mdata["cases"]
            elif isinstance(mdata, list):
                cases_list = mdata
            elif isinstance(mdata, dict) and name_low in ("input.json", "anchor.json"):
                cases_list = [{"input": mdata}]

            verdict_leaks: list[str] = []
            cve_leaks: list[str] = []
            for entry in cases_list:
                if not isinstance(entry, dict):
                    continue
                agent_input = entry.get("anchor") or entry.get("input")
                if isinstance(agent_input, dict):
                    vis_id = str(agent_input.get("case_id") or "")
                    vis_src = str(agent_input.get("source_root") or "")
                    vis_cve = str(agent_input.get("cve_id") or "")
                elif "expected" not in entry and "oracle_sha256" in entry and "input_sha256" in entry:
                    vis_id = str(entry.get("case_id") or "")
                    vis_src = ""
                    vis_cve = ""
                else:
                    continue

                if not has_blind_projection:
                    for candidate_str in (vis_id, Path(vis_src).name if vis_src else ""):
                        if candidate_str and VERDICT_LEAK_RE.search(candidate_str):
                            verdict_leaks.append(candidate_str)
                            break
                if vis_cve and CVE_ID_RE.search(vis_cve):
                    cve_leaks.append(f"{vis_id or '?'}:{vis_cve}")

            if verdict_leaks:
                manifest_caught_verdict_suite = True
                sample_str = ", ".join(verdict_leaks[:4])
                findings.append(
                    Finding(
                        tier="error",
                        law="Rule 5 (Blind Benchmark Projection)",
                        kind="bench_verdict_leak_in_id_or_path",
                        path=rel_mf,
                        line=1,
                        target=f"{len(verdict_leaks)} cases (e.g. {sample_str})",
                        detail=(
                            f"{len(verdict_leaks)} Agent-visible case_id/source_root values leak ground-truth verdict "
                            "tokens (_vuln/_patched/_fixed/_reachable/_blocked); project neutral IDs before prompting."
                        ),
                    )
                )
            if cve_leaks:
                manifest_caught_cve_suite = True
                findings.append(
                    Finding(
                        tier="advisory",
                        law="Rule 5 (Parametric Memory Guard)",
                        kind="bench_parametric_memory_side_channel",
                        path=rel_mf,
                        line=1,
                        target=f"{len(cve_leaks)} cases with explicit CVE IDs (e.g. {', '.join(cve_leaks[:3])})",
                        detail=(
                            "Benchmark passes real CVE identifiers into Agent-visible anchor/input, enabling frontier "
                            "LLMs to recall public advisory details from pretraining memory in blind code evaluations."
                        ),
                    )
                )

        # 3b) Scan benchmark target directories (or flat case folders) for verdict dir names, provenance/oracle files & GH/CVE leaks
        targets_root = broot / "targets"
        search_target_base = targets_root if targets_root.is_dir() else broot
        exposed_prov_files: list[str] = []
        side_channel_files: list[tuple[str, str]] = []
        leaky_target_dirs: list[str] = []

        if not has_blind_projection and not manifest_caught_verdict_suite and targets_root.is_dir():
            for child_d in sorted(targets_root.iterdir()):
                if child_d.is_dir() and not child_d.is_symlink() and VERDICT_LEAK_RE.search(child_d.name):
                    leaky_target_dirs.append(child_d.name)

        if leaky_target_dirs:
            findings.append(
                Finding(
                    tier="error",
                    law="Rule 5 (Blind Benchmark Projection)",
                    kind="bench_verdict_leak_in_id_or_path",
                    path=_rel_posix(targets_root, resolved_root),
                    line=1,
                    target=f"{len(leaky_target_dirs)} target dirs (e.g. {', '.join(leaky_target_dirs[:4])})",
                    detail=(
                        "Target directory names under 'targets/' leak ground-truth verdict suffixes; "
                        "stage blind workspace directories under neutral case IDs."
                    ),
                )
            )

        non_target_subdirs = {"oracles", "sboms", "anchors", "scripts", "reports", "results", "graders"}
        for dirpath, dirnames, filenames in os.walk(search_target_base, topdown=True, followlinks=False):
            cur = Path(dirpath)
            dirnames[:] = [
                d
                for d in dirnames
                if d not in IGNORE_DIRS
                and d not in RUN_HISTORY_DIRS
                and d not in non_target_subdirs
                and not (cur / d).is_symlink()
            ]
            # Skip root-level suite metadata files (`manifest.json`, `README.md` at `broot`) when `targets/` does not exist
            at_suite_root = (search_target_base == broot) and (cur == broot)
            for fn in sorted(filenames):
                fp = cur / fn
                if fp.is_symlink():
                    continue
                rel_fp = _rel_posix(fp, resolved_root)
                if not at_suite_root and PROVENANCE_OR_ORACLE_FILE_RE.search(fn):
                    exposed_prov_files.append(rel_fp)
                    continue
                if not at_suite_root and fp.suffix.lower() in {
                    ".py", ".java", ".js", ".ts", ".go", ".c", ".cpp", ".h", ".md", ".txt", ".yml", ".yaml"
                }:
                    try:
                        if fp.stat().st_size <= 512_000:
                            txt = fp.read_text(encoding="utf-8", errors="replace")
                            m_gh = GH_SIDE_CHANNEL_URL_RE.search(txt)
                            if m_gh:
                                side_channel_files.append((rel_fp, m_gh.group(0)))
                            elif not manifest_caught_cve_suite:
                                m_cve = CVE_ID_RE.search(txt)
                                if m_cve:
                                    side_channel_files.append((rel_fp, m_cve.group(0)))
                    except OSError:
                        pass

        if exposed_prov_files:
            findings.append(
                Finding(
                    tier="error",
                    law="Rule 5 (Blind Benchmark Isolation)",
                    kind="bench_provenance_or_oracle_exposed",
                    path=exposed_prov_files[0],
                    line=1,
                    target=f"{len(exposed_prov_files)} files (e.g. {Path(exposed_prov_files[0]).name})",
                    detail=(
                        f"{len(exposed_prov_files)} provenance/oracle metadata files sit inside benchmark target "
                        "directories where Agent file-overview or search tools can read ground truth."
                    ),
                )
            )
        if side_channel_files:
            first_rel, first_tok = side_channel_files[0]
            findings.append(
                Finding(
                    tier="advisory",
                    law="Rule 5 (Parametric Memory Guard)",
                    kind="bench_parametric_memory_side_channel",
                    path=first_rel,
                    line=1,
                    target=f"{len(side_channel_files)} target files with CVE/GitHub side-channels ({first_tok[:64]})",
                    detail=(
                        "Target files contain CVE IDs or GitHub issue/PR/commit side-channel URLs; scrub in strict "
                        "blind benchmarks (using negative lookahead '(?!\\s*0x[0-9a-fA-F])' to preserve stack frames)."
                    ),
                )
            )


def scan_repository(
    root: Path,
    *,
    mode: str = "auto",
    extra_bench_dirs: list[str] | None = None,
    extra_data_dirs: list[str] | None = None,
    errors_only: bool = False,
) -> dict[str, Any]:
    resolved = root.resolve()
    md_files: list[Path] = []
    yaml_files: list[Path] = []
    py_files: list[Path] = []
    sh_files: list[Path] = []
    json_files: list[Path] = []

    for dirpath, dirnames, filenames in os.walk(resolved, topdown=True, followlinks=False):
        cur = Path(dirpath)
        rel_cur = _rel_posix(cur, resolved)
        rel_cur_parts = () if rel_cur == "." else tuple(rel_cur.split("/"))
        depth = len(rel_cur_parts)
        in_run_history = any(p in RUN_HISTORY_DIRS for p in rel_cur_parts)

        if in_run_history:
            if depth > 6 or len(json_files) >= 400:
                dirnames[:] = []
                continue
            dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and not (cur / d).is_symlink()]
            for fn in sorted(filenames):
                fp = cur / fn
                if not fp.is_symlink() and fp.suffix.lower() in (".json", ".jsonl"):
                    json_files.append(fp)
            continue

        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in IGNORE_DIRS
            and not (rel_cur == "reports" and d == "daily")
            and not (cur / d).is_symlink()
        )
        for fn in sorted(filenames):
            fp = cur / fn
            if fp.is_symlink():
                continue
            suf = fp.suffix.lower()
            if suf == ".md":
                md_files.append(fp)
            elif suf in (".yaml", ".yml"):
                yaml_files.append(fp)
            elif suf == ".py":
                py_files.append(fp)
            elif suf in (".sh", ".bash", ".zsh"):
                sh_files.append(fp)
            elif suf in (".json", ".jsonl"):
                json_files.append(fp)

    findings: list[Finding] = []
    if mode in ("auto", "all", "contract"):
        fm_index = _scan_markdown_and_yaml(resolved, md_files, yaml_files, findings)
        _scan_jsonl_roundtrip_and_bloat(resolved, json_files, fm_index, findings)
        _scan_python_ast_slicers_and_fences(resolved, py_files, findings)
        _scan_shell_scripts(resolved, sh_files, findings)

    _scan_benchmarks_and_symlinks(
        resolved,
        extra_bench_dirs=extra_bench_dirs or [],
        extra_data_dirs=extra_data_dirs or [],
        mode=mode,
        findings=findings,
    )

    hard_errors = [f for f in findings if f.tier == "error"]
    advisories = [f for f in findings if f.tier == "advisory"]
    shown = hard_errors if errors_only else findings

    return {
        "root": str(resolved),
        "mode": mode,
        "summary": {
            "scanned_markdown": len(md_files),
            "scanned_python": len(py_files),
            "scanned_shell": len(sh_files),
            "scanned_json_or_jsonl": len(json_files),
            "hard_errors": len(hard_errors),
            "advisories": len(advisories),
            "active_findings": len(shown),
        },
        "findings": [asdict(f) for f in shown],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scan repository for Agent data-contract, truncation-envelope, symlink, and benchmark-leakage issues."
    )
    parser.add_argument("--root", default=".", help="Repository root path (default: .)")
    parser.add_argument(
        "--mode",
        choices=("auto", "all", "contract", "bench"),
        default="auto",
        help="Scan scope: auto (default), all, contract, or bench",
    )
    parser.add_argument(
        "--bench-dirs",
        default="",
        help="Optional comma-separated extra benchmark directory names",
    )
    parser.add_argument(
        "--data-dirs",
        default="",
        help="Optional comma-separated extra data/corpus directory names",
    )
    parser.add_argument(
        "--errors-only",
        action="store_true",
        help="Report only deterministic hard_errors (tier='error') and exit 1 if any exist",
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report")
    args = parser.parse_args()

    if not Path(args.root).is_dir():
        print(f"[agent_data_bench_scan] Error: directory not found: {args.root}", file=sys.stderr)
        return 2

    extra_bench = [x.strip() for x in args.bench_dirs.split(",") if x.strip()]
    extra_data = [x.strip() for x in args.data_dirs.split(",") if x.strip()]

    report = scan_repository(
        Path(args.root),
        mode=args.mode,
        extra_bench_dirs=extra_bench,
        extra_data_dirs=extra_data,
        errors_only=args.errors_only,
    )
    summ = report["summary"]
    exit_rc = 1 if (args.errors_only and summ["hard_errors"] > 0) else 0

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return exit_rc

    print(
        f"=== Agent Data & Benchmark Guard ({report['root']}) ===\n"
        f"Scanned: md={summ['scanned_markdown']}, py={summ['scanned_python']}, "
        f"sh={summ['scanned_shell']}, json/jsonl={summ['scanned_json_or_jsonl']} | "
        f"hard_errors={summ['hard_errors']}, advisories={summ['advisories']}"
    )
    if not report["findings"]:
        print("  [CLEAN] 0 findings detected.")
        return exit_rc

    for item in report["findings"]:
        badge = "ERROR" if item["tier"] == "error" else "ADVISORY"
        print(
            f"  [{badge}] {item['kind']} ({item['law']}) @ {item['path']}:{item['line']} [{item['target']}]\n"
            f"    -> {item['detail']}"
        )
    return exit_rc


if __name__ == "__main__":
    sys.exit(main())
