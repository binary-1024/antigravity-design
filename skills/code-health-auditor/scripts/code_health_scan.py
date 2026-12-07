#!/usr/bin/env python3
"""Lean Codebase Cartographer: Topology, Churn Hotspots, Hard Guards & Test Pairing (<=600 LOC)."""

from __future__ import annotations

import argparse, ast, hashlib, json, math, os, re, shutil, subprocess, sys
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any

JS_TS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs"}
IMPORT_GRAPH_EXTS = {".py"} | JS_TS_EXTS
TOOLCHAIN_EXTS = {".go", ".rs", ".java", ".kt", ".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".rb", ".php", ".cs", ".swift", ".sh", ".bash"}
ALL_CODE_EXTS = IMPORT_GRAPH_EXTS | TOOLCHAIN_EXTS
IGNORE_DIRS = {".git", "node_modules", "dist", "build", "out", "target", ".next", ".nuxt", ".venv", "venv", "env", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "vendor", "third_party", "external", ".gradle", "coverage", "_runs", ".run_ledgers", ".field_trial_runs", ".eval_runs"}
FIXTURE_DIRS = {"benchmarks", "vulhub_benchmarks", "corpus", "datasets", "data", "fixtures", "testdata", "test_fixtures", "archive", "archives"}
FOUNDATION_DIRS = {"core", "domain", "models", "entities", "schema", "schemas", "common", "shared", "utils"}
DELIVERY_DIRS = {"api", "routes", "routers", "views", "controllers", "handlers", "cli", "ui", "pages", "components", "web"}
CONTRACT_STEMS = {"contracts", "contract", "types", "typing", "interfaces", "protocols", "schemas", "models", "exceptions", "errors"}
TEST_DIR_NAMES = {"test", "tests", "__tests__", "spec", "specs", "evals", "e2e"}
ENTRYPOINT_STEMS = {"__init__", "__main__", "main", "cli", "app", "wsgi", "asgi", "manage", "setup", "conftest", "types", "constants", "settings", "config"}
EXEMPT_BASES = {"Enum", "IntEnum", "StrEnum", "Flag", "IntFlag", "TypedDict", "NamedTuple", "BaseModel", "Protocol"}
EXEMPT_CLASS_ATTRS = {"model_config", "__all__", "__slots__", "fields", "ordering", "permissions", "indexes", "constraints"}
MUTATING_METHODS = {"append", "extend", "insert", "pop", "remove", "clear", "update", "setdefault", "add", "discard"}
BLOCKING_CALLS = ("requests.get", "requests.post", "requests.put", "requests.delete", "requests.patch", "requests.head", "requests.request", "httpx.get", "httpx.post", "httpx.put", "httpx.delete", "httpx.request", "urllib.request.urlopen", "urlopen", "subprocess.run", "subprocess.call", "subprocess.check_output")
SUBPROCESS_EXIT_CALLS = {"subprocess.run", "subprocess.call"}
LOG_HINTS = {"log", "logger", "logging", "warn", "warning", "error", "exception", "critical", "info", "debug", "print", "record"}
MOCK_CALLS = {"patch", "MagicMock", "Mock", "AsyncMock", "PropertyMock", "spyOn"}
MOCK_ONLY_ATTRS = {"assert_called", "assert_called_once", "assert_called_with", "assert_called_once_with", "assert_any_call", "assert_has_calls", "assert_not_called", "called", "call_count"}

GUARD_FN_RE = re.compile(r"^(?:authorize|authenticate|guard[A-Za-z0-9_]*|(?:is|has|can|check|verify|validate)_?[A-Za-z0-9_]*?(?:valid|allow|allowed|auth|authorized|authenticated|admin|safe|permit|permitted|permission|access|role|token|sig|signature|jwt|hmac|cred|credentials|session|acl|policy|webhook)[A-Za-z0-9_]*)$", re.IGNORECASE)
BOUNDARY_RE = re.compile(r"\b(?:threading|asyncio|multiprocessing|Lock|RLock|Semaphore|Queue|subprocess|sqlite3|transaction|rollback|os\.replace|unlink|rmtree|hmac|jwt|authorize|authenticate|permission|webhook|socket|urlopen|requests|httpx)\b")
BOUNDARY_TOKENS = {"threading", "asyncio", "multiprocessing", "Lock", "RLock", "Semaphore", "Queue", "subprocess", "sqlite3", "transaction", "rollback", "unlink", "rmtree", "hmac", "jwt", "authorize", "authenticate", "permission", "webhook", "socket", "urlopen", "requests", "httpx"}
C_TOKEN_RE = re.compile(r"//[^\n]*|/\*[\s\S]*?\*/|'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`")
JS_IMPORT_RE = re.compile(r"""^\s*import\s+(?!type\b)(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]""", re.MULTILINE)
JS_EMPTY_CATCH_RE = re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}")
JS_GUARD_TRUE_RE = re.compile(r"(?:function\s+([A-Za-z0-9_]+)|const\s+([A-Za-z0-9_]+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>)[^{]*\{[\s\S]{0,600}?\bcatch\s*(?:\([^)]*\))?\s*\{[^}]{0,200}?\breturn\s+true\b")
JS_TEST_RE = re.compile(r"\b(?:it|test)\s*\(\s*(['\"`])(.+?)\1\s*,\s*(?:async\s*)?(?:function\s*\([^)]*\)|(?:\([^)]*\)|[A-Za-z0-9_]+)\s*=>)\s*\{")
JS_SKIP_RE = re.compile(r"\b(?:it|test|describe)\.skip\s*\(")
JS_TAUTOLOGY_RE = re.compile(r"\bexpect\s*\(\s*(true|false|\d+|'[^']*'|\"[^\"]*\")\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual)\s*\(\s*\1\s*\)")
DOTTED_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")


def make_finding(tier: str, pillar: str, kind: str, rel_path: str, line: int, message: str, symbol: str = "") -> dict[str, Any]:
    return {"tier": tier, "pillar": pillar, "kind": kind, "file": rel_path, "line": line, "message": message, **({"symbol": symbol} if symbol else {})}

def is_test_path(rel_parts: tuple[str, ...], path: Path) -> bool:
    stem, name = path.stem.lower(), path.name.lower()
    return any(p.lower() in TEST_DIR_NAMES for p in rel_parts[:-1]) or stem.startswith("test_") or stem.endswith("_test") or stem == "conftest" or (stem.endswith("test") and path.suffix.lower() == ".java") or any(t in name for t in (".test.", ".spec.", "_spec."))

def mask_c_tokens(src: str) -> str:
    return C_TOKEN_RE.sub(lambda m: "".join("\n" if c == "\n" else " " for c in m.group(0)) if m.group(0).startswith(("//", "/*")) else m.group(0)[0] + "".join("\n" if c == "\n" else "x" for c in m.group(0)[1:-1]) + m.group(0)[0], src)

