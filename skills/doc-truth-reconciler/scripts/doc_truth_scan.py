#!/usr/bin/env python3
"""Zero-Dependency AST & Git Documentation Truth Scanner (`doc_truth_scan.py`).

Layer-1 deterministic scanner for `doc-truth-reconciler`:
1. Classifies documentation/rule/skill/config-template assets across 5 layers:
   - L1_rules          : Root & subdir AGENTS.md/GEMINI.md/CLAUDE.md, root README, .agents/rules/*
   - L2_design         : Architecture, design, RFC, ADR, and spec Markdown documents
   - L3_eval_roadmap   : STATUS, ROADMAP, CHANGELOG, evaluation/retrospective/summary/methodology docs
   - L4_sub_readme_cfg : Subdirectory README.md files & *.example.* / .env.example templates
   - L5_agent_skills   : Workspace & plugin SKILL.md + skill reference manuals
2. Indexes multi-language code ground truth using Python AST + comment/string-stripped code tokens
   (preventing negative sync tests like `assert "old_fn" not in doc` from blinding the scanner).
3. Separates findings into two severity tiers so heuristics never coerce dummy edits:
   - `tier: "error"` (`hard_errors` — deterministic broken links, missing local contract paths,
     broken shell-block script invocations/CLI flags, explicit `fn()` phantom calls, deprecated
     term leaks, and `>=40KB` TOC missing/drift).
   - `tier: "advisory"` (`advisories` — reading spotlights for semantic LLM judgment:
     `blame_append_only_skew` when tail patches occur with zero body updates, `stale_l3_doc`,
     and bare non-call prose identifier candidates in normative docs).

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
    "_runs",
    ".run_ledgers",
    ".field_trial_runs",
    ".eval_runs",
    ".idea",
    ".vscode",
}

BENCH_THIRD_PARTY_PARENTS = {"benchmarks", "vulhub_benchmarks", "field_trials"}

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

L1_RULE_FILENAMES = {
    "agents.md",
    "claude.md",
    "gemini.md",
    ".cursorrules",
    ".windsurfrules",
}

L1_ROOT_ONLY_FILENAMES = {
    "readme.md",
    "contributing.md",
}

DESIGN_DIR_NAMES = {"design", "adr", "rfc", "specs", "architecture"}

# Strict L3 markers even inside design/ directories (true status/retrospective/changelog files)
L3_STRICT_STEM_RE = re.compile(
    r"(?:^|[-_.])(status|roadmap|changelog|changes|evaluation|retrospective|closeout|"
    r"benchmark[-_]?report|pain|bottleneck)(?:$|[-_.])",
    re.IGNORECASE,
)

# General L3 markers outside dedicated design/adr/rfc folders
L3_GENERAL_RE = re.compile(
    r"(status|roadmap|changelog|changes|eval|evaluation|report|"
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
    r"(\[\s*(?:历史方案|已废弃|已闭环|已淘汰|历史归档已清理|Historical|Deprecated|Superseded|Resolved)[^\]]*\])",
    re.IGNORECASE,
)

CROSS_REPO_OR_EXAMPLE_RE = re.compile(
    r"(\[\s*(?:跨仓实证|跨仓案例|外部仓库|示例|外部字段|Cross[- ]Repo|External\s+Repo|Example)[^\]]*\])",
    re.IGNORECASE,
)

GENERATOR_OR_EXAMPLE_LINE_RE = re.compile(
    r"(--with-design-suite|--with-spec-dir|一键生成|自动生成|例如[:：\s]|e\.g\.[\s,:]|示例[:：\s])",
    re.IGNORECASE,
)

TAIL_APPEND_HEADING_RE = re.compile(
    r"(变更记录|更新日志|changelog|milestone\s*update|阶段更新|补充说明|\bM\d{1,2}\s*[^\n]*(?:更新|修正|演进|补充|update))",
    re.IGNORECASE,
)

HEADING_LINE_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})([^\n]*)$")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
INLINE_CODE_RE = re.compile(r"(?<!`)`([^`\n]{2,140})`(?!`)")
PATH_ANCHOR_RE = re.compile(r"^(.+?)(?:#L(\d+)(?:-L?(\d+))?|:(\d+)(?:-\d+)?)$")

SHELL_FENCE_LANGS = {"bash", "sh", "zsh", "shell"}

STDLIB_AND_ECOSYSTEM_ALLOWLIST = {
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
    "CancelledError",
    "TestCase",
    "MagicMock",
    "AsyncMock",
    "MonkeyPatch",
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
    "run_command",
    "read_file",
    "write_file",
    "edit_file",
    "ask_question",
    "invoke_subagent",
    "define_subagent",
    "manage_subagents",
    "self",
    "research",
    "browser",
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
    "foo_bar_baz",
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
    "TODO",
    "FIXME",
    "NOTE",
    "HACK",
    "WARN",
    "XXX",
}


@dataclass
class DocSection:
    level: int
    title: str
    start_line: int
    end_line: int
    planned_exempt: bool = False
    historical_exempt: bool = False
    external_exempt: bool = False


@dataclass
class FencedBlock:
    lang: str
    start_line: int
    end_line: int


@dataclass
class CodeTruthIndex:
    rel_files: set[str] = field(default_factory=set)
    rel_dirs: set[str] = field(default_factory=set)
    top_level_dirs: set[str] = field(default_factory=set)
    file_line_counts: dict[str, int] = field(default_factory=dict)
    basename_to_paths: dict[str, list[str]] = field(default_factory=dict)
    defined_symbols: set[str] = field(default_factory=set)
    code_identifiers: set[str] = field(default_factory=set)
    cli_flags: set[str] = field(default_factory=set)
    script_cli_flags: dict[str, set[str]] = field(default_factory=dict)
    _prepared_symbols: list[tuple[str, str, int, frozenset[str]]] = field(default_factory=list, repr=False)
    _close_symbol_cache: dict[tuple[str, int], list[str]] = field(default_factory=dict, repr=False)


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
    if len(rel_parts) >= 2 and rel_parts[0] == "reports" and rel_parts[1] == "daily":
        return True
    for idx, part in enumerate(rel_parts[:-1]):
        if part in IGNORE_DIRS:
            return True
        if part == "targets" and idx > 0 and rel_parts[idx - 1] in BENCH_THIRD_PARTY_PARENTS:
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

    if name_lower in L1_RULE_FILENAMES:
        return "L1_rules"
    if len(parts) == 1 and name_lower in L1_ROOT_ONLY_FILENAMES:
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
        if any(seg.lower() in {"docs", *DESIGN_DIR_NAMES} for seg in parts[:-1]):
            return "L2_design"
        return "L4_sub_readme_cfg"

    in_design_dir = any(seg.lower() in DESIGN_DIR_NAMES for seg in parts[:-1])
    if in_design_dir:
        if L3_STRICT_STEM_RE.search(p.stem):
            return "L3_eval_roadmap"
        return "L2_design"

    if L3_GENERAL_RE.search(p.stem) or any(L3_GENERAL_RE.search(seg) for seg in parts[:-1]):
        return "L3_eval_roadmap"

    return "L2_design"


def _strip_comments_and_strings(text: str) -> str:
    """Strip C/JS/Go/Rust/Shell comments and string literals so test strings never blind symbol checks."""
    no_block = re.sub(r"/\*.*?\*/", " ", text, flags=re.DOTALL)
    no_line = re.sub(r"(?:^|\s)(?://|#).*$", " ", no_block, flags=re.MULTILINE)
    no_dq = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', no_line)
    no_sq = re.sub(r"'(?:\\.|[^'\\\n])*'", "''", no_dq)
    return no_sq


def _extract_python_symbols(
    text: str,
    defined: set[str],
    identifiers: set[str],
    cli_flags: set[str],
) -> set[str]:
    file_flags: set[str] = set()
    for m in re.finditer(r"""(?:add_argument|option)\(\s*['"](--[A-Za-z0-9][A-Za-z0-9_-]*)['"]""", text):
        flag = m.group(1)
        cli_flags.add(flag)
        file_flags.add(flag)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        stripped = _strip_comments_and_strings(text)
        for m in re.finditer(r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(", stripped, re.MULTILINE):
            defined.add(m.group(1))
        for m in re.finditer(r"^\s*class\s+([A-Za-z_]\w*)\b", stripped, re.MULTILINE):
            defined.add(m.group(1))
        for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", stripped):
            identifiers.add(tok)
        return file_flags

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
            identifiers.add(node.name)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for arg in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs):
                    if len(arg.arg) >= 3:
                        identifiers.add(arg.arg)
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and len(tgt.id) >= 3:
                    defined.add(tgt.id)
                    identifiers.add(tgt.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if len(node.target.id) >= 3:
                defined.add(node.target.id)
                identifiers.add(node.target.id)
        elif isinstance(node, ast.Name) and len(node.id) >= 3:
            identifiers.add(node.id)
        elif isinstance(node, ast.Attribute) and len(node.attr) >= 3:
            identifiers.add(node.attr)
        elif isinstance(node, ast.alias):
            for part in node.name.split("."):
                if len(part) >= 3:
                    identifiers.add(part)
            if node.asname and len(node.asname) >= 3:
                identifiers.add(node.asname)
    return file_flags


def _extract_other_lang_symbols(
    ext: str,
    text: str,
    defined: set[str],
    identifiers: set[str],
    cli_flags: set[str],
) -> set[str]:
    file_flags: set[str] = set()
    for m in re.finditer(r"""['"](--[A-Za-z0-9][A-Za-z0-9_-]{2,})['"]""", text):
        flag = m.group(1)
        cli_flags.add(flag)
        file_flags.add(flag)

    stripped = _strip_comments_and_strings(text)
    for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", stripped):
        identifiers.add(tok)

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
        for m in re.finditer(pat, stripped, re.MULTILINE):
            defined.add(m.group(1))
    return file_flags


def _extract_config_keys(ext: str, text: str, identifiers: set[str]) -> None:
    if ext == ".json":
        for m in re.finditer(r'"([A-Za-z_][A-Za-z0-9_-]{2,})"\s*:', text):
            identifiers.add(m.group(1).replace("-", "_"))
    elif ext in {".yaml", ".yml"}:
        for m in re.finditer(r"^\s*([A-Za-z_][A-Za-z0-9_-]{2,})\s*:", text, re.MULTILINE):
            identifiers.add(m.group(1).replace("-", "_"))
    elif ext in {".toml", ".ini", ".cfg"}:
        for m in re.finditer(r"^\s*([A-Za-z_][A-Za-z0-9_-]{2,})\s*=", text, re.MULTILINE):
            identifiers.add(m.group(1).replace("-", "_"))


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
            if d not in IGNORE_DIRS
            and not (rel_dir_path == Path("reports") and d == "daily")
            and not (d.startswith(".") and d not in {".agents", ".github"})
        ]
        if rel_dir_path != Path("."):
            posix_dir = rel_dir_path.as_posix()
            truth.rel_dirs.add(posix_dir)
            truth.top_level_dirs.add(rel_dir_path.parts[0])

        for fname in sorted(filenames):
            fp = Path(dirpath) / fname
            rel_parts = fp.relative_to(root).parts
            if should_ignore(rel_parts):
                continue
            rel_posix = fp.relative_to(root).as_posix()
            truth.rel_files.add(rel_posix)
            truth.basename_to_paths.setdefault(fname, []).append(rel_posix)

            if fp.suffix in CODE_EXTENSIONS and fp.stem != "__init__":
                truth.defined_symbols.add(fp.stem)
                truth.code_identifiers.add(fp.stem)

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

                if ext == ".py":
                    fflags = _extract_python_symbols(
                        content, truth.defined_symbols, truth.code_identifiers, truth.cli_flags
                    )
                    if fflags:
                        truth.script_cli_flags.setdefault(fname, set()).update(fflags)
                elif ext in CODE_EXTENSIONS:
                    fflags = _extract_other_lang_symbols(
                        ext, content, truth.defined_symbols, truth.code_identifiers, truth.cli_flags
                    )
                    if fflags:
                        truth.script_cli_flags.setdefault(fname, set()).update(fflags)
                elif not layer and ext in {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg"}:
                    _extract_config_keys(ext, content, truth.code_identifiers)

    return docs_by_layer, truth


def parse_markdown_sections(lines: list[str]) -> tuple[list[DocSection], set[int], list[FencedBlock]]:
    """Parse Markdown headings outside fenced blocks and return sections, fenced lines, and fenced block spans."""
    fenced_lines: set[int] = set()
    fenced_blocks: list[FencedBlock] = []
    in_fence = False
    fence_marker = ""
    fence_len = 0
    fence_lang = ""
    fence_start = 0
    raw_headings: list[tuple[int, int, str]] = []

    for idx, line in enumerate(lines, start=1):
        fm = FENCE_OPEN_RE.match(line)
        if fm:
            marker_str = fm.group(1)
            marker_char = marker_str[0]
            tail_info = fm.group(2) or ""
            if not in_fence:
                if marker_char == "`" and "`" in tail_info:
                    pass
                else:
                    in_fence = True
                    fence_marker = marker_char
                    fence_len = len(marker_str)
                    stripped_info = tail_info.strip()
                    fence_lang = stripped_info.split()[0].lower() if stripped_info else ""
                    fence_start = idx
                    fenced_lines.add(idx)
                    continue
            elif marker_char == fence_marker and len(marker_str) >= fence_len and not tail_info.strip():
                in_fence = False
                fenced_lines.add(idx)
                fenced_blocks.append(FencedBlock(lang=fence_lang, start_line=fence_start, end_line=idx))
                fence_marker = ""
                fence_len = 0
                fence_lang = ""
                continue
        if in_fence:
            fenced_lines.add(idx)
            continue

        hm = HEADING_LINE_RE.match(line)
        if hm:
            raw_headings.append((idx, len(hm.group(1)), hm.group(2).strip()))

    doc_head_blob = "\n".join(_strip_existing_toc_block(lines)[:25])
    doc_level_external = bool(CROSS_REPO_OR_EXAMPLE_RE.search(doc_head_blob))

    if not raw_headings:
        return (
            [
                DocSection(
                    level=1,
                    title="(Document Root)",
                    start_line=1,
                    end_line=max(1, len(lines)),
                    external_exempt=doc_level_external,
                )
            ],
            fenced_lines,
            fenced_blocks,
        )

    sections: list[DocSection] = []
    ancestor_stack: list[tuple[int, bool, bool, bool]] = []

    if raw_headings[0][0] > 1:
        sections.append(
            DocSection(
                level=1,
                title="(Preamble)",
                start_line=1,
                end_line=raw_headings[0][0] - 1,
                external_exempt=doc_level_external,
            )
        )

    for i, (start_ln, lvl, title) in enumerate(raw_headings):
        end_ln = (raw_headings[i + 1][0] - 1) if (i + 1 < len(raw_headings)) else len(lines)
        while ancestor_stack and ancestor_stack[-1][0] >= lvl:
            ancestor_stack.pop()

        parent_planned = any(item[1] for item in ancestor_stack)
        parent_hist = any(item[2] for item in ancestor_stack)
        parent_ext = doc_level_external or any(item[3] for item in ancestor_stack)

        lead_snippet = "\n".join(lines[start_ln - 1 : min(end_ln, start_ln + 4)])
        own_planned = bool(PLANNED_EXEMPT_RE.search(title) or PLANNED_EXEMPT_RE.search(lead_snippet))
        own_hist = bool(HISTORICAL_HEADING_RE.search(title) or HISTORICAL_INLINE_RE.search(title))
        own_ext = bool(CROSS_REPO_OR_EXAMPLE_RE.search(title) or CROSS_REPO_OR_EXAMPLE_RE.search(lead_snippet))

        planned_flag = parent_planned or own_planned
        hist_flag = parent_hist or own_hist
        ext_flag = parent_ext or own_ext
        ancestor_stack.append((lvl, planned_flag, hist_flag, ext_flag))
        sections.append(
            DocSection(
                level=lvl,
                title=title,
                start_line=start_ln,
                end_line=end_ln,
                planned_exempt=planned_flag,
                historical_exempt=hist_flag,
                external_exempt=ext_flag,
            )
        )

    return sections, fenced_lines, fenced_blocks


def section_at_line(sections: list[DocSection], line_no: int) -> DocSection:
    for sec in sections:
        if sec.start_line <= line_no <= sec.end_line:
            return sec
    return sections[-1]


def split_identifier_stems(name: str) -> set[str]:
    cleaned = name.strip("_")
    parts = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", cleaned).lower().split("_")
    return {p for p in parts if len(p) >= 3 and not p.isdigit()}


def find_close_symbols(
    target: str,
    candidates: set[str],
    limit: int = 3,
    truth: CodeTruthIndex | None = None,
) -> list[str]:
    if not candidates:
        return []
    cache_key = (target, limit)
    if truth is not None and truth.defined_symbols is candidates:
        cached = truth._close_symbol_cache.get(cache_key)
        if cached is not None:
            return list(cached)
        if not truth._prepared_symbols:
            truth._prepared_symbols = [
                (c, c.lower(), len(c), frozenset(split_identifier_stems(c)))
                for c in candidates
                if len(c) >= 4
            ]
        prepared = truth._prepared_symbols
    else:
        prepared = [
            (c, c.lower(), len(c), frozenset(split_identifier_stems(c)))
            for c in candidates
            if len(c) >= 4
        ]

    tgt_lower = target.lower()
    tgt_len = len(tgt_lower)
    tgt_stems = frozenset(split_identifier_stems(target))
    sm = difflib.SequenceMatcher(None, "", tgt_lower, autojunk=False)
    scored: list[tuple[float, str]] = []

    for cand, cand_lower, cand_len, cand_stems in prepared:
        if cand == target:
            continue
        shared = len(tgt_stems & cand_stems) if (tgt_stems and cand_stems) else 0
        if shared == 0:
            stem_bonus = 0.0
            min_seq = 0.64
        else:
            union = max(1, len(tgt_stems | cand_stems))
            stem_bonus = 0.25 * (shared / union)
            min_seq = min(0.46, max(0.0, 0.50 - stem_bonus)) if shared >= 2 else 0.46

        min_len = tgt_len if tgt_len < cand_len else cand_len
        if (2.0 * min_len) / (tgt_len + cand_len) < min_seq:
            continue
        sm.set_seq1(cand_lower)
        if sm.quick_ratio() < min_seq:
            continue
        seq_ratio = difflib.SequenceMatcher(None, tgt_lower, cand_lower).ratio()
        if seq_ratio >= min_seq:
            scored.append((seq_ratio + stem_bonus, cand))

    scored.sort(key=lambda x: (-x[0], x[1]))
    result = [c for _, c in scored[:limit]]
    if truth is not None and truth.defined_symbols is candidates:
        truth._close_symbol_cache[cache_key] = result
    return list(result)


def find_close_paths(target_path: str, truth: CodeTruthIndex, limit: int = 3) -> list[str]:
    base = Path(target_path).name
    exact_base_hits = truth.basename_to_paths.get(base, [])
    if exact_base_hits:
        return exact_base_hits[:limit]
    return difflib.get_close_matches(target_path, sorted(truth.rel_files), n=limit, cutoff=0.55)


def looks_like_repo_path_token(token: str, truth: CodeTruthIndex, layer: str) -> bool:
    t = token.strip()
    if not t or " " in t or "\t" in t:
        return False
    if any(ch in t for ch in ("*", "?", "<", ">", "{", "}", "$", "|", ";", "=")):
        return False
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", t):
        return False
    if t.startswith(("~/", "/Users/", "/home/", "/Volumes/", "/tmp/", "/var/", "/etc/", "/opt/", "/usr/")):
        return False

    base_part = PATH_ANCHOR_RE.match(t)
    clean_t = base_part.group(1) if base_part else t
    clean_t = clean_t.rstrip("/")
    if not clean_t or "/" not in clean_t:
        return False

    stripped_rel = re.sub(r"^(?:\.\./)+", "", clean_t)
    if ".." in stripped_rel:
        return False
    if any(seg in IGNORE_DIRS for seg in Path(stripped_rel).parts):
        return False

    ext = Path(clean_t).suffix.lower()
    if ext not in REPO_PATH_EXTENSIONS:
        return False

    if clean_t.startswith(("./", "../")):
        return True

    first_seg = clean_t.split("/", 1)[0]
    if first_seg in truth.top_level_dirs:
        return True

    # In normative implementation docs (L1/L2/L4), also flag standard repo prefixes (e.g. `src/...`)
    # even if the directory has not been created yet.
    if layer in {"L1_rules", "L2_design", "L4_sub_readme_cfg"} and clean_t.startswith(KNOWN_REPO_PREFIXES):
        return True

    return False


def resolve_doc_path_ref(
    raw_ref: str,
    doc_rel_path: str,
    layer: str,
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
        ln_end = int(m_anchor.group(3)) if m_anchor and m_anchor.group(3) else None
    else:
        path_only = ref.split("#", 1)[0]
        ln_start, ln_end = None, None

    path_only = urllib.parse.unquote(path_only).rstrip("/")
    if not path_only:
        return None, None, None, None

    # Reusable L5 skills teach generic target-repo layouts (`docs/STATUS.md`, `tests/...`);
    # only relative `./`/`../` links or paths rooted in the skill's own top-level container assert local files.
    if not is_markdown_link and layer == "L5_agent_skills":
        skill_top = Path(doc_rel_path).parts[0] + "/"
        if not path_only.startswith(("./", "../", skill_top)):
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

    norm_missing = path_only[2:] if path_only.startswith("./") else path_only
    return norm_missing, ln_start, ln_end, "dead_path"


def extract_symbol_candidate(span: str) -> tuple[str | None, bool]:
    """Return (symbol_name, is_explicit_call_or_flag) if inline code span looks like a code symbol."""
    s = span.strip()
    if not s or " " in s or "/" in s or "\\" in s:
        return None, False

    m_flag = re.match(r"^(--[a-zA-Z0-9][a-zA-Z0-9_-]{3,})(?:=.*)?$", s)
    if m_flag:
        return m_flag.group(1), True

    m_call = re.match(r"^(?:[A-Za-z_]\w*\.)?([A-Za-z_]\w*)\([^)]*\)$", s)
    if m_call:
        ident = m_call.group(1)
        if len(ident) >= 4:
            return ident, True
        return None, False

    m_snake = re.match(r"^(_?[a-z][a-z0-9]*(?:_[a-z0-9]+){2,})$", s)
    if m_snake and len(m_snake.group(1).strip("_")) >= 10:
        return m_snake.group(1), False

    m_pascal = re.match(r"^([A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+){2,})$", s)
    if m_pascal and len(m_pascal.group(1)) >= 10:
        return m_pascal.group(1), False

    return None, False


def _scan_shell_fenced_block(
    lines: list[str],
    block: FencedBlock,
    sections: list[DocSection],
    doc_rel: str,
    layer: str,
    root: Path,
    truth: CodeTruthIndex,
    seen_keys: set[tuple[str, str, bool]],
) -> list[dict[str, Any]]:
    """Check shell fenced blocks (`bash`/`sh`/`zsh`) for broken local script paths and invalid CLI flags."""
    findings: list[dict[str, Any]] = []
    heredoc_delim: str | None = None

    for lineno in range(block.start_line + 1, block.end_line):
        raw = lines[lineno - 1]
        stripped = raw.strip()
        if heredoc_delim is not None:
            if stripped == heredoc_delim:
                heredoc_delim = None
            continue
        m_hd = re.search(r"<<-?\s*['\"]?([A-Za-z0-9_]+)['\"]?", raw)
        if m_hd:
            heredoc_delim = m_hd.group(1)

        if not stripped or stripped.startswith("#"):
            continue
        if any(ph in stripped for ph in ("<", ">", "{", "}")):
            pass  # Check token-by-token skipping placeholders below

        sec = section_at_line(sections, lineno)
        exempted = sec.planned_exempt or sec.historical_exempt or sec.external_exempt
        tokens = [tok.strip("\"'`;|&()") for tok in stripped.split() if tok.strip("\"'`;|&()")]
        if not tokens:
            continue

        matched_script_name: str | None = None
        for tok in tokens:
            if any(ch in tok for ch in ("<", ">", "{", "}", "$", "*")):
                continue
            if looks_like_repo_path_token(tok, truth, "L2_design"):
                if layer == "L5_agent_skills":
                    skill_top = Path(doc_rel).parts[0] + "/"
                    if not tok.startswith(("./", "../", skill_top)):
                        continue
                norm_p, _, _, err_kind = resolve_doc_path_ref(tok, doc_rel, layer, root, truth, is_markdown_link=False)
                if err_kind == "dead_path" and norm_p:
                    dedup = ("dead_path", norm_p, exempted)
                    if dedup not in seen_keys:
                        seen_keys.add(dedup)
                        findings.append(
                            {
                                "tier": "error",
                                "severity": "high",
                                "kind": "dead_path",
                                "layer": layer,
                                "doc_path": doc_rel,
                                "line": lineno,
                                "section": sec.title,
                                "target": norm_p,
                                "close_matches": [] if exempted else find_close_paths(norm_p, truth),
                                "detail": f"Shell command references missing script/file '{norm_p}'.",
                                "exempted": exempted,
                            }
                        )
                elif norm_p:
                    matched_script_name = Path(norm_p).name
            elif Path(tok).name in truth.script_cli_flags:
                matched_script_name = Path(tok).name

        if matched_script_name and matched_script_name in truth.script_cli_flags:
            valid_flags = truth.script_cli_flags[matched_script_name]
            for tok in tokens:
                m_fl = re.match(r"^(--[A-Za-z0-9][A-Za-z0-9_-]{2,})(?:=.*)?$", tok)
                if not m_fl:
                    continue
                fl = m_fl.group(1)
                if fl not in valid_flags and fl not in {"--help", "--version"}:
                    dedup = ("phantom_symbol", fl, exempted)
                    if dedup not in seen_keys:
                        seen_keys.add(dedup)
                        findings.append(
                            {
                                "tier": "error",
                                "severity": "high",
                                "kind": "phantom_symbol",
                                "layer": layer,
                                "doc_path": doc_rel,
                                "line": lineno,
                                "section": sec.title,
                                "target": fl,
                                "close_matches": difflib.get_close_matches(fl, sorted(valid_flags), n=3, cutoff=0.5),
                                "detail": f"Shell block passes unknown CLI flag '{fl}' to '{matched_script_name}'.",
                                "exempted": exempted,
                            }
                        )
    return findings


def collect_git_timeline(root: Path) -> tuple[bool, dict[str, int], set[int], list[tuple[str, str]]]:
    """Return (git_ok, sha_to_rank, code_touch_ranks, recent_commit_subjects)."""
    rc, rev_out = run_git(root, "rev-list", "--reverse", "HEAD")
    if rc != 0 or not rev_out.strip():
        return False, {}, set(), []

    shas = [ln.strip() for ln in rev_out.splitlines() if ln.strip()]
    sha_to_rank = {sha: idx for idx, sha in enumerate(shas)}

    code_ranks: set[int] = set()
    rc_log, log_out = run_git(root, "log", "--name-only", "--pretty=format:__COMMIT__%H", "-n", "1000")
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
    is_frozen_snapshot = bool(re.search(r"(?:^|/)v\d+\.\d+\.\d+[-_.]|/archive/", doc_rel, re.IGNORECASE))
    is_changelog_file = Path(doc_rel).stem.lower() in {"changelog", "changes", "history", "releases"}

    # 1. Advisory: L3 evaluation/roadmap commit-lag staleness against code commits
    if layer == "L3_eval_roadmap" and latest_code_rank >= 0 and not is_frozen_snapshot and not is_changelog_file:
        if not any(s.external_exempt for s in sections[:2]):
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
                                "tier": "advisory",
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
                                    f"(audit metrics and resolved pain points)."
                                ),
                                "exempted": False,
                            }
                        )

    # 2. Advisory: True Append-Only Syndrome (tail milestone/changelog updated while ZERO body sections updated)
    real_secs = [s for s in sections if s.level >= 2 and s.title not in {"(Document Root)", "(Preamble)"}]
    if len(real_secs) < 2 or layer not in {"L1_rules", "L2_design", "L3_eval_roadmap"} or is_frozen_snapshot or is_changelog_file:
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

    sec_newest: list[tuple[int, DocSection, int]] = []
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
            sec_newest.append((idx, sec, max(ranks_in_sec)))

    if len(sec_newest) < 2:
        return findings

    max_file_rank = max(r for _, _, r in sec_newest)
    tail_anchors = [
        (idx, sec, r)
        for idx, sec, r in sec_newest
        if r == max_file_rank and TAIL_APPEND_HEADING_RE.search(sec.title)
    ]
    if not tail_anchors:
        return findings

    first_tail_idx = tail_anchors[0][0]
    newest_tail_idx, newest_tail_sec, newest_tail_rank = tail_anchors[-1]

    normative_entries = [
        (idx, sec, r)
        for idx, sec, r in sec_newest
        if idx < first_tail_idx
        and not TAIL_APPEND_HEADING_RE.search(sec.title)
        and not sec.historical_exempt
        and not sec.planned_exempt
    ]
    if not normative_entries:
        return findings

    # Crucial distinction: if ANY normative body section was ALSO updated within `blame_skew_commits`
    # of the tail update, the author performed a legitimate in-place body edit alongside the changelog!
    max_normative_rank = max(r for _, _, r in normative_entries)
    if (newest_tail_rank - max_normative_rank) < blame_skew_commits:
        return findings

    for idx, sec, sec_max_rank in normative_entries:
        if idx >= newest_tail_idx:
            continue
        rank_gap = newest_tail_rank - sec_max_rank
        code_between = sum(1 for cr in code_ranks if sec_max_rank < cr <= newest_tail_rank)
        if rank_gap >= blame_skew_commits and code_between >= min(2, blame_skew_commits):
            findings.append(
                {
                    "tier": "advisory",
                    "severity": "medium",
                    "kind": "blame_append_only_skew",
                    "layer": layer,
                    "doc_path": doc_rel,
                    "line": sec.start_line,
                    "section": sec.title,
                    "target": sec.title,
                    "close_matches": [newest_tail_sec.title],
                    "detail": (
                        f"Tail section '{newest_tail_sec.title}' was appended/updated ({rank_gap} commits newer across "
                        f"{code_between} code commits) while zero normative body sections were updated — inspect '{sec.title}' for contradiction."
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
    is_frozen_snapshot = bool(re.search(r"(?:^|/)v\d+\.\d+\.\d+[-_.]|/archive/", doc_rel, re.IGNORECASE))

    if doc_rel.lower().endswith((".md", ".mdx")) or Path(doc_rel).name.lower() in (L1_RULE_FILENAMES | L1_ROOT_ONLY_FILENAMES):
        sections, fenced_lines, fenced_blocks = parse_markdown_sections(lines)
    else:
        sections = [DocSection(level=1, title="(Config Template)", start_line=1, end_line=max(1, len(lines)))]
        fenced_lines = set()
        fenced_blocks = []

    findings: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, bool]] = set()

    for blk in fenced_blocks:
        if blk.lang in SHELL_FENCE_LANGS and not is_frozen_snapshot:
            findings.extend(
                _scan_shell_fenced_block(lines, blk, sections, doc_rel, layer, root, truth, seen_keys)
            )

    dep_patterns = [
        (term, re.compile(r"(?<![A-Za-z0-9_])" + re.escape(term) + r"(?![A-Za-z0-9_])", re.IGNORECASE))
        for term in deprecated_terms
        if term.strip()
    ]

    for lineno, line in enumerate(lines, start=1):
        sec = section_at_line(sections, lineno)
        line_planned = bool(PLANNED_EXEMPT_RE.search(line))
        line_hist = bool(HISTORICAL_INLINE_RE.search(line))
        line_ext = bool(CROSS_REPO_OR_EXAMPLE_RE.search(line))
        is_planned_exempt = sec.planned_exempt or line_planned
        is_hist_exempt = sec.historical_exempt or line_hist
        is_ext_exempt = sec.external_exempt or line_ext

        # 1. Hard Error: Deprecated paradigm term leak outside historical scopes
        if lineno not in fenced_lines and dep_patterns and not is_frozen_snapshot:
            for raw_term, pat in dep_patterns:
                if pat.search(line):
                    exempted = is_hist_exempt or is_ext_exempt
                    dedup = ("deprecated_term_leak", f"{sec.title}:{raw_term.lower()}", exempted)
                    if dedup not in seen_keys:
                        seen_keys.add(dedup)
                        findings.append(
                            {
                                "tier": "error",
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

        # 2. Hard Error: Markdown links `[...](path)` & `file://` links (checked across ALL docs)
        for m_link in MD_LINK_RE.finditer(line):
            raw_target = m_link.group(1)
            norm_path, ln_s, _, err_kind = resolve_doc_path_ref(
                raw_target, doc_rel, layer, root, truth, is_markdown_link=True
            )
            if err_kind and norm_path:
                exempted = is_planned_exempt or is_hist_exempt or is_ext_exempt
                dedup = (err_kind, norm_path, exempted)
                if dedup not in seen_keys:
                    seen_keys.add(dedup)
                    findings.append(
                        {
                            "tier": "error",
                            "severity": "high",
                            "kind": err_kind,
                            "layer": layer,
                            "doc_path": doc_rel,
                            "line": lineno,
                            "section": sec.title,
                            "target": raw_target if err_kind == "line_anchor_oob" else norm_path,
                            "close_matches": [] if exempted else find_close_paths(norm_path, truth),
                            "detail": (
                                f"Line anchor #{ln_s} exceeds {norm_path} length ({truth.file_line_counts.get(norm_path)} lines)."
                                if err_kind == "line_anchor_oob"
                                else f"Referenced link path '{norm_path}' does not exist on disk."
                            ),
                            "exempted": exempted,
                        }
                    )

        if is_frozen_snapshot or is_ext_exempt:
            continue

        # 3. Inline backtick code spans: repo paths OR code symbols / CLI flags
        for m_code in INLINE_CODE_RE.finditer(line):
            span = m_code.group(1).strip()
            if looks_like_repo_path_token(span, truth, layer):
                # In L3 retrospective/methodology reports, skip illustrative generator examples (`--with-design-suite -> docs/STATUS.md`)
                if layer == "L3_eval_roadmap" and GENERATOR_OR_EXAMPLE_LINE_RE.search(line):
                    continue
                norm_path, ln_s, _, err_kind = resolve_doc_path_ref(
                    span, doc_rel, layer, root, truth, is_markdown_link=False
                )
                if err_kind and norm_path:
                    exempted = is_planned_exempt or is_hist_exempt
                    dedup = (err_kind, norm_path, exempted)
                    if dedup not in seen_keys:
                        seen_keys.add(dedup)
                        findings.append(
                            {
                                "tier": "error",
                                "severity": "high",
                                "kind": err_kind,
                                "layer": layer,
                                "doc_path": doc_rel,
                                "line": lineno,
                                "section": sec.title,
                                "target": span if err_kind == "line_anchor_oob" else norm_path,
                                "close_matches": [] if exempted else find_close_paths(norm_path, truth),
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
                matched_scripts = [sn for sn in truth.script_cli_flags if sn in line]
                if matched_scripts:
                    valid_for_line = set().union(*(truth.script_cli_flags[sn] for sn in matched_scripts))
                    if sym not in valid_for_line and sym not in {"--help", "--version"}:
                        exempted = is_planned_exempt or is_hist_exempt
                        dedup = ("phantom_symbol", sym, exempted)
                        if dedup not in seen_keys:
                            seen_keys.add(dedup)
                            findings.append(
                                {
                                    "tier": "error",
                                    "severity": "high",
                                    "kind": "phantom_symbol",
                                    "layer": layer,
                                    "doc_path": doc_rel,
                                    "line": lineno,
                                    "section": sec.title,
                                    "target": sym,
                                    "close_matches": difflib.get_close_matches(sym, sorted(valid_for_line), n=3, cutoff=0.55),
                                    "detail": f"CLI flag '{sym}' not defined in {', '.join(matched_scripts)}.",
                                    "exempted": exempted,
                                }
                            )
                continue

            if sym in STDLIB_AND_ECOSYSTEM_ALLOWLIST or sym in PLACEHOLDER_SYMBOL_STEMS:
                continue

            if is_explicit_call_or_flag:
                # Explicit call `fn()` in prose: skip generic target-repo calls inside reusable L5 skills
                if layer == "L5_agent_skills":
                    continue
                exists_in_truth = (sym in truth.defined_symbols) or (sym in truth.code_identifiers)
                if not exists_in_truth:
                    exempted = is_planned_exempt or is_hist_exempt
                    dedup = ("phantom_symbol", sym, exempted)
                    if dedup not in seen_keys:
                        seen_keys.add(dedup)
                        findings.append(
                            {
                                "tier": "error",
                                "severity": "high",
                                "kind": "phantom_symbol",
                                "layer": layer,
                                "doc_path": doc_rel,
                                "line": lineno,
                                "section": sec.title,
                                "target": sym,
                                "close_matches": [] if exempted else find_close_symbols(sym, truth.defined_symbols, truth=truth),
                                "detail": f"Explicit call '{sym}()' has zero matches in codebase AST/declarations.",
                                "exempted": exempted,
                            }
                        )
            else:
                # Bare identifier without `()`: advisory check ONLY in normative specs (L1/L2/L4)
                if layer not in {"L1_rules", "L2_design", "L4_sub_readme_cfg"}:
                    continue
                exists_in_truth = (sym in truth.defined_symbols) or (sym in truth.code_identifiers)
                if not exists_in_truth:
                    exempted = is_planned_exempt or is_hist_exempt
                    dedup = ("phantom_symbol", sym, exempted)
                    if dedup not in seen_keys:
                        seen_keys.add(dedup)
                        findings.append(
                            {
                                "tier": "advisory",
                                "severity": "medium",
                                "kind": "phantom_symbol",
                                "layer": layer,
                                "doc_path": doc_rel,
                                "line": lineno,
                                "section": sec.title,
                                "target": sym,
                                "close_matches": [] if exempted else find_close_symbols(sym, truth.defined_symbols, truth=truth),
                                "detail": f"Identifier '{sym}' not found in codebase symbols (verify rename vs external field).",
                                "exempted": exempted,
                            }
                        )

    return sections, findings


TOC_START_MARKER = "<!-- agy-toc:start -->"
TOC_END_MARKER = "<!-- agy-toc:end -->"
TOC_ENTRY_RE = re.compile(r"\(`L(\d+)-L(\d+)`\)\s*$")
SPLIT_RECOMMEND_BYTES = 100_000
MAX_TOC_ENTRIES_WITH_H3 = 24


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
    """Select H2 (and H3 when compact <= 24 entries so TOC fits inside L1-L50) with full subtree bounds."""
    lvl2_3 = [s for s in sections if s.level in {2, 3}]
    chosen = lvl2_3 if 1 <= len(lvl2_3) <= MAX_TOC_ENTRIES_WITH_H3 else [s for s in sections if s.level == 2]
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
    sections, _, _ = parse_markdown_sections(clean_lines)
    entries = _select_toc_entries_with_subtree_bounds(sections, len(clean_lines))
    if not entries:
        return False

    insert_idx = 0
    for idx, ln in enumerate(clean_lines[:15]):
        if ln.startswith("# "):
            insert_idx = idx + 1
            while insert_idx < len(clean_lines) and not clean_lines[insert_idx].strip():
                insert_idx += 1
            break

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
    kb_size = round(raw_bytes / 1000, 1)
    thresh_kb = round(large_doc_bytes / 1000, 1)

    if not has_toc:
        return [
            {
                "tier": "error",
                "severity": "medium",
                "kind": "missing_large_doc_toc",
                "layer": layer,
                "doc_path": doc_rel,
                "line": 1,
                "section": sections[0].title if sections else "(Document Root)",
                "target": f"{kb_size}KB_missing_line_toc",
                "close_matches": [],
                "detail": (
                    f"Living doc is {kb_size}KB (>={thresh_kb}KB threshold; host single-read cap is 45KB) "
                    f"without a header Section Line Map; run `doc_truth_scan.py --root . --sync-toc`{split_hint}."
                ),
                "exempted": False,
            }
        ]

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
                "tier": "error",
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
    errors_only: bool = False,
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

    if errors_only:
        all_findings = [f for f in all_findings if f.get("tier") == "error"]

    tier_rank = {"error": 0, "advisory": 1}
    severity_rank = {"high": 0, "medium": 1, "low": 2}
    kind_rank = {
        "dead_path": 0,
        "line_anchor_oob": 1,
        "deprecated_term_leak": 2,
        "phantom_symbol": 3,
        "missing_large_doc_toc": 4,
        "stale_large_doc_toc": 5,
        "stale_l3_doc": 6,
        "blame_append_only_skew": 7,
    }
    all_findings.sort(
        key=lambda f: (
            1 if f["exempted"] else 0,
            tier_rank.get(f.get("tier", "error"), 9),
            severity_rank.get(f["severity"], 9),
            kind_rank.get(f["kind"], 9),
            f["doc_path"],
            f["line"],
        )
    )

    active = [f for f in all_findings if not f["exempted"]]
    hard_errors = [f for f in active if f.get("tier") == "error"]
    advisories = [f for f in active if f.get("tier") == "advisory"]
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
            "hard_errors": len(hard_errors),
            "advisories": len(advisories),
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
            f"- **Truth Index**: {summ['indexed_symbols']} AST/code symbols | "
            f"git={'yes' if report['git_available'] else 'no'} | "
            f"**hard_errors={summ['hard_errors']}**, **advisories={summ['advisories']}** "
            f"(active={summ['active_findings']}, exempted={summ['exempted_findings']})"
        ),
    ]

    if summ["total_docs"] > 6:
        lines.append(
            "- **Scale Hint**: >6 doc assets detected — partition Layer-2 semantic audit across `research` subagents by layer (`L1+L5`, `L2`, `L3+L4`)."
        )

    if not active:
        lines.append("\n## Active Findings (0)\nAll deterministic path, symbol, TOC, and staleness checks are clean.")
    else:
        lines.append(f"\n## Active Findings ({len(active)}: {summ['hard_errors']} errors, {summ['advisories']} advisories)")
        for item in active[:max_items]:
            hint = f" -> candidates: `{', '.join(item['close_matches'])}`" if item["close_matches"] else ""
            tier_tag = "ERROR" if item.get("tier") == "error" else "ADVISORY"
            lines.append(
                f"- **[{tier_tag}:{item['kind']}]** `{item['doc_path']}:{item['line']}` "
                f"(§ `{item['section']}`): `{item['target']}`{hint}"
            )
        if len(active) > max_items:
            lines.append(f"- ... ({len(active) - max_items} additional findings omitted; pass `--json` for full list)")

    if exempted:
        lines.append(
            f"\n## Exempted Badges/Sections ({len(exempted)} properly isolated via `[设计预留 / 待实装]` or `Changelog`/`[历史方案 / 已废弃]`)"
        )

    text = "\n".join(lines)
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
    parser = argparse.ArgumentParser(description="Neuro-Symbolic Code-to-Doc Truth & Staleness Scanner")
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
        help="Minimum commit rank gap when tail sections update with zero body updates (default: 4)",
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
    parser.add_argument(
        "--errors-only",
        action="store_true",
        help="Filter findings to deterministic hard_errors only and exit 1 if any exist",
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
        errors_only=args.errors_only,
    )

    if args.json:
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
    return 1 if (args.errors_only and report["summary"]["hard_errors"] > 0) else 0


if __name__ == "__main__":
    sys.exit(main())
