#!/usr/bin/env python3
"""Zero-Dependency Full-Repo Documentation Truth Scanner (`doc_truth_scan.py`).

Layer-1 deterministic pre-scanner for `doc-truth-reconciler`:
1. Discovers & classifies all documentation/rule/skill/config-template assets across 5 layers:
   - L1_rules          : Root README, AGENTS.md, CLAUDE.md, GEMINI.md, .cursorrules, .agents/rules/*
   - L2_design         : Architecture, design, RFC, ADR, and spec Markdown documents
   - L3_eval_roadmap   : STATUS, ROADMAP, CHANGELOG, evaluation/audit/review/summary/methodology docs
   - L4_sub_readme_cfg : Subdirectory README.md files & *.example.* / .env.example templates
   - L5_agent_skills   : Workspace & plugin SKILL.md definitions
2. Indexes multi-language source ground truth (Python AST + TS/JS/Go/Rust/Java declarations,
   CLI flags, source tokens, real file paths, and file line counts).
3. Performs deterministic reverse checks with explicit scope exemptions:
   - `dead_path` & `line_anchor_oob` (with `difflib` path suggestions; `[设计预留 / 待实装]` exempted)
   - `phantom_symbol` (missing function/class identifiers + `close_matches` rename candidates)
   - `blame_append_only_skew` (intra-file `git blame` epoch gap catching Append-Only Syndrome)
   - `stale_l3_doc` (`L3` evaluation/roadmap docs lagging behind `src/` code commits)
   - `deprecated_term_leak` (abandoned paradigm terms outside `Changelog` / `[历史方案 / 已废弃]`)

Compatible with Python 3.9+ standard library only (zero third-party packages).
"""

from __future__ import annotations

import argparse
import ast
import difflib
import json
import os
import re
import subprocess
import sys
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

IGNORE_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "env",
    "vendor",
    "dist",
    "build",
    "out",
    ".next",
    ".nuxt",
    "target",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    "coverage",
    ".runs",
    ".idea",
    ".vscode",
}

CODE_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".swift",
    ".c",
    ".cc",
    ".cpp",
    ".h",
    ".hpp",
    ".rb",
    ".php",
    ".sh",
    ".bash",
    ".zsh",
}

REPO_PATH_EXTENSIONS = CODE_EXTENSIONS | {
    ".md",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".sql",
    ".graphql",
    ".proto",
    ".svg",
    ".html",
    ".css",
    ".scss",
}

KNOWN_REPO_PREFIXES = (
    "src/",
    "app/",
    "apps/",
    "pkg/",
    "packages/",
    "internal/",
    "cmd/",
    "lib/",
    "libs/",
    "core/",
    "server/",
    "client/",
    "web/",
    "api/",
    "scripts/",
    "docs/",
    "design/",
    "adr/",
    "tests/",
    "test/",
    "evals/",
    "plugins/",
    "skills/",
    "rules/",
    "config/",
    "configs/",
    ".agents/",
    ".github/",
)

L1_ROOT_FILENAMES = {
    "readme.md",
    "agents.md",
    "claude.md",
    "gemini.md",
    ".cursorrules",
    ".windsurfrules",
    "contributing.md",
}

L3_NAME_RE = re.compile(
    r"(status|roadmap|changelog|changes|history|eval|evaluation|report|audit|review|"
    r"closeout|summary|methodology|retrospective|boundary|pain|bottleneck|milestone)",
    re.IGNORECASE,
)

CONFIG_TEMPLATE_RE = re.compile(
    r"(\.example(\.[A-Za-z0-9_-]+)?$|\.sample(\.[A-Za-z0-9_-]+)?$|^\.env\.example$|example.*\.(ya?ml|json|toml|ini|env)$)",
    re.IGNORECASE,
)

PLANNED_EXEMPT_RE = re.compile(
    r"(\[\s*(?:设计预留|待实装|待开发|规划中|未实装|远期规划|Planned|Unimplemented|Design\s+Reserved|Future\s+Work)[^\]]*\]"
    r"|TODO\s*\(\s*confirm\s*\)|【\s*(?:待补|待确认|待实装)[^】]*】)",
    re.IGNORECASE,
)

HISTORICAL_HEADING_RE = re.compile(
    r"(变更记录|更新日志|历史演进|历史背景|演进历程|否定方案|废弃方案|已废弃|已闭环|已完成|淘汰方案|"
    r"changelog|change\s+log|release\s+notes|historical|deprecated|superseded|rejected\s+alternatives|"
    r"resolved\s+issues|closed\s+bottlenecks)",
    re.IGNORECASE,
)

HISTORICAL_INLINE_RE = re.compile(
    r"(\[\s*(?:历史方案|已废弃|已闭环|已淘汰|Historical|Deprecated|Superseded|Resolved)[^\]]*\])",
    re.IGNORECASE,
)

TAIL_APPEND_HEADING_RE = re.compile(
    r"(变更记录|更新日志|changelog|milestone|阶段更新|新增|演进|补充说明|\bM\d{1,2}\b|\bv\d+\.\d+)",
    re.IGNORECASE,
)

HEADING_LINE_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
FENCE_LINE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
INLINE_CODE_RE = re.compile(r"(?<!`)`([^`\n]{2,140})`(?!`)")

PATH_ANCHOR_RE = re.compile(r"^(.+?)(?:#L(\d+)(?:-L?(\d+))?|:(\d+)(?:-\d+)?)$")

STDLIB_AND_ECOSYSTEM_ALLOWLIST = {
    # Python builtins / exceptions / stdlib / common testing & typing
    "__init__",
    "__main__",
    "__name__",
    "__file__",
    "__all__",
    "__dict__",
    "__enter__",
    "__exit__",
    "__repr__",
    "__str__",
    "__len__",
    "__iter__",
    "__getitem__",
    "Exception",
    "BaseException",
    "ValueError",
    "TypeError",
    "KeyError",
    "IndexError",
    "AttributeError",
    "RuntimeError",
    "NotImplementedError",
    "FileNotFoundError",
    "PermissionError",
    "TimeoutError",
    "AssertionError",
    "OSError",
    "IOError",
    "StopIteration",
    " asyncioError",
    " TestCase",
    "TestCase",
    "MagicMock",
    "AsyncMock",
    " MonkeyPatch",
    "SequenceMatcher",
    "ArgumentParser",
    "CompletedProcess",
    "TemporaryDirectory",
    "NamedTemporaryFile",
    "Path",
    "PurePath",
    "PosixPath",
    "Counter",
    "defaultdict",
    "OrderedDict",
    "dataclass",
    "TypedDict",
    "NamedTuple",
    "Protocol",
    "Optional",
    "Callable",
    "Iterable",
    "Iterator",
    "Sequence",
    "Mapping",
    "Any",
    # Common web / JS / TS / Go / Rust / LLM Agent runtime identifiers
    "BaseModel",
    "FieldInfo",
    "ConfigDict",
    "ValidationError",
    "FastAPI",
    "APIRouter",
    "HTTPException",
    "JSONResponse",
    "StreamingResponse",
    "Request",
    "Response",
    "NextRequest",
    "NextResponse",
    "AbortController",
    "URLSearchParams",
    "EventEmitter",
    "ReadableStream",
    "Promise",
    "ArrayBuffer",
    "ErrorBoundary",
    "StrictMode",
    "QueryClient",
    "DataFrame",
    "NDArray",
    # Antigravity / MCP built-in tool names commonly referenced in skill/rule docs
    "run_command",
    "read_file",
    "write_file",
    "edit_file",
    "ask_question",
    "invoke_subagent",
    "define_subagent",
    "manage_subagents",
    "send_message",
    "manage_task",
    "update_focus",
    "update_steps",
    "search_web",
    "search_marketplace",
    "run_workflow",
    "call_mcp_tool",
    "list_resources",
    "read_resource",
    "list_plugin_accounts",
    "get_design_context",
    "get_motion_context",
    "create_new_file",
    "generate_diagram",
    "use_figma",
    "requestIdleCallback",
    "setInputFiles",
    "NotificationTimeoutSeconds",
    "WaitMsBeforeAsync",
    "CommandLine",
    "TimerCondition",
    "ConversationIds",
    "ArtifactMetadata",
    "RequestFeedback",
    "UserFacing",
}