def brace_body(masked: str, open_idx: int) -> str:
    depth = 0
    for idx in range(open_idx, len(masked)):
        depth += (masked[idx] == "{") - (masked[idx] == "}")
        if depth == 0:
            return masked[open_idx : idx + 1]
    return masked[open_idx:]

def collect_repo_files(root: Path, *, include_fixtures: bool = False, extra_exclude_dirs: set[str] | None = None) -> list[Path]:
    os.listdir(root)
    mirrored = {p.parent.name for p in (root / "plugins").glob("*/skills/*/SKILL.md")} if (root / "plugins").is_dir() and (root / "skills").is_dir() else set()
    skip_set = set(IGNORE_DIRS) | (extra_exclude_dirs or set()) | (set() if include_fixtures else FIXTURE_DIRS)
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        if cur != root and cur.relative_to(root).parts == ("skills",) and mirrored:
            dirnames[:] = [d for d in dirnames if d not in mirrored]
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in skip_set and not (cur / d).is_symlink())
        files.extend(cur / fn for fn in sorted(filenames) if not (cur / fn).is_symlink() and (cur / fn).suffix.lower() in ALL_CODE_EXTS)
    return files

def detect_native_toolchains(root: Path) -> list[str]:
    probes = [("ruff", "pyproject.toml", "ruff check --select E9,F,B ."), ("pytest", "pyproject.toml", "pytest -q"), ("tsc", "tsconfig.json", "tsc --noEmit"), ("go", "go.mod", "go vet ./... && go test ./..."), ("cargo", "Cargo.toml", "cargo check && cargo test")]
    hints = [cmd for b, m, cmd in probes if shutil.which(b) and ((m == "pyproject.toml" and (any(root.glob("*.py")) or (root / m).is_file())) or (root / m).is_file())]
    return hints + (["python3 -m unittest discover -s tests"] if not any("pytest" in h for h in hints) and (root / "tests").is_dir() and shutil.which("python3") else [])

def mine_git_evolution(root: Path, known_rels: set[str], days: int = 90) -> tuple[bool, Counter[str], list[dict[str, Any]]]:
    if not (root / ".git").exists():
        return False, Counter(), []
    try:
        proc = subprocess.run(["git", "-C", str(root), "log", "--no-merges", f"--since={days}.days", "--name-only", "--pretty=format:__COMMIT__"], capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return False, Counter(), []
    if proc.returncode != 0:
        return False, Counter(), []
    churn, pairs = Counter(), Counter()
    for block in proc.stdout.split("__COMMIT__"):
        touched = sorted({ln.strip() for ln in block.splitlines() if ln.strip() in known_rels})
        churn.update(touched)
        if 2 <= len(touched) <= 15:
            pairs.update((a, b) for i, a in enumerate(touched) for b in touched[i + 1 :])
    return True, churn, [{"files": [a, b], "shared_commits": c} for (a, b), c in pairs.most_common(6) if c >= 3 and c / max(1, min(churn[a], churn[b])) >= 0.5]

def _local_nodes(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.AST]:
    out, q = [], deque(fn_node.body)
    while q:
        if not isinstance(cur := q.popleft(), (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.append(cur)
            q.extend(ast.iter_child_nodes(cur))
    return out

def cognitive_complexity(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    score = sum(1 for sub in _local_nodes(fn_node) if isinstance(sub, ast.BoolOp))
    def walk_stmts(stmts: list[ast.stmt], depth: int) -> None:
        nonlocal score
        for s in stmts:
            if isinstance(s, ast.If):
                score += 1 + depth
                walk_stmts(s.body, depth + 1)
                orelse = s.orelse
                while len(orelse) == 1 and isinstance(orelse[0], ast.If):
                    score += 1
                    walk_stmts(orelse[0].body, depth + 1)
                    orelse = orelse[0].orelse
                walk_stmts(orelse, depth + 1)
            elif isinstance(s, (ast.For, ast.AsyncFor, ast.While)):
                score += 1 + depth
                walk_stmts(s.body, depth + 1)
                walk_stmts(s.orelse, depth + 1)
            elif isinstance(s, ast.Try):
                for sub_b in (s.body, s.orelse, s.finalbody):
                    walk_stmts(sub_b, depth)
                for h in s.handlers:
                    score += 1 + depth
                    walk_stmts(h.body, depth + 1)
            elif hasattr(ast, "Match") and isinstance(s, ast.Match):
                score += 1 + depth
                for c in s.cases:
                    walk_stmts(c.body, depth + 1)
            elif isinstance(s, (ast.With, ast.AsyncWith)):
                walk_stmts(s.body, depth)
            elif isinstance(s, (ast.Break, ast.Continue)):
                score += 1
    walk_stmts(fn_node.body, 0)
    return score

def _dotted_call(call: ast.Call) -> str:
    return raw if DOTTED_ID_RE.match(raw := ast.unparse(call.func)) else ""

def _is_mutable_expr(expr: ast.AST | None) -> bool:
    return isinstance(expr, (ast.List, ast.Dict, ast.Set)) or (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id in {"list", "dict", "set", "defaultdict", "Counter", "deque"})

def _is_empty_fallback(expr: ast.AST | None) -> bool:
    return expr is None or (isinstance(expr, ast.Constant) and expr.value in (None, False, 0, "", b"")) or (isinstance(expr, (ast.List, ast.Tuple, ast.Set)) and not expr.elts) or (isinstance(expr, ast.Dict) and not expr.keys)

def _ast_skeleton(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    return "|".join(f"{type(n).__name__}:{type(n.value).__name__}" if isinstance(n, ast.Constant) else type(n).__name__ for s in fn_node.body for n in ast.walk(s) if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)))

def _py_signals(tree: ast.Module) -> list[str]:
    ids = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {s for n in ast.walk(tree) if isinstance(n, ast.alias) for s in (n.name.split(".")[0], n.name.split(".")[-1])} | {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    return sorted((ids & BOUNDARY_TOKENS) | ({"os.replace"} if any(isinstance(n, ast.Attribute) and n.attr == "replace" and isinstance(n.value, ast.Name) and n.value.id == "os" for n in ast.walk(tree)) else set()))

def _check_unreachable(stmts: list[ast.stmt], rel_path: str, out: list[dict[str, Any]]) -> None:
    term = False
    for s in stmts:
        if term:
            out.append(make_finding("error", "architecture", "unreachable_code", rel_path, s.lineno, f"Unreachable statement (`{type(s).__name__}`) after terminal jump."))
            break
        term = isinstance(s, (ast.Return, ast.Raise, ast.Break, ast.Continue))
        blocks = [sub for a in ("body", "orelse", "finalbody") if isinstance(sub := getattr(s, a, None), list) and not isinstance(s, ast.ClassDef)] + ([h.body for h in s.handlers] if isinstance(s, ast.Try) else [])
        for blk in blocks:
            _check_unreachable(blk, rel_path, out)

def _build_py_mod_map(root: Path, py_files: list[Path]) -> dict[str, str]:
    mod_map: dict[str, str] = {}
    for fp in py_files:
        rel = fp.relative_to(root)
        parts = [p for p in rel.with_suffix("").parts if p != "__init__"]
        if parts:
            rel_s = rel.as_posix()
            mod_map[".".join(parts)] = rel_s
            if parts[0] in {"src", "lib", "app"} and len(parts) > 1:
                mod_map[".".join(parts[1:])] = rel_s
            if parts[0] == "packages" and len(parts) > 2:
                mod_map[".".join(parts[2:])] = rel_s
    return mod_map

def _resolve_py_mod(dotted: str, mod_map: dict[str, str]) -> str:
    parts = dotted.split(".")
    return next((mod_map[".".join(parts[:end])] for end in range(len(parts), 0, -1) if ".".join(parts[:end]) in mod_map), "")

def _extract_py_imports(tree: ast.Module, cur_rel: Path, mod_map: dict[str, str], *, include_nested: bool) -> list[tuple[int, str, str]]:
    edges: list[tuple[int, str, str]] = []
    def add_stmt(s: ast.Import | ast.ImportFrom) -> None:
        if isinstance(s, ast.Import):
            edges.extend((s.lineno, a.name, _resolve_py_mod(a.name, mod_map)) for a in s.names)
            return
        pkg = list(cur_rel.parent.parts)[: max(0, len(cur_rel.parent.parts) - (s.level - 1))] if s.level > 0 else []
        full = ".".join(pkg + (s.module.split(".") if s.module else [])) if s.level > 0 else (s.module or "")
        valid = [h for a in s.names if (h := (s.lineno, f"{full}.{a.name}".strip("."), _resolve_py_mod(f"{full}.{a.name}".strip("."), mod_map)))[2]]
        edges.extend(valid or ([(s.lineno, full, _resolve_py_mod(full, mod_map))] if full else []))
    if include_nested:
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                add_stmt(n)
        return edges
    def visit_top(stmts: list[ast.stmt]) -> None:
        for s in stmts:
            if isinstance(s, ast.If) and "TYPE_CHECKING" not in ast.unparse(s.test):
                visit_top(s.body)
                visit_top(s.orelse)
            elif isinstance(s, ast.Try):
                for b in [s.body, *(h.body for h in s.handlers)]:
                    visit_top(b)
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                add_stmt(s)
    visit_top(tree.body)
    return edges


def _scan_py_module(tree: ast.Module, lines: list[str], *, rel: Path, rel_str: str, is_test: bool, is_mirror: bool, mod_map: dict[str, str], import_graph: dict[str, list[tuple[int, str]]], direct_tests: dict[str, set[str]], clones: dict[str, list[tuple[str, int, str]]], out: list[dict[str, Any]]) -> tuple[int, str]:
    _check_unreachable(tree.body, rel_str, out)
    if is_test:
        direct_tests_for_file = [tgt for _, _, tgt in _extract_py_imports(tree, rel, mod_map, include_nested=True) if tgt and not is_test_path(tuple(Path(tgt).parts), Path(tgt))]
        for tgt in direct_tests_for_file:
            direct_tests[tgt].add(rel_str)
    lower_dirs = {p.lower() for p in rel.parts[:-1]}
    in_foundation, seen_edges = bool(lower_dirs & FOUNDATION_DIRS) and not (lower_dirs & DELIVERY_DIRS), set()
    for lineno, raw_mod, tgt in _extract_py_imports(tree, rel, mod_map, include_nested=False):
        if tgt and tgt != rel_str and not is_test and (lineno, tgt) not in seen_edges:
            seen_edges.add((lineno, tgt))
            import_graph[rel_str].append((lineno, tgt))
        tgt_parts = tuple(Path(tgt).parts) if tgt else tuple(raw_mod.split("."))
        if not is_test and ((tgt and is_test_path(tgt_parts, Path(tgt))) or any(seg in {"tests", "conftest"} or seg.startswith("test_") for seg in raw_mod.split("."))):
            out.append(make_finding("error", "architecture", "prod_imports_test_module", rel_str, lineno, f"Production module imports test artifact `{raw_mod}`."))
        elif not is_test and in_foundation and tgt and (tp := Path(tgt)) and ({p.lower() for p in tp.parts[:-1]} & DELIVERY_DIRS) and tp.stem.lower() not in CONTRACT_STEMS and (lineno, f"up:{tgt}") not in seen_edges:
            seen_edges.add((lineno, f"up:{tgt}"))
            out.append(make_finding("advisory", "architecture", "upward_layer_coupling", rel_str, lineno, f"Foundation module `{rel_str}` imports upper delivery module `{tgt}`."))
    if not is_test:
        for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
            decs = {d.func.id if isinstance(d, ast.Call) and isinstance(d.func, ast.Name) else (d.id if isinstance(d, ast.Name) else "") for d in cls.decorator_list}
            bases = {b.id if isinstance(b, ast.Name) else (b.attr if isinstance(b, ast.Attribute) else "") for b in cls.bases}
            if "dataclass" in decs or (bases & EXEMPT_BASES):
                continue
            cls_muts = {t.id: s.lineno for s in cls.body if isinstance(s, ast.Assign) and _is_mutable_expr(s.value) for t in s.targets if isinstance(t, ast.Name) and not t.id.isupper() and t.id not in EXEMPT_CLASS_ATTRS}
            cls_muts |= {s.target.id: s.lineno for s in cls.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name) and _is_mutable_expr(s.value) and "ClassVar" not in ast.unparse(s.annotation) and not s.target.id.isupper() and s.target.id not in EXEMPT_CLASS_ATTRS}
            if cls_muts:
                init_shadow = {t.attr for fn in cls.body if isinstance(fn, ast.FunctionDef) and fn.name == "__init__" for sub in ast.walk(fn) if isinstance(sub, ast.Assign) for t in sub.targets if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self"}
                mutated = {sub.func.value.attr for fn in cls.body if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) for sub in ast.walk(fn) if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr in MUTATING_METHODS and isinstance(sub.func.value, ast.Attribute) and isinstance(sub.func.value.value, ast.Name) and sub.func.value.value.id in {"self", "cls"}}
                out.extend(make_finding("error", "reliability", "mutable_class_shared_state", rel_str, ln, f"Class `{cls.name}` mutates class-level `{attr}` via `self.{attr}`.", symbol=f"{cls.name}.{attr}") for attr, ln in cls_muts.items() if attr in mutated and attr not in init_shadow)
    max_cog, top_sym = 0, ""
    priv_defs = {s.name: s.lineno for s in tree.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and s.name.startswith("_") and not s.name.startswith(("__", "visit_")) and s.name != "_" and not s.decorator_list}
    loaded = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    if not is_test and not (loaded & {"getattr", "globals"}):
        out.extend(make_finding("advisory", "architecture", "unused_private_function", rel_str, pln, f"Private function `{pname}` is never referenced.", symbol=pname) for pname, pln in priv_defs.items() if pname not in loaded)
    for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        if not is_test:
            if (cog := cognitive_complexity(fn)) > max_cog:
                max_cog, top_sym = cog, fn.name
            if not is_mirror and (fn.end_lineno or fn.lineno) - fn.lineno + 1 >= 10 and (skel := _ast_skeleton(fn)).count("|") >= 25:
                clones[skel].append((rel_str, fn.lineno, fn.name))
        if (bad_def := next((d for d in list(fn.args.defaults) + [k for k in fn.args.kw_defaults if k is not None] if _is_mutable_expr(d)), None)) is not None:
            out.append(make_finding("error", "reliability", "mutable_default_argument", rel_str, fn.lineno, f"Function `{fn.name}` uses mutable default `{ast.unparse(bad_def)}`.", symbol=fn.name))

        is_async, is_guard = isinstance(fn, ast.AsyncFunctionDef), bool(GUARD_FN_RE.match(fn.name))
        lnodes = _local_nodes(fn)
        expr_calls = {id(s.value) for s in lnodes if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)}
        with_opens = {id(it.context_expr) for s in lnodes if isinstance(s, (ast.With, ast.AsyncWith)) for it in s.items if isinstance(it.context_expr, ast.Call)}
        with_locks = {it.context_expr.id for s in lnodes if isinstance(s, (ast.With, ast.AsyncWith)) for it in s.items if isinstance(it.context_expr, ast.Name)}
        closed = {s.func.value.id for s in lnodes if isinstance(s, ast.Call) and isinstance(s.func, ast.Attribute) and s.func.attr == "close" and isinstance(s.func.value, ast.Name)}
        released = {s.func.value.id for s in lnodes if isinstance(s, ast.Call) and isinstance(s.func, ast.Attribute) and s.func.attr == "release" and isinstance(s.func.value, ast.Name)}
        returned = {s.value.id for s in lnodes if isinstance(s, ast.Return) and isinstance(s.value, ast.Name)}
        try_len = {id(h): len(s.body) for s in lnodes if isinstance(s, ast.Try) for h in s.handlers}
        exit_handled = {id(h) for s in lnodes if isinstance(s, ast.Try) and any(x.type is not None and any(t in ast.unparse(x.type) for t in ("KeyboardInterrupt", "SystemExit")) for x in s.handlers) for h in s.handlers}

        for sub in lnodes:
            if isinstance(sub, ast.ExceptHandler):
                exc_name = ast.unparse(sub.type) if sub.type is not None else ""
                body = [s for s in sub.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))]
                is_noop = len(body) == 1 and (isinstance(body[0], ast.Pass) or (isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and body[0].value.value is Ellipsis))
                raw_h = "\n".join(lines[max(0, sub.lineno - 1) : min(len(lines), sub.end_lineno or sub.lineno)]).lower()
                rationale = "# noqa" in raw_h or "# intentional" in raw_h
                has_raise = any(isinstance(n, ast.Raise) for n in ast.walk(sub))
                has_log = any(isinstance(n, ast.Call) and any(h in _dotted_call(n).lower().split(".") for h in LOG_HINTS) for n in ast.walk(sub))
                exc_used = bool(sub.name and any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id == sub.name for n in ast.walk(sub)))
                if is_noop and sub.type is None:
                    out.append(make_finding("error", "reliability", "bare_or_empty_exception_swallow", rel_str, sub.lineno, f"Bare `except: pass` in `{fn.name}` swallows BaseException.", symbol=fn.name))
                elif not is_test and (sub.type is None or exc_name == "BaseException") and not has_raise and id(sub) not in exit_handled and not rationale and not (exc_used and not has_log):
                    out.append(make_finding("advisory", "reliability", "catching_base_exception_no_reraise", rel_str, sub.lineno, f"`except {exc_name or '<bare>'}:` in `{fn.name}` does not re-raise exits.", symbol=fn.name))
                elif is_noop and exc_name in {"Exception", "BaseException"} and not rationale and not is_test:
                    out.append(make_finding("advisory", "reliability", "broad_exception_silent_fallback", rel_str, sub.lineno, f"`except {exc_name}: pass` in `{fn.name}` discards errors.", symbol=fn.name))
                elif not is_test and exc_name in {"Exception", "BaseException"} and not (has_raise or has_log or rationale or exc_used) and try_len.get(id(sub), 0) >= 6 and len(body) == 1 and (isinstance(body[0], ast.Continue) or (isinstance(body[0], ast.Return) and _is_empty_fallback(body[0].value))):
                    out.append(make_finding("advisory", "reliability", "broad_exception_silent_fallback", rel_str, sub.lineno, f"`except {exc_name}:` over {try_len[id(sub)]}-stmt `try` returns silently.", symbol=fn.name))
                if is_guard:
                    out.extend(make_finding("error", "reliability", "fail_open_guard_exception", rel_str, hs.lineno, f"Guard `{fn.name}` returns `True` inside `except` (Fail-Open).", symbol=fn.name) for hs in ast.walk(sub) if isinstance(hs, ast.Return) and isinstance(hs.value, ast.Constant) and hs.value.value is True)
            elif not is_test and isinstance(sub, ast.Assign) and isinstance(sub.value, ast.Call) and _dotted_call(sub.value) in {"open", "io.open"} and id(sub.value) not in with_opens:
                tgts = [t.id for t in sub.targets if isinstance(t, ast.Name)]
                if tgts and not any(t in closed or t in returned for t in tgts):
                    out.append(make_finding("advisory", "reliability", "unclosed_resource_or_lock", rel_str, sub.lineno, f"Handle `{tgts[0]} = open(...)` in `{fn.name}` lacks `with`/`.close()`.", symbol=fn.name))
            elif not is_test and isinstance(sub, ast.Call):
                cname = _dotted_call(sub)
                if is_async and cname == "time.sleep":
                    out.append(make_finding("error", "reliability", "blocking_sleep_in_async_fn", rel_str, sub.lineno, f"Sync `time.sleep` inside `async def {fn.name}` freezes event loop.", symbol=fn.name))
                elif is_async and cname in BLOCKING_CALLS:
                    out.append(make_finding("advisory", "reliability", "blocking_io_in_async_fn", rel_str, sub.lineno, f"Sync `{cname}` inside `async def {fn.name}` blocks event loop.", symbol=fn.name))
                if id(sub) in expr_calls and cname in {"asyncio.create_task", "loop.create_task"}:
                    out.append(make_finding("advisory", "reliability", "fire_and_forget_async_task", rel_str, sub.lineno, f"Unreferenced `{cname}` in `{fn.name}` drops task exceptions.", symbol=fn.name))
                if isinstance(sub.func, ast.Attribute) and sub.func.attr == "acquire" and isinstance(sub.func.value, ast.Name) and sub.func.value.id not in (with_locks | released) and not sub.args and not sub.keywords:
                    out.append(make_finding("advisory", "reliability", "unclosed_resource_or_lock", rel_str, sub.lineno, f"Lock `{sub.func.value.id}.acquire()` in `{fn.name}` lacks `.release()`/`with`.", symbol=fn.name))
                if cname in BLOCKING_CALLS and not any(kw.arg in {"timeout", None} for kw in sub.keywords):
                    out.append(make_finding("advisory", "reliability", "missing_io_or_subprocess_timeout", rel_str, sub.lineno, f"Blocking `{cname}(...)` in `{fn.name}` omits `timeout=`.", symbol=fn.name))
                if id(sub) in expr_calls and cname in SUBPROCESS_EXIT_CALLS and not any(kw.arg in {"check", None} for kw in sub.keywords):
                    out.append(make_finding("advisory", "reliability", "unchecked_subprocess_exit_code", rel_str, sub.lineno, f"Standalone `{cname}(...)` in `{fn.name}` omits `check=True`.", symbol=fn.name))
    return max_cog, top_sym