PLACEHOLDER_SYMBOL_STEMS = {
    "foo_bar",
    "my_func",
    "my_function",
    "some_func",
    "example_func",
    "do_something",
    "your_module",
    "MyClass",
    "SomeClass",
    "ExampleClass",
    "FooBar",
}


@dataclass
class DocSection:
    level: int
    title: str
    start_line: int
    end_line: int
    planned_exempt: bool = False
    historical_exempt: bool = False


@dataclass
class CodeTruthIndex:
    rel_files: set[str] = field(default_factory=set)
    rel_dirs: set[str] = field(default_factory=set)
    file_line_counts: dict[str, int] = field(default_factory=dict)
    basename_to_paths: dict[str, list[str]] = field(default_factory=dict)
    defined_symbols: set[str] = field(default_factory=set)
    cli_flags: set[str] = field(default_factory=set)
    all_code_words: set[str] = field(default_factory=set)


def run_git(cwd: Path, *args: str, timeout: int = 8) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout
    except Exception as exc:
        return 1, str(exc)


def should_ignore(rel_parts: tuple[str, ...]) -> bool:
    for part in rel_parts[:-1]:
        if part in IGNORE_DIRS:
            return True
        if part.startswith(".") and part not in {".agents", ".github"}:
            return True
    if rel_parts and rel_parts[-1] in {".DS_Store"}:
        return True
    return False


def classify_doc_asset(rel_path: str) -> str | None:
    p = Path(rel_path)
    parts = p.parts
    name_lower = p.name.lower()

    if len(parts) == 1 and name_lower in L1_ROOT_FILENAMES:
        return "L1_rules"
    if rel_path == ".github/copilot-instructions.md":
        return "L1_rules"
    if len(parts) >= 2 and parts[0] == ".agents" and parts[1] == "rules" and name_lower.endswith(".md"):
        return "L1_rules"
    if len(parts) >= 3 and parts[0] == "plugins" and "rules" in parts and name_lower.endswith(".md"):
        return "L1_rules"

    if name_lower == "skill.md" or ("skills" in parts[:-1] and name_lower.endswith((".md", ".mdx"))):
        return "L5_agent_skills"

    if CONFIG_TEMPLATE_RE.search(p.name):
        return "L4_sub_readme_cfg"

    if not name_lower.endswith((".md", ".mdx")):
        return None

    if len(parts) > 1 and name_lower == "readme.md":
        if parts[0].lower() in {"docs", "design", "adr", "rfc", "specs"}:
            return "L2_design"
        return "L4_sub_readme_cfg"

    if L3_NAME_RE.search(p.stem) or any(L3_NAME_RE.search(seg) for seg in parts[:-1]):
        return "L3_eval_roadmap"

    return "L2_design"