def _scan_py_tests(tree: ast.Module, rel_path: str, out: list[dict[str, Any]]) -> tuple[int, int]:
    total = skipped = 0
    for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")):
        total += 1
        decs = [(d.func.id if isinstance(d.func, ast.Name) else d.func.attr if isinstance(d.func, ast.Attribute) else "", d) if isinstance(d, ast.Call) else ((d.id if isinstance(d, ast.Name) else d.attr if isinstance(d, ast.Attribute) else ""), d) for d in fn.decorator_list]
        skip_decs = [(dn, dn_node) for dn, dn_node in decs if dn in {"skip", "skipIf", "skipUnless", "xfail"}]
        if skip_decs:
            skipped += 1
            for dn, dn_node in skip_decs:
                has_reason = isinstance(dn_node, ast.Call) and ((dn in {"skipIf", "skipUnless"} and len(dn_node.args) >= 2) or (dn in {"skip", "xfail"} and dn_node.args and isinstance(dn_node.args[0], ast.Constant) and bool(str(dn_node.args[0].value).strip())) or any(kw.arg == "reason" and isinstance(kw.value, ast.Constant) and bool(str(kw.value.value).strip()) for kw in dn_node.keywords))
                if not has_reason:
                    out.append(make_finding("advisory", "testing", "skipped_or_xfail_test_debt", rel_path, fn.lineno, f"Test `{fn.name}` uses `@{dn}` without `reason`.", symbol=fn.name))
            continue
        asserts = mock_asserts = real_asserts = 0
        mocks = sum(1 for dn, _ in decs if dn == "patch")
        for sub in ast.walk(fn):
            if isinstance(sub, ast.Assert):
                asserts += 1
                t = sub.test
                if (isinstance(t, ast.Constant) and bool(t.value) is True) or (isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], (ast.Eq, ast.Is)) and ast.unparse(t.left) == ast.unparse(t.comparators[0])):
                    out.append(make_finding("error", "testing", "tautological_assertion", rel_path, sub.lineno, f"Tautological `assert {ast.unparse(t)}` in `{fn.name}`.", symbol=fn.name))
                elif isinstance(t, ast.Attribute) and t.attr in MOCK_ONLY_ATTRS:
                    mock_asserts += 1
                else:
                    real_asserts += 1
            elif isinstance(sub, ast.Call):
                cname = _dotted_call(sub)
                leaf = cname.split(".")[-1]
                mocks += leaf in MOCK_CALLS or cname.endswith("monkeypatch.setattr")
                if leaf in {"raises", "warns", "deprecated_call", "assertRaises", "assertRaisesRegex", "assertWarns"}:
                    asserts += 1
                    real_asserts += 1
                elif leaf in MOCK_ONLY_ATTRS:
                    asserts += 1
                    mock_asserts += 1
                elif leaf.startswith(("assert", "expect", "should", "fail")):
                    asserts += 1
                    is_taut = (leaf in {"assertTrue", "assertFalse"} and sub.args and isinstance(sub.args[0], ast.Constant) and bool(sub.args[0].value) is (leaf == "assertTrue")) or (leaf == "assertEqual" and len(sub.args) >= 2 and ast.unparse(sub.args[0]) == ast.unparse(sub.args[1]))
                    if is_taut:
                        out.append(make_finding("error", "testing", "tautological_assertion", rel_path, sub.lineno, f"Tautological `{leaf}` in `{fn.name}`.", symbol=fn.name))
                    else:
                        real_asserts += 1
        if asserts == 0:
            out.append(make_finding("error", "testing", "hollow_test_no_assertions", rel_path, fn.lineno, f"Test `{fn.name}` has zero assertions.", symbol=fn.name))
        elif mocks >= 3 and mock_asserts > 0 and real_asserts == 0:
            out.append(make_finding("advisory", "testing", "over_mocked_shallow_test", rel_path, fn.lineno, f"Test `{fn.name}` configures {mocks} mocks and only asserts mock calls.", symbol=fn.name))
    if total >= 4 and skipped / total >= 0.30:
        out.append(make_finding("advisory", "testing", "skipped_or_xfail_test_debt", rel_path, 1, f"High skipped/xfail ratio in `{rel_path}` ({skipped}/{total})."))
    return total, skipped


def _scan_js_ts_module(fp: Path, root: Path, src: str, is_test: bool, import_graph: dict[str, list[tuple[int, str]]], direct_tests: dict[str, set[str]], out: list[dict[str, Any]]) -> tuple[int, int, list[str]]:
    rel_str, masked = fp.relative_to(root).as_posix(), mask_c_tokens(src)
    js_sigs = sorted(set(BOUNDARY_RE.findall(masked)))
    for m in JS_IMPORT_RE.finditer(src):
        if m.group(1).startswith("."):
            base = (fp.parent / m.group(1)).resolve()
            cand = next((c for c in [base, *(base.with_suffix(e) for e in JS_TS_EXTS), *(base / f"index{e}" for e in JS_TS_EXTS)] if c.is_file() and c.is_relative_to(root)), None)
            if cand is not None:
                tgt = cand.relative_to(root).as_posix()
                if is_test and not is_test_path(tuple(Path(tgt).parts), Path(tgt)):
                    direct_tests[tgt].add(rel_str)
                elif not is_test and tgt != rel_str:
                    import_graph[rel_str].append((src.count("\n", 0, m.start()) + 1, tgt))
    out.extend(make_finding("error", "reliability", "bare_or_empty_exception_swallow", rel_str, masked.count("\n", 0, m.start()) + 1, "Empty `catch {}` block silently swallows runtime exceptions.") for m in JS_EMPTY_CATCH_RE.finditer(masked) if "//" not in src[m.start() : m.end()] and "/*" not in src[m.start() : m.end()])
    out.extend(make_finding("error", "reliability", "fail_open_guard_exception", rel_str, masked.count("\n", 0, m.start()) + 1, f"Guard `{ m.group(1) or m.group(2)}` returns `true` inside `catch` (Fail-Open).", symbol=(m.group(1) or m.group(2) or "")) for m in JS_GUARD_TRUE_RE.finditer(masked) if GUARD_FN_RE.match(m.group(1) or m.group(2) or ""))
    if not is_test:
        return 0, 0, js_sigs
    skipped = len(JS_SKIP_RE.findall(masked))
    out.extend(make_finding("advisory", "testing", "skipped_or_xfail_test_debt", rel_str, masked.count("\n", 0, m.start()) + 1, "Skipped `.skip(...)` test left in suite.") for m in JS_SKIP_RE.finditer(masked))
    out.extend(make_finding("error", "testing", "tautological_assertion", rel_str, src.count("\n", 0, m.start()) + 1, f"Tautological `{m.group(0)}` assertion always passes.") for m in JS_TAUTOLOGY_RE.finditer(src) if masked[m.start()] != " ")
    tests = [m for m in JS_TEST_RE.finditer(src) if masked[m.start()] != " "]
    out.extend(make_finding("error", "testing", "hollow_test_no_assertions", rel_str, src.count("\n", 0, m.start()) + 1, f"Test `{m.group(2)}` has no `expect`/`assert` check.", symbol=m.group(2)) for m in tests if not re.search(r"\b(?:expect|assert|should|rejects|throws)\b", brace_body(masked, m.end() - 1)))
    return len(tests) + skipped, skipped, js_sigs