def _extract_python_symbols(text: str, defined: set[str], cli_flags: set[str]) -> None:
    for m in re.finditer(r"""(?:add_argument|option)\(\s*['"](--[A-Za-z0-9][A-Za-z0-9_-]*)['"]""", text):
        cli_flags.add(m.group(1))
    try:
        tree = ast.parse(text)
    except SyntaxError:
        for m in re.finditer(r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(", text, re.MULTILINE):
            defined.add(m.group(1))
        for m in re.finditer(r"^\s*class\s+([A-Za-z_]\w*)\b", text, re.MULTILINE):
            defined.add(m.group(1))
        return

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and len(tgt.id) >= 3:
                    defined.add(tgt.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if len(node.target.id) >= 3:
                defined.add(node.target.id)


def _extract_other_lang_symbols(ext: str, text: str, defined: set[str], cli_flags: set[str]) -> None:
    for m in re.finditer(r"""['"](--[A-Za-z0-9][A-Za-z0-9_-]{2,})['"]""", text):
        cli_flags.add(m.group(1))

    if ext in {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}:
        patterns = (
            r"\b(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)",
            r"\b(?:export\s+)?(?:abstract\s+)?(?:class|interface|type|enum)\s+([A-Za-z_$][\w$]*)",
            r"\b(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=",
        )
    elif ext == ".go":
        patterns = (
            r"\bfunc\s+(?:\([^)]+\)\s*)?([A-Za-z_]\w*)\s*\(",
            r"\btype\s+([A-Za-z_]\w*)\s+(?:struct|interface|func|[A-Za-z0-9_.\[\]*]+)",
        )
    elif ext == ".rs":
        patterns = (
            r"\b(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)",
            r"\b(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait|type|const)\s+([A-Za-z_]\w*)",
        )
    elif ext in {".java", ".kt"}:
        patterns = (
            r"\b(?:class|interface|enum|record|object|fun)\s+([A-Za-z_]\w*)",
            r"\b(?:public|protected|private|static|final|\s)+[A-Za-z0-9_<>\[\], ?]+\s+([A-Za-z_]\w*)\s*\(",
        )
    elif ext in {".sh", ".bash", ".zsh"}:
        patterns = (r"^\s*([A-Za-z_]\w*)\s*\(\)\s*\{",)
    else:
        patterns = ()

    for pat in patterns:
        for m in re.finditer(pat, text, re.MULTILINE):
            defined.add(m.group(1))


def build_repo_index(root: Path) -> tuple[dict[str, list[str]], CodeTruthIndex]:
    docs_by_layer: dict[str, list[str]] = {
        "L1_rules": [],
        "L2_design": [],
        "L3_eval_roadmap": [],
        "L4_sub_readme_cfg": [],
        "L5_agent_skills": [],
    }
    truth = CodeTruthIndex()

    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir_path = Path(dirpath).relative_to(root)
        dirnames[:] = [
            d
            for d in sorted(dirnames)
            if d not in IGNORE_DIRS and not (d.startswith(".") and d not in {".agents", ".github"})
        ]
        if rel_dir_path != Path("."):
            truth.rel_dirs.add(rel_dir_path.as_posix())

        for fname in sorted(filenames):
            fp = Path(dirpath) / fname
            rel_parts = fp.relative_to(root).parts
            if should_ignore(rel_parts):
                continue
            rel_posix = fp.relative_to(root).as_posix()
            truth.rel_files.add(rel_posix)
            truth.basename_to_paths.setdefault(fname, []).append(rel_posix)

            # Incorporate file stem as a known module name
            if fp.suffix in CODE_EXTENSIONS and fp.stem != "__init__":
                truth.defined_symbols.add(fp.stem)

            layer = classify_doc_asset(rel_posix)
            if layer:
                docs_by_layer[layer].append(rel_posix)

            ext = fp.suffix.lower()
            if ext in REPO_PATH_EXTENSIONS or layer:
                try:
                    content = fp.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    continue
                truth.file_line_counts[rel_posix] = max(1, len(content.splitlines()))

                if ext in CODE_EXTENSIONS or (not layer and ext in {".json", ".yaml", ".yml", ".toml"}):
                    for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", content):
                        truth.all_code_words.add(tok)
                    if ext == ".py":
                        _extract_python_symbols(content, truth.defined_symbols, truth.cli_flags)
                    elif ext in CODE_EXTENSIONS:
                        _extract_other_lang_symbols(ext, content, truth.defined_symbols, truth.cli_flags)

    return docs_by_layer, truth


def parse_markdown_sections(lines: list[str]) -> tuple[list[DocSection], set[int]]:
    """Parse Markdown headings outside fenced code blocks and return sections + fenced line numbers."""
    fenced_lines: set[int] = set()
    in_fence = False
    fence_marker = ""
    raw_headings: list[tuple[int, int, str]] = []

    for idx, line in enumerate(lines, start=1):
        fm = FENCE_LINE_RE.match(line)
        if fm:
            marker_char = fm.group(1)[0]
            if not in_fence:
                in_fence = True
                fence_marker = marker_char
                fenced_lines.add(idx)
                continue
            if marker_char == fence_marker:
                in_fence = False
                fence_marker = ""
                fenced_lines.add(idx)
                continue
        if in_fence:
            fenced_lines.add(idx)
            continue

        hm = HEADING_LINE_RE.match(line)
        if hm:
            raw_headings.append((idx, len(hm.group(1)), hm.group(2).strip()))

    if not raw_headings:
        return [
            DocSection(
                level=1,
                title="(Document Root)",
                start_line=1,
                end_line=max(1, len(lines)),
            )
        ], fenced_lines

    sections: list[DocSection] = []
    ancestor_stack: list[tuple[int, bool, bool]] = []

    if raw_headings[0][0] > 1:
        sections.append(
            DocSection(
                level=1,
                title="(Preamble)",
                start_line=1,
                end_line=raw_headings[0][0] - 1,
            )
        )

    for i, (start_ln, lvl, title) in enumerate(raw_headings):
        end_ln = (raw_headings[i + 1][0] - 1) if (i + 1 < len(raw_headings)) else len(lines)
        while ancestor_stack and ancestor_stack[-1][0] >= lvl:
            ancestor_stack.pop()

        parent_planned = any(item[1] for item in ancestor_stack)
        parent_hist = any(item[2] for item in ancestor_stack)

        # Also inspect immediate section lead-in (first 3 lines after heading) for blockquote/callout badges
        lead_snippet = "\n".join(lines[start_ln - 1 : min(end_ln, start_ln + 3)])
        own_planned = bool(PLANNED_EXEMPT_RE.search(title) or PLANNED_EXEMPT_RE.search(lead_snippet))
        own_hist = bool(HISTORICAL_HEADING_RE.search(title) or HISTORICAL_INLINE_RE.search(title))

        planned_flag = parent_planned or own_planned
        hist_flag = parent_hist or own_hist
        ancestor_stack.append((lvl, planned_flag, hist_flag))
        sections.append(
            DocSection(
                level=lvl,
                title=title,
                start_line=start_ln,
                end_line=end_ln,
                planned_exempt=planned_flag,
                historical_exempt=hist_flag,
            )
        )

    return sections, fenced_lines


def section_at_line(sections: list[DocSection], line_no: int) -> DocSection:
    for sec in sections:
        if sec.start_line <= line_no <= sec.end_line:
            return sec
    return sections[-1]


def split_identifier_stems(name: str) -> set[str]:
    cleaned = name.strip("_")
    parts = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", cleaned).lower().split("_")
    return {p for p in parts if len(p) >= 3 and not p.isdigit()}


def find_close_symbols(target: str, candidates: set[str], limit: int = 3) -> list[str]:
    if not candidates:
        return []
    tgt_lower = target.lower()
    tgt_stems = split_identifier_stems(target)
    scored: list[tuple[float, str]] = []

    for cand in candidates:
        if cand == target or len(cand) < 4:
            continue
        seq_ratio = difflib.SequenceMatcher(None, tgt_lower, cand.lower()).ratio()
        cand_stems = split_identifier_stems(cand)
        shared = len(tgt_stems & cand_stems)
        union = max(1, len(tgt_stems | cand_stems))
        stem_bonus = 0.25 * (shared / union) if shared >= 1 else 0.0
        score = seq_ratio + stem_bonus
        if seq_ratio >= 0.64 or (shared >= 2 and score >= 0.50) or (shared >= 1 and seq_ratio >= 0.46):
            scored.append((score, cand))

    scored.sort(key=lambda x: (-x[0], x[1]))
    return [c for _, c in scored[:limit]]


def find_close_paths(target_path: str, truth: CodeTruthIndex, limit: int = 3) -> list[str]:
    base = Path(target_path).name
    exact_base_hits = truth.basename_to_paths.get(base, [])
    if exact_base_hits:
        return exact_base_hits[:limit]
    return difflib.get_close_matches(target_path, sorted(truth.rel_files), n=limit, cutoff=0.55)


def looks_like_repo_path_token(token: str) -> bool:
    t = token.strip()
    if not t or " " in t or "\t" in t:
        return False
    if any(ch in t for ch in ("*", "?", "<", ">", "{", "}", "$", "|", ";", "=")):
        return False
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", t):
        return False
    # Ignore home-directory or external absolute paths
    if t.startswith(("~/", "/Users/", "/home/", "/Volumes/", "/tmp/", "/var/", "/etc/", "/opt/", "/usr/")):
        return False

    base_part = PATH_ANCHOR_RE.match(t)
    clean_t = base_part.group(1) if base_part else t
    clean_t = clean_t.rstrip("/")
    if not clean_t:
        return False

    stripped_rel = re.sub(r"^(?:\.\./)+", "", clean_t)
    if ".." in stripped_rel:
        return False

    ext = Path(clean_t).suffix.lower()
    if ext not in REPO_PATH_EXTENSIONS:
        return False

    if clean_t.startswith(("./", "../")):
        return True

    if clean_t.startswith(KNOWN_REPO_PREFIXES):
        return True

    if "/" in clean_t:
        first_seg = clean_t.split("/", 1)[0]
        if first_seg.lower() not in {"http", "https", "application", "text", "image", "origin"}:
            return True
    return False


def resolve_doc_path_ref(
    raw_ref: str,
    doc_rel_path: str,
    root: Path,
    truth: CodeTruthIndex,
    is_markdown_link: bool,
) -> tuple[str | None, int | None, int | None, str | None]:
    """Return (resolved_rel_path_or_missing_norm, start_line, end_line, error_kind)."""
    ref = raw_ref.strip()
    if not ref or ref.startswith("#"):
        return None, None, None, None

    if ref.startswith("file://"):
        file_uri_path = urllib.parse.unquote(ref[len("file://") :])
        m_anchor = PATH_ANCHOR_RE.match(file_uri_path)
        clean_abs = m_anchor.group(1) if m_anchor else file_uri_path
        ln_start = int(m_anchor.group(2) or m_anchor.group(4)) if m_anchor and (m_anchor.group(2) or m_anchor.group(4)) else None
        ln_end = int(m_anchor.group(3)) if m_anchor and m_anchor.group(3) else None
        try:
            rel_inside = Path(clean_abs).resolve().relative_to(root.resolve()).as_posix()
        except Exception:
            return None, None, None, None
        if rel_inside not in truth.rel_files and rel_inside not in truth.rel_dirs:
            return rel_inside, ln_start, ln_end, "dead_path"
        if ln_start and rel_inside in truth.file_line_counts:
            max_ln = truth.file_line_counts[rel_inside]
            if ln_start > max_ln or (ln_end and ln_end > max_ln):
                return rel_inside, ln_start, ln_end, "line_anchor_oob"
        return rel_inside, ln_start, ln_end, None

    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", ref):
        return None, None, None, None
    if ref.startswith(("~/", "/")):
        return None, None, None, None
    if any(ch in ref for ch in ("*", "<", ">", "{", "}", "$")):
        return None, None, None, None

    m_anchor = PATH_ANCHOR_RE.match(ref)
    if m_anchor:
        path_only = m_anchor.group(1)
        ln_start = int(m_anchor.group(2) or m_anchor.group(4)) if (m_anchor.group(2) or m_anchor.group(4)) else None
        ln_end = int(m_anchor.group(3)) if m_anchor.group(3) else None
    else:
        # Strip non-line heading anchor `#section-slug`
        path_only = ref.split("#", 1)[0]
        ln_start, ln_end = None, None

    path_only = urllib.parse.unquote(path_only).rstrip("/")
    if not path_only:
        return None, None, None, None

    if (
        not is_markdown_link
        and doc_rel_path.startswith("plugins/")
        and "/skills/" in doc_rel_path
        and not path_only.startswith(("./", "../", "plugins/"))
    ):
        return None, None, None, None

    doc_parent = (root / doc_rel_path).parent
    candidates_to_check: list[Path] = []
    if path_only.startswith(("./", "../")) or is_markdown_link:
        candidates_to_check.append((doc_parent / path_only).resolve())
        candidates_to_check.append((root / path_only).resolve())
    else:
        candidates_to_check.append((root / path_only).resolve())
        candidates_to_check.append((doc_parent / path_only).resolve())

    root_resolved = root.resolve()
    for cand in candidates_to_check:
        try:
            rel_cand = cand.relative_to(root_resolved).as_posix()
        except ValueError:
            continue
        if rel_cand in truth.rel_files or rel_cand in truth.rel_dirs or rel_cand == ".":
            if ln_start and rel_cand in truth.file_line_counts:
                max_ln = truth.file_line_counts[rel_cand]
                if ln_start > max_ln or (ln_end and ln_end > max_ln):
                    return rel_cand, ln_start, ln_end, "line_anchor_oob"
            return rel_cand, ln_start, ln_end, None

    if not is_markdown_link and not path_only.startswith(("./", "../")) and "/" in path_only:
        first_seg = path_only.split("/", 1)[0]
        if first_seg not in truth.rel_dirs:
            suffix_target = "/" + path_only
            suffix_hits = [f for f in truth.rel_files if f.endswith(suffix_target)]
            if len(suffix_hits) == 1:
                hit = suffix_hits[0]
                if ln_start and hit in truth.file_line_counts and ln_start > truth.file_line_counts[hit]:
                    return hit, ln_start, ln_end, "line_anchor_oob"
                return hit, ln_start, ln_end, None

    # Missing! Normalize relative display path
    norm_missing = path_only[2:] if path_only.startswith("./") else path_only
    return norm_missing, ln_start, ln_end, "dead_path"


def extract_symbol_candidate(span: str) -> tuple[str | None, bool]:
    """Return (symbol_name, is_explicit_call_or_flag) if inline code span looks like a code symbol."""
    s = span.strip()
    if not s or " " in s or "/" in s or "\\" in s:
        return None, False

    # CLI long flag: `--some-flag` (only check if multi-segment or >= 6 chars)
    m_flag = re.match(r"^(--[a-zA-Z0-9][a-zA-Z0-9_-]{3,})(?:=.*)?$", s)
    if m_flag:
        return m_flag.group(1), True

    # Explicit function/method call: `foo_bar(...)` or `mod.foo_bar(...)`
    m_call = re.match(r"^(?:[A-Za-z_]\w*\.)?([A-Za-z_]\w*)\([^)]*\)$", s)
    if m_call:
        ident = m_call.group(1)
        if len(ident) >= 4:
            return ident, True
        return None, False

    # Bare identifier without `()`: require >= 2 underscores (`compute_r2_coverage`, `_find_paths`)
    # or >= 3 PascalCase humps (`WorkspaceStoreService`) to avoid generic 2-word prose/config terms.
    m_snake = re.match(r"^(_?[a-z][a-z0-9]*(?:_[a-z0-9]+){2,})$", s)
    if m_snake and len(m_snake.group(1).strip("_")) >= 10:
        return m_snake.group(1), False

    m_pascal = re.match(r"^([A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+){2,})$", s)
    if m_pascal and len(m_pascal.group(1)) >= 10:
        return m_pascal.group(1), False

    return None, False


def collect_git_timeline(root: Path) -> tuple[bool, dict[str, int], set[int], list[tuple[str, str]]]:
    """Return (git_ok, sha_to_rank, code_touch_ranks, recent_commit_subjects)."""
    rc, rev_out = run_git(root, "rev-list", "--reverse", "HEAD")
    if rc != 0 or not rev_out.strip():
        return False, {}, set(), []

    shas = [ln.strip() for ln in rev_out.splitlines() if ln.strip()]
    sha_to_rank = {sha: idx for idx, sha in enumerate(shas)}

    code_ranks: set[int] = set()
    rc_log, log_out = run_git(root, "log", "--name-only", "--pretty=format:__COMMIT__%H", "-n", "200")
    if rc_log == 0:
        curr_rank: int | None = None
        for raw in log_out.splitlines():
            line = raw.strip()
            if not line:
                continue
            if line.startswith("__COMMIT__"):
                sha = line[len("__COMMIT__") :]
                curr_rank = sha_to_rank.get(sha)
            elif curr_rank is not None:
                ext = Path(line).suffix.lower()
                if ext in CODE_EXTENSIONS and classify_doc_asset(line) is None:
                    code_ranks.add(curr_rank)

    recent_subjects: list[tuple[str, str]] = []
    rc_sub, sub_out = run_git(root, "log", "--pretty=format:%h\t%s", "-n", "30")
    if rc_sub == 0:
        for ln in sub_out.splitlines():
            if "\t" in ln:
                h, subj = ln.split("\t", 1)
                recent_subjects.append((h, subj))

    return True, sha_to_rank, code_ranks, recent_subjects


def check_git_staleness_and_blame_skew(
    root: Path,
    doc_rel: str,
    layer: str,
    sections: list[DocSection],
    sha_to_rank: dict[str, int],
    code_ranks: set[int],
    stale_commit_gap: int,
    blame_skew_commits: int,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if not sha_to_rank:
        return findings

    latest_code_rank = max(code_ranks) if code_ranks else -1

    # 1. Check L3 evaluation/roadmap commit-lag staleness against code commits
    # Skip frozen version-tagged snapshots (e.g., `evals/reports/v0.0.1-baseline.md` or `archive/*`)
    is_frozen_snapshot = bool(re.search(r"(?:^|/)v\d+\.\d+\.\d+[-_.]|/archive/", doc_rel, re.IGNORECASE))
    if layer == "L3_eval_roadmap" and latest_code_rank >= 0 and not is_frozen_snapshot:
        rc_dirty, dirty_out = run_git(root, "status", "--porcelain", "--", doc_rel)
        is_working_tree_modified = rc_dirty == 0 and bool(dirty_out.strip())
        if not is_working_tree_modified:
            rc_last, last_sha_out = run_git(root, "log", "-n", "1", "--pretty=format:%H", "--", doc_rel)
            last_sha = last_sha_out.strip()
            if rc_last == 0 and last_sha in sha_to_rank:
                doc_rank = sha_to_rank[last_sha]
                code_commits_after = sum(1 for r in code_ranks if r > doc_rank)
                if code_commits_after >= stale_commit_gap:
                    findings.append(
                        {
                            "severity": "high",
                            "kind": "stale_l3_doc",
                            "layer": layer,
                            "doc_path": doc_rel,
                            "line": 1,
                            "section": sections[0].title if sections else "(Document Root)",
                            "target": f"{code_commits_after}_code_commits_behind",
                            "close_matches": [],
                            "detail": (
                                f"L3 planning/eval doc lags behind {code_commits_after} subsequent code commits "
                                f"(high context-poisoning risk)."
                            ),
                            "exempted": False,
                        }
                    )

    # 2. Check intra-file Append-Only blame skew across sections (>= 2 level-2+ sections)
    real_secs = [s for s in sections if s.level >= 2 and s.title not in {"(Document Root)", "(Preamble)"}]
    if len(real_secs) < 2 or layer not in {"L1_rules", "L2_design", "L3_eval_roadmap"}:
        return findings

    rc_blame, blame_out = run_git(root, "blame", "--line-porcelain", "--", doc_rel)
    if rc_blame != 0 or not blame_out:
        return findings

    uncommitted_rank = len(sha_to_rank)
    line_ranks: dict[int, int] = {}
    for raw in blame_out.splitlines():
        m_head = re.match(r"^([0-9a-f]{40})\s+\d+\s+(\d+)", raw)
        if m_head:
            pending_sha = m_head.group(1)
            lineno = int(m_head.group(2))
            if pending_sha == "0" * 40:
                line_ranks[lineno] = uncommitted_rank
            elif pending_sha in sha_to_rank:
                line_ranks[lineno] = sha_to_rank[pending_sha]

    if not line_ranks:
        return findings

    try:
        doc_lines = (root / doc_rel).read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return findings

    sec_Newest: list[tuple[int, DocSection, int]] = []
    for idx, sec in enumerate(real_secs):
        ranks_in_sec = [
            line_ranks[ln]
            for ln in range(sec.start_line, sec.end_line + 1)
            if ln in line_ranks
            and ln <= len(doc_lines)
            and doc_lines[ln - 1].strip()
            and doc_lines[ln - 1].strip() != "---"
        ]
        if ranks_in_sec:
            sec_Newest.append((idx, sec, max(ranks_in_sec)))

    if len(sec_Newest) < 2:
        return findings

    # Identify tail update / changelog / milestone sections modified recently
    max_file_rank = max(r for _, _, r in sec_Newest)
    tail_anchors = [
        (idx, sec, r)
        for idx, sec, r in sec_Newest
        if r == max_file_rank
        and (idx >= len(real_secs) // 2 or TAIL_APPEND_HEADING_RE.search(sec.title))
    ]
    if not tail_anchors:
        return findings

    newest_tail_idx, newest_tail_sec, newest_tail_rank = tail_anchors[-1]
    for idx, sec, sec_max_rank in sec_Newest:
        if idx >= newest_tail_idx:
            continue
        if sec.historical_exempt or sec.planned_exempt:
            continue
        rank_gap = newest_tail_rank - sec_max_rank
        code_between = sum(1 for cr in code_ranks if sec_max_rank < cr <= newest_tail_rank)
        if rank_gap >= blame_skew_commits and code_between >= min(2, blame_skew_commits):
            findings.append(
                {
                    "severity": "medium",
                    "kind": "blame_append_only_skew",
                    "layer": layer,
                    "doc_path": doc_rel,
                    "line": sec.start_line,
                    "section": sec.title,
                    "target": sec.title,
                    "close_matches": [newest_tail_sec.title],
                    "detail": (
                        f"Early normative section untouched across {code_between} code commits while tail section "
                        f"'{newest_tail_sec.title}' was appended/updated ({rank_gap} commits newer)."
                    ),
                    "exempted": False,
                }
            )

    return findings


def scan_single_doc(
    root: Path,
    doc_rel: str,
    layer: str,
    truth: CodeTruthIndex,
    deprecated_terms: list[str],
    has_code_files: bool,
) -> tuple[list[DocSection], list[dict[str, Any]]]:
    fp = root / doc_rel
    try:
        text = fp.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return [], []

    lines = text.splitlines()
    if doc_rel.lower().endswith((".md", ".mdx")) or Path(doc_rel).name.lower() in L1_ROOT_FILENAMES:
        sections, fenced_lines = parse_markdown_sections(lines)
    else:
        sections = [DocSection(level=1, title="(Config Template)", start_line=1, end_line=max(1, len(lines)))]
        fenced_lines = set()

    findings: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, bool]] = set()

    dep_patterns = [
        (term, re.compile(r"(?<![A-Za-z0-9_])" + re.escape(term) + r"(?![A-Za-z0-9_])", re.IGNORECASE))
        for term in deprecated_terms
        if term.strip()
    ]

    for lineno, line in enumerate(lines, start=1):
        sec = section_at_line(sections, lineno)
        line_planned = bool(PLANNED_EXEMPT_RE.search(line))
        line_hist = bool(HISTORICAL_INLINE_RE.search(line))
        is_planned_exempt = sec.planned_exempt or line_planned
        is_hist_exempt = sec.historical_exempt or line_hist

        # 1. Deprecated paradigm term scan (checked on non-fenced prose & bullets)
        if lineno not in fenced_lines and dep_patterns:
            for raw_term, pat in dep_patterns:
                if pat.search(line):
                    exempted = is_hist_exempt
                    dedup = ("deprecated_term_leak", f"{sec.title}:{raw_term.lower()}", exempted)
                    if dedup not in seen_keys:
                        seen_keys.add(dedup)
                        findings.append(
                            {
                                "severity": "high",
                                "kind": "deprecated_term_leak",
                                "layer": layer,
                                "doc_path": doc_rel,
                                "line": lineno,
                                "section": sec.title,
                                "target": raw_term,
                                "close_matches": [],
                                "detail": (
                                    f"Deprecated paradigm/term '{raw_term}' appears in active section '{sec.title}'."
                                ),
                                "exempted": exempted,
                            }
                        )

        if lineno in fenced_lines:
            continue

        # 2. Markdown links `[...](path)`
        for m_link in MD_LINK_RE.finditer(line):
            raw_target = m_link.group(1)
            norm_path, ln_s, _, err_kind = resolve_doc_path_ref(
                raw_target, doc_rel, root, truth, is_markdown_link=True
            )
            if err_kind and norm_path:
                exempted = is_planned_exempt or is_hist_exempt
                dedup = (err_kind, norm_path, exempted)
                if dedup not in seen_keys:
                    seen_keys.add(dedup)
                    findings.append(
                        {
                            "severity": "high",
                            "kind": err_kind,
                            "layer": layer,
                            "doc_path": doc_rel,
                            "line": lineno,
                            "section": sec.title,
                            "target": raw_target if err_kind == "line_anchor_oob" else norm_path,
                            "close_matches": find_close_paths(norm_path, truth),
                            "detail": (
                                f"Line anchor #{ln_s} exceeds {norm_path} length ({truth.file_line_counts.get(norm_path)} lines)."
                                if err_kind == "line_anchor_oob"
                                else f"Referenced path '{norm_path}' does not exist on disk."
                            ),
                            "exempted": exempted,
                        }
                    )

        # 3. Inline backtick code spans: repo paths OR code symbols / CLI flags
        for m_code in INLINE_CODE_RE.finditer(line):
            span = m_code.group(1).strip()
            if looks_like_repo_path_token(span):
                norm_path, ln_s, _, err_kind = resolve_doc_path_ref(
                    span, doc_rel, root, truth, is_markdown_link=False
                )
                if err_kind and norm_path:
                    exempted = is_planned_exempt or is_hist_exempt
                    dedup = (err_kind, norm_path, exempted)
                    if dedup not in seen_keys:
                        seen_keys.add(dedup)
                        findings.append(
                            {
                                "severity": "high",
                                "kind": err_kind,
                                "layer": layer,
                                "doc_path": doc_rel,
                                "line": lineno,
                                "section": sec.title,
                                "target": span if err_kind == "line_anchor_oob" else norm_path,
                                "close_matches": find_close_paths(norm_path, truth),
                                "detail": (
                                    f"Line anchor #{ln_s} exceeds {norm_path} length ({truth.file_line_counts.get(norm_path)} lines)."
                                    if err_kind == "line_anchor_oob"
                                    else f"Backtick path '{norm_path}' missing on disk (unmarked planned module or dead path)."
                                ),
                                "exempted": exempted,
                            }
                        )
                continue

            if not has_code_files:
                continue

            sym, is_explicit_call_or_flag = extract_symbol_candidate(span)
            if not sym:
                continue

            if sym.startswith("--"):
                # Validate CLI flags when line references a repo script/module and repo defines CLI flags
                repo_script_names = {
                    Path(f).name for f in truth.rel_files if Path(f).suffix.lower() in CODE_EXTENSIONS
                }
                if (
                    truth.cli_flags
                    and any(sn in line for sn in repo_script_names)
                    and sym not in truth.cli_flags
                    and sym.lstrip("-") not in truth.all_code_words
                ):
                    # Check hyphen/underscore form in code words too
                    alt_key = sym.lstrip("-").replace("-", "_")
                    if alt_key not in truth.all_code_words:
                        exempted = is_planned_exempt or is_hist_exempt
                        dedup = ("phantom_symbol", sym, exempted)
                        if dedup not in seen_keys:
                            seen_keys.add(dedup)
                            findings.append(
                                {
                                    "severity": "medium",
                                    "kind": "phantom_symbol",
                                    "layer": layer,
                                    "doc_path": doc_rel,
                                    "line": lineno,
                                    "section": sec.title,
                                    "target": sym,
                                    "close_matches": difflib.get_close_matches(sym, sorted(truth.cli_flags), n=3, cutoff=0.55),
                                    "detail": f"CLI flag '{sym}' not found in codebase parser definitions.",
                                    "exempted": exempted,
                                }
                            )
                continue

            if sym in STDLIB_AND_ECOSYSTEM_ALLOWLIST or sym in PLACEHOLDER_SYMBOL_STEMS:
                continue

            if is_explicit_call_or_flag:
                exists_in_truth = sym in truth.defined_symbols or sym in truth.all_code_words
            else:
                exists_in_truth = sym in truth.defined_symbols or sym in truth.all_code_words

            if not exists_in_truth:
                exempted = is_planned_exempt or is_hist_exempt
                dedup = ("phantom_symbol", sym, exempted)
                if dedup not in seen_keys:
                    seen_keys.add(dedup)
                    findings.append(
                        {
                            "severity": "high" if is_explicit_call_or_flag else "medium",
                            "kind": "phantom_symbol",
                            "layer": layer,
                            "doc_path": doc_rel,
                            "line": lineno,
                            "section": sec.title,
                            "target": sym,
                            "close_matches": find_close_symbols(sym, truth.defined_symbols),
                            "detail": f"Symbol '{sym}' has zero matches in codebase definitions.",
                            "exempted": exempted,
                        }
                    )

    return sections, findings


TOC_START_MARKER = "<!-- agy-toc:start -->"
TOC_END_MARKER = "<!-- agy-toc:end -->"
TOC_ENTRY_RE = re.compile(r"\(`L(\d+)-L(\d+)`\)\s*$")
SPLIT_RECOMMEND_BYTES = 100_000


def _strip_existing_toc_block(lines: list[str]) -> list[str]:
    start_idx = -1
    end_idx = -1
    for i, ln in enumerate(lines[:120]):
        if ln.strip() == TOC_START_MARKER:
            start_idx = i
        elif start_idx >= 0 and ln.strip() == TOC_END_MARKER:
            end_idx = i
            break
    if start_idx < 0 or end_idx < start_idx:
        return list(lines)
    after = end_idx + 1
    if after < len(lines) and not lines[after].strip():
        after += 1
    return lines[:start_idx] + lines[after:]


def _select_toc_entries_with_subtree_bounds(
    sections: list[DocSection], total_lines: int
) -> list[tuple[DocSection, int, int]]:
    """Select H2 (and H3 when compact <= 28 entries) with full subtree [start, subtree_end] bounds."""
    lvl2_3 = [s for s in sections if s.level in {2, 3}]
    chosen = lvl2_3 if 1 <= len(lvl2_3) <= 28 else [s for s in sections if s.level == 2]
    if not chosen:
        return []
    out: list[tuple[DocSection, int, int]] = []
    for idx, sec in enumerate(sections):
        if sec not in chosen:
            continue
        sub_end = total_lines
        for nxt in sections[idx + 1 :]:
            if nxt.level <= sec.level:
                sub_end = nxt.start_line - 1
                break
        out.append((sec, sec.start_line, max(sec.start_line, sub_end)))
    return out


def sync_single_doc_toc(fp: Path) -> bool:
    """Insert or refresh exact L<start>-L<end> header TOC block in place. Returns True if modified."""
    orig_text = fp.read_text(encoding="utf-8", errors="replace")
    trailing_nl = "\n" if orig_text.endswith("\n") else ""
    clean_lines = _strip_existing_toc_block(orig_text.splitlines())
    sections, _ = parse_markdown_sections(clean_lines)
    entries = _select_toc_entries_with_subtree_bounds(sections, len(clean_lines))
    if not entries:
        return False

    # Insert right after H1 title (and immediate blank line), or at top of file
    insert_idx = 0
    for idx, ln in enumerate(clean_lines[:15]):
        if ln.startswith("# "):
            insert_idx = idx + 1
            while insert_idx < len(clean_lines) and not clean_lines[insert_idx].strip():
                insert_idx += 1
            break

    # Exact inserted block = start_marker + header + N bullets + end_marker + 1 blank line = N + 4 lines
    delta = len(entries) + 4
    toc_block = [
        TOC_START_MARKER,
        "> **章节行号索引（Section Line Map — 改后运行 `doc_truth_scan.py --sync-toc` 自动刷新）**",
    ]
    for sec, raw_s, raw_e in entries:
        shift = delta if (raw_s - 1) >= insert_idx else 0
        s_ln = raw_s + shift
        e_ln = raw_e + shift
        indent = "  " if sec.level == 3 else ""
        toc_block.append(f">{indent} - {sec.title} (`L{s_ln}-L{e_ln}`)")
    toc_block.append(TOC_END_MARKER)
    toc_block.append("")

    new_lines = clean_lines[:insert_idx] + toc_block + clean_lines[insert_idx:]
    new_text = "\n".join(new_lines) + (trailing_nl or "\n")
    if new_text != orig_text:
        fp.write_text(new_text, encoding="utf-8")
        return True
    return False


def check_large_doc_toc(
    root: Path,
    doc_rel: str,
    layer: str,
    sections: list[DocSection],
    large_doc_bytes: int,
) -> list[dict[str, Any]]:
    if layer not in {"L1_rules", "L2_design", "L3_eval_roadmap"} or not doc_rel.lower().endswith((".md", ".mdx")):
        return []
    fp = root / doc_rel
    try:
        raw_bytes = fp.stat().st_size
        lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return []

    expected_entries = _select_toc_entries_with_subtree_bounds(sections, len(lines))
    if not expected_entries:
        return []

    head_blob = "\n".join(lines[:120])
    has_toc = (TOC_START_MARKER in head_blob) and (TOC_END_MARKER in head_blob)
    if raw_bytes < large_doc_bytes and not has_toc:
        return []

    split_hint = " (>100KB: consider splitting into subdomain docs)" if raw_bytes >= SPLIT_RECOMMEND_BYTES else ""
    kb_size = round(raw_bytes / 1024, 1)

    if not has_toc:
        return [
            {
                "severity": "medium",
                "kind": "missing_large_doc_toc",
                "layer": layer,
                "doc_path": doc_rel,
                "line": 1,
                "section": sections[0].title if sections else "(Document Root)",
                "target": f"{kb_size}KB_missing_line_toc",
                "close_matches": [],
                "detail": (
                    f"Living doc is {kb_size}KB (>46KB read_file window) without a header Section Line Map; "
                    f"run `doc_truth_scan.py --root . --sync-toc`{split_hint}."
                ),
                "exempted": False,
            }
        ]

    # Validate TOC entries against actual subtree bounds (tolerance <= 5 lines)
    in_toc = False
    toc_ranges: list[tuple[int, int]] = []
    for ln in lines[:120]:
        s = ln.strip()
        if s == TOC_START_MARKER:
            in_toc = True
            continue
        if s == TOC_END_MARKER:
            break
        if in_toc:
            m = TOC_ENTRY_RE.search(s)
            if m:
                toc_ranges.append((int(m.group(1)), int(m.group(2))))

    max_drift = 0
    if len(toc_ranges) != len(expected_entries):
        max_drift = 999
    else:
        for (ts, te), (_, exp_s, exp_e) in zip(toc_ranges, expected_entries):
            max_drift = max(max_drift, abs(ts - exp_s), abs(te - exp_e))

    if max_drift > 5:
        return [
            {
                "severity": "medium",
                "kind": "stale_large_doc_toc",
                "layer": layer,
                "doc_path": doc_rel,
                "line": 1,
                "section": sections[0].title if sections else "(Document Root)",
                "target": f"toc_drift_{max_drift}_lines",
                "close_matches": [],
                "detail": (
                    f"Header Section Line Map drifted from actual headings (max_drift={max_drift} lines); "
                    f"run `doc_truth_scan.py --root . --sync-toc`{split_hint}."
                ),
                "exempted": False,
            }
        ]
    return []


def run_scan(
    root: Path,
    deprecated_terms: list[str],
    stale_commit_gap: int = 5,
    blame_skew_commits: int = 4,
    large_doc_bytes: int = 40_000,
    sync_toc: bool = False,
) -> dict[str, Any]:
    docs_by_layer, truth = build_repo_index(root)
    synced_toc_docs: list[str] = []
    if sync_toc:
        for layer in ("L1_rules", "L2_design", "L3_eval_roadmap"):
            for doc_rel in docs_by_layer[layer]:
                if not doc_rel.lower().endswith((".md", ".mdx")):
                    continue
                fp = root / doc_rel
                try:
                    raw_txt = fp.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    continue
                if fp.stat().st_size >= large_doc_bytes or TOC_START_MARKER in raw_txt[:4096]:
                    if sync_single_doc_toc(fp):
                        synced_toc_docs.append(doc_rel)
        if synced_toc_docs:
            docs_by_layer, truth = build_repo_index(root)

    git_ok, sha_to_rank, code_ranks, recent_subjects = collect_git_timeline(root)
    has_code_files = any(Path(f).suffix.lower() in CODE_EXTENSIONS for f in truth.rel_files)

    all_findings: list[dict[str, Any]] = []
    for layer in ("L1_rules", "L2_design", "L3_eval_roadmap", "L4_sub_readme_cfg", "L5_agent_skills"):
        for doc_rel in docs_by_layer[layer]:
            sections, doc_findings = scan_single_doc(
                root=root,
                doc_rel=doc_rel,
                layer=layer,
                truth=truth,
                deprecated_terms=deprecated_terms,
                has_code_files=has_code_files,
            )
            all_findings.extend(doc_findings)
            all_findings.extend(
                check_large_doc_toc(
                    root=root,
                    doc_rel=doc_rel,
                    layer=layer,
                    sections=sections,
                    large_doc_bytes=large_doc_bytes,
                )
            )
            if git_ok and sections:
                all_findings.extend(
                    check_git_staleness_and_blame_skew(
                        root=root,
                        doc_rel=doc_rel,
                        layer=layer,
                        sections=sections,
                        sha_to_rank=sha_to_rank,
                        code_ranks=code_ranks,
                        stale_commit_gap=stale_commit_gap,
                        blame_skew_commits=blame_skew_commits,
                    )
                )

    severity_rank = {"high": 0, "medium": 1, "low": 2}
    kind_rank = {
        "stale_l3_doc": 0,
        "dead_path": 1,
        "line_anchor_oob": 2,
        "phantom_symbol": 3,
        "deprecated_term_leak": 4,
        "blame_append_only_skew": 5,
        "missing_large_doc_toc": 6,
        "stale_large_doc_toc": 7,
    }
    all_findings.sort(
        key=lambda f: (
            1 if f["exempted"] else 0,
            severity_rank.get(f["severity"], 9),
            kind_rank.get(f["kind"], 9),
            f["doc_path"],
            f["line"],
        )
    )

    active = [f for f in all_findings if not f["exempted"]]
    exempted = [f for f in all_findings if f["exempted"]]

    return {
        "root": str(root),
        "git_available": git_ok,
        "inventory": {k: len(v) for k, v in docs_by_layer.items()},
        "docs_by_layer": docs_by_layer,
        "recent_commits_sample": [f"{h} {s}" for h, s in recent_subjects[:8]],
        "synced_toc_docs": synced_toc_docs,
        "findings": all_findings,
        "summary": {
            "total_docs": sum(len(v) for v in docs_by_layer.values()),
            "indexed_symbols": len(truth.defined_symbols),
            "active_findings": len(active),
            "exempted_findings": len(exempted),
            "synced_toc_count": len(synced_toc_docs),
        },
    }


def format_compact_markdown(report: dict[str, Any], max_items: int = 25) -> str:
    inv = report["inventory"]
    summ = report["summary"]
    active = [f for f in report["findings"] if not f["exempted"]]
    exempted = [f for f in report["findings"] if f["exempted"]]

    lines = [
        f"# Doc Truth Scan: `{report['root']}`",
        (
            f"- **Inventory ({summ['total_docs']} docs)**: "
            f"L1_rules={inv['L1_rules']}, L2_design={inv['L2_design']}, "
            f"L3_eval_roadmap={inv['L3_eval_roadmap']}, L4_sub_readme_cfg={inv['L4_sub_readme_cfg']}, "
            f"L5_agent_skills={inv['L5_agent_skills']}"
        ),
        (
            f"- **Truth Index**: {summ['indexed_symbols']} code symbols | "
            f"git={'yes' if report['git_available'] else 'no'} | "
            f"**active_findings={summ['active_findings']}** (exempted={summ['exempted_findings']})"
        ),
    ]

    if summ["total_docs"] > 6:
        lines.append(
            "- **Scale Hint**: >6 doc assets detected — partition Layer-2 semantic audit across `research` subagents by layer (`L1+L5`, `L2`, `L3+L4`)."
        )

    if not active:
        lines.append("\n## Active Findings (0)\nAll deterministic path, symbol, staleness, and deprecated-term checks are clean.")
    else:
        lines.append(f"\n## Active Findings ({len(active)})")
        for item in active[:max_items]:
            hint = f" -> candidates: `{', '.join(item['close_matches'])}`" if item["close_matches"] else ""
            lines.append(
                f"- **[{item['severity'].upper()}:{item['kind']}]** `{item['doc_path']}:{item['line']}` "
                f"(§ `{item['section']}`): `{item['target']}`{hint}"
            )
        if len(active) > max_items:
            lines.append(f"- ... ({len(active) - max_items} additional findings omitted; pass `--json` for full list)")

    if exempted:
        lines.append(
            f"\n## Exempted Badges/Sections ({len(exempted)} properly isolated via `[设计预留 / 待实装]` or `Changelog`/`[历史方案 / 已废弃]`)"
        )

    text = "\n".join(lines)
    # Enforce < 4 KB compact output cap for LLM context safety
    if len(text.encode("utf-8")) > 3900:
        text = text.encode("utf-8")[:3800].decode("utf-8", errors="ignore") + "\n... [truncated <4KB; use --json]"
    return text


def parse_deprecated_args(raw_list: list[str] | None) -> list[str]:
    if not raw_list:
        return []
    out: list[str] = []
    for item in raw_list:
        for part in item.split(","):
            clean = part.strip()
            if clean and clean not in out:
                out.append(clean)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic Code-to-Doc Truth & Staleness Scanner")
    parser.add_argument("--root", default=".", help="Target repository root directory")
    parser.add_argument(
        "--deprecated-terms",
        action="append",
        default=[],
        help="Comma-separated deprecated terms/paradigms to flag outside historical sections",
    )
    parser.add_argument(
        "--stale-commit-gap",
        type=int,
        default=5,
        help="Minimum subsequent code commits before an L3 eval/roadmap doc is flagged stale (default: 5)",
    )
    parser.add_argument(
        "--blame-skew-commits",
        type=int,
        default=4,
        help="Minimum commit rank gap within a file to flag Append-Only section skew (default: 4)",
    )
    parser.add_argument(
        "--large-doc-bytes",
        type=int,
        default=40_000,
        help="Byte threshold requiring a header Section Line Map TOC (default: 40000)",
    )
    parser.add_argument(
        "--sync-toc",
        action="store_true",
        help="Auto-generate or refresh exact L<start>-L<end> header TOC blocks on large docs",
    )
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        print(f"Error: root directory not found: {root}", file=sys.stderr)
        return 2

    dep_terms = parse_deprecated_args(args.deprecated_terms)
    report = run_scan(
        root=root,
        deprecated_terms=dep_terms,
        stale_commit_gap=args.stale_commit_gap,
        blame_skew_commits=args.blame_skew_commits,
        large_doc_bytes=args.large_doc_bytes,
        sync_toc=args.sync_toc,
    )

    if args.json:
        # Emit compact contract fields matching Proposal §5.4 + synced_toc_docs
        json_out = {
            "root": report["root"],
            "git_available": report["git_available"],
            "inventory": report["inventory"],
            "docs_by_layer": report["docs_by_layer"],
            "synced_toc_docs": report["synced_toc_docs"],
            "findings": report["findings"],
            "summary": report["summary"],
        }
        print(json.dumps(json_out, ensure_ascii=False, indent=2))
    else:
        print(format_compact_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