def _find_import_cycles(graph: dict[str, list[tuple[int, str]]]) -> list[tuple[list[str], int]]:
    idx_counter, indices, lowlink, on_stack, stack, sccs = 0, {}, {}, set(), [], []
    nodes = sorted(set(graph) | {w for es in graph.values() for _, w in es})
    if len(nodes) + 200 > sys.getrecursionlimit():
        sys.setrecursionlimit(len(nodes) + 500)
    def dfs(v: str) -> None:
        nonlocal idx_counter
        indices[v] = lowlink[v] = idx_counter
        idx_counter += 1
        stack.append(v)
        on_stack.add(v)
        for _, w in graph.get(v, []):
            if w not in indices:
                dfs(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], indices[w])
        if lowlink[v] == indices[v]:
            comp: list[str] = []
            while True:
                on_stack.remove(w := stack.pop())
                comp.append(w)
                if w == v:
                    break
            if len(comp) >= 2:
                sccs.append(sorted(comp))
    for n in nodes:
        if n not in indices:
            dfs(n)
    cycles: list[tuple[list[str], int]] = []
    for comp in sorted(sccs):
        cset, start = set(comp), comp[0]
        q: deque[tuple[str, list[str], int]] = deque((nxt, [start, nxt], ln) for ln, nxt in graph.get(start, []) if nxt in cset)
        seen, found = {start}, None
        while q and found is None:
            cur, path, ln0 = q.popleft()
            for _, nxt in graph.get(cur, []):
                if nxt == start:
                    found = (path + [start], ln0)
                    break
                if nxt in cset and nxt not in seen:
                    seen.add(nxt)
                    q.append((nxt, path + [nxt], ln0))
        cycles.append(found or (comp + [start], 1))
    return cycles

def _bfs_reach(seeds: set[str], adj: dict[str, set[str]]) -> set[str]:
    seen, q = set(seeds), deque(seeds)
    while q:
        for nxt in adj.get(q.popleft(), ()):
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return seen

def scan_repository(root: Path, *, pillars: set[str] | None = None, include_fixtures: bool = False, extra_exclude_dirs: set[str] | None = None, churn_days: int = 90) -> dict[str, Any]:
    resolved, active_pillars = root.resolve(), (pillars or {"architecture", "reliability", "testing"})
    all_files = collect_repo_files(resolved, include_fixtures=include_fixtures, extra_exclude_dirs=extra_exclude_dirs)
    git_ok, churn_map, co_changes = mine_git_evolution(resolved, {f.relative_to(resolved).as_posix() for f in all_files}, days=churn_days)
    py_mod_map = _build_py_mod_map(resolved, [f for f in all_files if f.suffix.lower() == ".py"])
    findings, test_blobs, unparsed = [], [], []
    import_graph, direct_tests, clones = defaultdict(list), defaultdict(set), defaultdict(list)
    lang_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {"files": 0, "loc": 0, "depth": ""})
    prod_meta, file_hashes = {}, set()
    prod_files = test_files = prod_loc = test_loc = total_tests = skipped_tests = 0

    for fp in all_files:
        rel = fp.relative_to(resolved)
        rel_str, ext, is_test = rel.as_posix(), fp.suffix.lower(), is_test_path(rel.parts, fp)
        try:
            if b"\x00" in (raw := fp.read_bytes())[:64]:
                continue
            src = raw.decode("utf-8", errors="replace")
        except OSError:
            continue
        lines = src.splitlines()
        cpfx = "#" if ext in {".py", ".sh", ".bash", ".rb"} else "//"
        clines = sum(1 for ln in lines if ln.strip() and not ln.strip().startswith(cpfx))
        lang_stats[ext] = {"files": lang_stats[ext]["files"] + 1, "loc": lang_stats[ext]["loc"] + clines, "depth": "ast_and_topology" if ext == ".py" else ("import_topology_and_guards" if ext in JS_TS_EXTS else "inventory_only_use_native_toolchain")}
        is_mirror = (sha := hashlib.sha256(raw).hexdigest()) in file_hashes
        file_hashes.add(sha)
        if is_test:
            test_files, test_loc = test_files + 1, test_loc + clines
            test_blobs.append(src)
        else:
            prod_files, prod_loc = prod_files + 1, prod_loc + clines
            prod_meta[rel_str] = {"loc": clines, "ext": ext, "stem": fp.stem, "parts": rel.parts, "mirror": is_mirror, "cog": 0, "top_sym": "", "signals": []}
        if ext in TOOLCHAIN_EXTS:
            continue
        if ext in JS_TS_EXTS:
            tc, sc, js_sigs = _scan_js_ts_module(fp, resolved, src, is_test, import_graph, direct_tests, findings)
            if not is_test:
                prod_meta[rel_str]["signals"] = js_sigs
            total_tests, skipped_tests = total_tests + tc, skipped_tests + sc
            continue
        try:
            tree = ast.parse(src, filename=rel_str)
        except SyntaxError as exc:
            unparsed.append(rel_str)
            findings.append(make_finding("error", "architecture", "syntax_parse_error", rel_str, exc.lineno or 1, f"Python syntax error ({exc.msg}); AST checks skipped."))
            continue
        max_cog, top_sym = _scan_py_module(tree, lines, rel=rel, rel_str=rel_str, is_test=is_test, is_mirror=is_mirror, mod_map=py_mod_map, import_graph=import_graph, direct_tests=direct_tests, clones=clones, out=findings)
        if not is_test and rel_str in prod_meta:
            prod_meta[rel_str]["cog"], prod_meta[rel_str]["top_sym"], prod_meta[rel_str]["signals"] = max_cog, top_sym, _py_signals(tree)
        elif is_test:
            tc, sc = _scan_py_tests(tree, rel_str, findings)
            total_tests, skipped_tests = total_tests + tc, skipped_tests + sc

    findings.extend(make_finding("error", "architecture", "circular_module_dependency", cyc[0], ln, f"Circular import cycle: {' -> '.join(cyc)}") for cyc, ln in _find_import_cycles(import_graph))
    findings.extend(make_finding("advisory", "architecture", "duplicate_function_clone", ls[1][0], ls[1][1], f"Function `{ls[1][2]}` clones structure of `{ls[0][0]}:{ls[0][1]}` (`{ls[0][2]}`).", symbol=ls[1][2]) for ls in clones.values() if len(ls) >= 2 and (ls[0][0], ls[0][2]) != (ls[1][0], ls[1][2]))

    fwd_adj = {m: {t for _, t in es if t in prod_meta} for m, es in import_graph.items()}
    rev_adj: dict[str, set[str]] = defaultdict(set)
    for src_m, tgts in fwd_adj.items():
        for t in tgts:
            rev_adj[t].add(src_m)
    reachable_prod, combined_tests = _bfs_reach(set(direct_tests.keys()), fwd_adj), "\n".join(test_blobs)

    if prod_files >= 3 and prod_loc >= 200 and test_files == 0:
        findings.append(make_finding("advisory", "testing", "missing_test_suite", ".", 1, f"Repository has {prod_files} production files ({prod_loc} LOC) and 0 test files."))
    elif test_files > 0:
        for rel_str, meta in prod_meta.items():
            if meta["mirror"] or meta["loc"] < 80 or meta["stem"].lower() in ENTRYPOINT_STEMS or ({"scripts", "examples", "samples", "demos", "migrations"} & {p.lower() for p in meta["parts"][:-1]}) or rel_str in reachable_prod:
                continue
            if (meta["ext"] in IMPORT_GRAPH_EXTS and (Path(rel_str).name in combined_tests or rel_str in combined_tests)) or (meta["ext"] not in IMPORT_GRAPH_EXTS and re.search(rf"\b{re.escape(meta['stem'])}\b", combined_tests)):
                continue
            findings.append(make_finding("advisory", "testing", "untested_core_module", rel_str, 1, f"Module `{rel_str}` ({meta['loc']} LOC) is unreachable from test imports across {test_files} test file(s)."))

    filtered = sorted([f for f in findings if f["pillar"] in active_pillars], key=lambda x: (0 if x["tier"] == "error" else 1, x["pillar"], x["file"], x["line"], x["kind"]))
    hard_errors, advisories = [f for f in filtered if f["tier"] == "error"], [f for f in filtered if f["tier"] == "advisory"]
    flag_counts = Counter(f["file"] for f in filtered if f["file"] != ".")
    co_map: dict[str, list[str]] = defaultdict(list)
    for tc in co_changes:
        a, b = tc["files"]
        tc["has_direct_import"] = (b in fwd_adj.get(a, set())) or (a in fwd_adj.get(b, set()))
        co_map[a].append(f"{b}({tc['shared_commits']})")
        co_map[b].append(f"{a}({tc['shared_commits']})")

    candidates, debt_rows = [], []
    for rel_str, meta in prod_meta.items():
        if meta["mirror"] or meta["ext"] not in IMPORT_GRAPH_EXTS:
            continue
        direct_ca, ce, trans_ca = len(rev_adj.get(rel_str, set())), len(fwd_adj.get(rel_str, set())), len(_bfs_reach({rel_str}, rev_adj) - {rel_str})
        instab, churn, cog, clines, sigs = (round(ce / (direct_ca + ce), 2) if (direct_ca + ce) else 0.0), churn_map.get(rel_str, 0), meta["cog"], meta["loc"], meta["signals"]
        d_tests, is_tested = sorted(direct_tests.get(rel_str, set())), (rel_str in reachable_prod or Path(rel_str).name in combined_tests)
        prio = round((1.0 + math.log1p(trans_ca)) * (1.0 + min(cog / 25.0, 3.0) + math.log1p(churn) + min(len(sigs) * 0.35, 2.0)) * (1.6 if not is_tested else (1.25 if not d_tests else 1.0)), 2)
        if clines > 600 or cog >= 25:
            debt_rows.append({"file": rel_str, "code_lines": clines, "max_cognitive": cog, "top_symbol": meta["top_sym"], "churn_90d": churn, "fan_in": trans_ca, "debt_score": round((cog + clines / 40.0) * (1.0 + math.log1p(churn)), 1)})
        is_hub, is_churn, is_bound = (trans_ca >= 2 or direct_ca >= 2), (churn >= 2), (bool(sigs) and clines >= 40)
        if is_hub or is_churn or is_bound:
            ch = "hub+boundary" if (is_hub and is_bound) else ("core_hub" if is_hub else ("churn+boundary" if (is_churn and is_bound) else ("stateful_boundary" if is_bound else "churn_hotspot")))
            candidates.append({"file": rel_str, "channel": ch, "risk_priority": prio, "code_lines": clines, "fan_in": trans_ca, "direct_fan_in": direct_ca, "fan_out": ce, "instability": instab, "max_cognitive": cog, "churn_90d": churn, "signals": sigs[:5], "static_flags": flag_counts.get(rel_str, 0), "callers": sorted(rev_adj.get(rel_str, set()))[:3], "callees": sorted(fwd_adj.get(rel_str, set()))[:3], "co_changed_with": co_map.get(rel_str, [])[:2], "paired_tests": d_tests[:3] if d_tests else (["INDIRECT_ONLY"] if is_tested else ["UNREACHABLE"])})

    candidates.sort(key=lambda x: (-x["risk_priority"], x["file"]))
    hubs = [c for c in candidates if "hub" in c["channel"] or c["channel"] == "churn_hotspot"][:4]
    picked = {c["file"]: c for c in hubs + [c for c in candidates if "boundary" in c["channel"] and c["file"] not in {h["file"] for h in hubs}][:4]}
    for c in candidates:
        if len(picked) < 8:
            picked.setdefault(c["file"], c)
    deep_queue = sorted(picked.values(), key=lambda x: (-x["risk_priority"], x["file"]))
    non_ast = [f"{ext} ({v['files']}f/{v['loc']:,}L: {v['depth']})" for ext, v in sorted(lang_stats.items()) if v["depth"] != "ast_and_topology"]
    disclosures = ([f"Non-Python languages rely on native toolchains + semantic review: {'; '.join(non_ast)}"] if non_ast else []) + ([f"Unparsed files skipped: {unparsed[:5]}"] if unparsed else []) + ["Offline source mapping cannot prove runtime race stress, external API contracts, or C/C++ memory safety without sanitizers."]
    return {
        "root": str(resolved), "hard_errors": hard_errors, "advisories": advisories,
        "summary": {
            "production_files": prod_files, "test_files": test_files, "production_code_lines": prod_loc, "test_code_lines": test_loc,
            "test_to_code_ratio": round(test_loc / prod_loc, 3) if prod_loc else 0.0, "total_tests_detected": total_tests, "skipped_tests_detected": skipped_tests,
            "hard_errors": len(hard_errors), "advisories": len(advisories), "git_history_available": git_ok, "native_toolchains_detected": detect_native_toolchains(resolved),
            "pillars": {p: {"hard_errors": sum(1 for f in hard_errors if f["pillar"] == p), "advisories": sum(1 for f in advisories if f["pillar"] == p)} for p in ("architecture", "reliability", "testing") if p in active_pillars},
            "language_coverage": dict(sorted(lang_stats.items())), "structural_debt_top": sorted(debt_rows, key=lambda x: (-x["debt_score"], x["file"]))[:5],
            "mandatory_deep_read_queue": deep_queue, "zero_flag_spot_check_queue": [c for c in candidates if c["static_flags"] == 0][:6],
            "temporal_couplings": co_changes, "prod_test_pairings": [{"file": c["file"], "fan_in": c["fan_in"], "paired_tests": c["paired_tests"]} for c in deep_queue], "blind_spot_disclosures": disclosures,
        },
    }


def _print_report(rep: dict[str, Any], errors_only: bool) -> None:
    s = rep["summary"]
    print(f"=== Codebase Risk Cartographer ({rep['root']}) ===\nScale     : prod={s['production_files']} files ({s['production_code_lines']:,} LOC) | tests={s['test_files']} files ({s['test_code_lines']:,} LOC, ratio={s['test_to_code_ratio']}) | cases={s['total_tests_detected']} ({s['skipped_tests_detected']} skipped)\nSignals   : hard_errors={s['hard_errors']} | advisories={s['advisories']} | git_90d={'active' if s['git_history_available'] else 'unavailable (static fallback)'}")
    if s["native_toolchains_detected"]:
        print(f"Toolchains: {' | '.join(s['native_toolchains_detected'])}")
    if s["language_coverage"]:
        print("Languages : " + ", ".join(f"{k}={v['files']}f/{v['loc']:,}L({v['depth']})" for k, v in s["language_coverage"].items()))
    if s["structural_debt_top"] and not errors_only:
        print("\n[Top Structural Complexity Debt (Python Nesting x 90d-Churn — Folded Summary)]\n" + "\n".join(f"  - {d['file']} ({d['code_lines']} LOC | cog={(str(d['max_cognitive']) + '(py_nesting)') if d['file'].endswith('.py') else 'n/a'} in `{d['top_symbol']}` | churn_90d={d['churn_90d']}(commits) | Ca_trans={d['fan_in']}(dependents))" for d in s["structural_debt_top"]))
    if s["mandatory_deep_read_queue"] and not errors_only:
        print("\n[Mandatory Deep-Read Queue (Core Hubs + Stateful Boundaries — 100% Inspection Required)]")
        for c in s["mandatory_deep_read_queue"]:
            print(f"  - [{c['channel']}] {c['file']} (prio={c['risk_priority']} | Ca={c['direct_fan_in']}(direct)/{c['fan_in']}(transitive), Ce={c['fan_out']}(imports), I={c['instability']} | cog={(str(c['max_cognitive']) + '(py_nesting)') if c['file'].endswith('.py') else 'n/a'}, churn={c['churn_90d']}(90d_commits), flags={c['static_flags']})\n      edges: callers={c['callers']} -> callees={c['callees']}" + (f" | co_changed={c['co_changed_with']}" if c["co_changed_with"] else "") + f" | signals={c['signals']}\n      tests: {c['paired_tests']}")
    print(f"\n[Hard Errors] {len(rep['hard_errors'])} deterministic defect(s)." + ("".join(f"\n  [ERROR] ({f['pillar']}/{f['kind']}) {f['file']}:{f['line']} — {f['message']}" for f in rep["hard_errors"])))
    if not errors_only and rep["advisories"]:
        print(f"\n[Advisories] {len(rep['advisories'])} actionable semantic warning(s):" + ("".join(f"\n  [WARN]  ({f['pillar']}/{f['kind']}) {f['file']}:{f['line']} — {f['message']}" for f in rep["advisories"])))

def main() -> int:
    ap = argparse.ArgumentParser(description="Lean Codebase Risk Cartographer")
    for flag, kw in (("--root", {"default": "."}), ("--pillar", {"default": "architecture,reliability,testing"}), ("--exclude-dirs", {"default": ""}), ("--churn-days", {"type": int, "default": 90})):
        ap.add_argument(flag, **kw)
    for bflag in ("--json", "--errors-only", "--include-fixtures"):
        ap.add_argument(bflag, action="store_true")
    args = ap.parse_args()
    pillars = {p.strip().lower() for p in args.pillar.split(",") if p.strip()} & {"architecture", "reliability", "testing"}
    if not Path(args.root).is_dir():
        return print(f"[code_health_scan] Directory not found: `{args.root}`", file=sys.stderr) or 2
    try:
        rep = scan_repository(Path(args.root), pillars=pillars or None, include_fixtures=args.include_fixtures, extra_exclude_dirs={d.strip() for d in args.exclude_dirs.split(",") if d.strip()}, churn_days=args.churn_days)
    except PermissionError as exc: return print(f"[code_health_scan] PermissionError reading `{args.root}`: {exc}", file=sys.stderr) or 3
    if args.json:
        print(json.dumps({**rep, **({"advisories": []} if args.errors_only else {})}, ensure_ascii=False, indent=2))
    else:
        _print_report(rep, args.errors_only)
    return 1 if rep["hard_errors"] else (2 if (rep["advisories"] and not args.errors_only) else 0)

if __name__ == "__main__":
    sys.exit(main())
