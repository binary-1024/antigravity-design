#!/usr/bin/env python3
"""Scaffold Antigravity Project Memory (`AGENTS.md`) & Optional Fact-Locked Spec Folders.

Usage examples:
  python3 .agents/skills/agy-project-pilot/scripts/init_agy_project.py --dry-run
  python3 .agents/skills/agy-project-pilot/scripts/init_agy_project.py
  python3 .agents/skills/agy-project-pilot/scripts/init_agy_project.py --with-spec-dir auth-redesign
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def _python_tooling_flags(root: Path) -> tuple[bool, bool]:
    blob_parts: list[str] = []
    for candidate in [root / "pyproject.toml", *sorted(root.glob("requirements*.txt")), root / "setup.cfg"]:
        if candidate.is_file():
            blob_parts.append(candidate.read_text(encoding="utf-8", errors="replace").lower())
    blob = "\n".join(blob_parts)
    has_pytest = ("pytest" in blob) or (root / "pytest.ini").is_file() or (root / "conftest.py").is_file()
    has_ruff = ("ruff" in blob) or (root / "ruff.toml").is_file() or (root / ".ruff.toml").is_file()
    return has_pytest, has_ruff


def _make_targets(root: Path) -> set[str]:
    for mk_name in ("Makefile", "GNUmakefile"):
        mk = root / mk_name
        if mk.is_file():
            txt = mk.read_text(encoding="utf-8", errors="replace")
            return {m.group(1) for m in re.finditer(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", txt, re.MULTILINE)}
    return set()


def detect_commands(root: Path) -> dict[str, str]:
    cmds = {
        "install": "# TODO(confirm): e.g. npm install / uv sync",
        "single_test": "# TODO(confirm): e.g. npx vitest run <file> / python3 -m unittest <file>",
        "typecheck_lint": "# TODO(confirm): e.g. npm run typecheck && npm run lint",
        "full_test": "# TODO(confirm): e.g. npm test / pytest / go test -race ./...",
        "dev_server": "# TODO(confirm): e.g. npm run dev",
    }

    pkg_json = root / "package.json"
    is_pnpm_ws = (root / "pnpm-workspace.yaml").is_file()
    if pkg_json.is_file() or is_pnpm_ws:
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace")) if pkg_json.is_file() else {}
        except Exception:
            data = {}
        pm = "pnpm" if (is_pnpm_ws or (root / "pnpm-lock.yaml").exists()) else (
            "yarn" if (root / "yarn.lock").exists() else (
                "bun" if (root / "bun.lockb").exists() or (root / "bun.lock").exists() else "npm"
            )
        )
        run_p = f"{pm} run " if pm == "npm" else f"{pm} "
        scripts = data.get("scripts", {}) if isinstance(data, dict) else {}
        deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {})} if isinstance(data, dict) else {}
        is_monorepo = is_pnpm_ws or bool(isinstance(data, dict) and data.get("workspaces")) or (root / "turbo.json").is_file()

        sub_deps: dict = {}
        sample_pkg_test = None
        if is_monorepo:
            for sp_path in sorted(root.glob("*/*/package.json")):
                if "node_modules" in sp_path.parts:
                    continue
                try:
                    sp = json.loads(sp_path.read_text(encoding="utf-8", errors="replace"))
                except Exception:
                    continue
                if isinstance(sp, dict):
                    sub_deps.update(sp.get("dependencies") or {})
                    sub_deps.update(sp.get("devDependencies") or {})
                    if not sample_pkg_test and isinstance(sp.get("scripts"), dict) and "test" in sp["scripts"]:
                        sample_pkg_test = sp.get("name")

        all_deps = {**sub_deps, **deps}
        cmds["install"] = f"{pm} install"
        if "vitest" in all_deps:
            cmds["single_test"] = "npx vitest run <path/to/file.test.ts>"
        elif "jest" in all_deps:
            cmds["single_test"] = "npx jest <path/to/file.test.ts>"
        elif sample_pkg_test and pm == "pnpm":
            cmds["single_test"] = f"pnpm --filter {sample_pkg_test} test"

        if "test" in scripts:
            cmds["full_test"] = f"{pm} test"
        elif is_monorepo and pm == "pnpm":
            cmds["full_test"] = "pnpm -r test"
        if "dev" in scripts:
            cmds["dev_server"] = f"{run_p}dev"
        checks = [f"{run_p}{k}" for k in ("typecheck", "lint") if k in scripts]
        if checks:
            cmds["typecheck_lint"] = " && ".join(checks)
        return cmds

    if (root / "pyproject.toml").is_file() or bool(list(root.glob("requirements*.txt"))):
        has_pytest, has_ruff = _python_tooling_flags(root)
        if (root / "uv.lock").exists():
            cmds["install"] = "uv sync"
        elif (root / "requirements.txt").exists():
            cmds["install"] = "pip install -r requirements.txt"
        else:
            cmds["install"] = "pip install -e ."

        if has_pytest:
            cmds["single_test"] = "pytest <tests/test_module.py> -q"
            cmds["full_test"] = "pytest"
        else:
            cmds["single_test"] = "python3 -m unittest <tests/test_module.py>"
            cmds["full_test"] = "python3 -m unittest discover -s tests"

        cmds["typecheck_lint"] = "ruff check ." if has_ruff else "python3 -m compileall -q ."
        return cmds

    if (root / "go.mod").is_file():
        cmds["install"] = "go mod download"
        cmds["single_test"] = "go test ./<pkg>/... -run <TestName>"
        cmds["typecheck_lint"] = "go vet ./..."
        cmds["full_test"] = "go test -race ./..."
        return cmds

    if (root / "Cargo.toml").is_file():
        cmds["install"] = "cargo fetch"
        cmds["single_test"] = "cargo test <test_name>"
        cmds["typecheck_lint"] = "cargo check --all-targets"
        cmds["full_test"] = "cargo test"
        return cmds

    mk = _make_targets(root)
    if mk:
        if "test" in mk:
            cmds["full_test"] = "make test"
            cmds["single_test"] = "make unit-test" if "unit-test" in mk else "make test"
        checks = [f"make {k}" for k in ("typecheck", "lint", "check") if k in mk]
        if checks:
            cmds["typecheck_lint"] = " && ".join(checks)
        if "dev" in mk:
            cmds["dev_server"] = "make dev"

    return cmds


def list_top_dirs(root: Path) -> list[str]:
    ignore = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next", "target", ".DS_Store"}
    dirs = [
        f"- `{p.name}/`: <!-- brief purpose -->"
        for p in sorted(root.iterdir())
        if p.is_dir() and p.name not in ignore and not p.name.startswith(".")
    ]
    return dirs[:10] or ["- `src/`: <!-- main source code -->"]


def build_agents_md(root: Path) -> str:
    cmds = detect_commands(root)
    dir_lines = "\n".join(list_top_dirs(root))
    return f"""# Project Agent Rules (`{root.name}`)

## 1. Repository Map
{dir_lines}

## 2. Fast Verification Commands (Run Targeted Checks First)
- **Single-file / targeted test**: `{cmds["single_test"]}`
- **Typecheck & lint**: `{cmds["typecheck_lint"]}`
- **Full test suite**: `{cmds["full_test"]}`
- **Install / sync**: `{cmds["install"]}`
- **Dev server**: `{cmds["dev_server"]}`

## 3. Engineering & Safety Invariants
- **Plan before broad edits**: For changes spanning 3+ files or altering public interfaces/schemas, align on a brief plan and verification criteria before editing.
- **Test integrity**: Never delete, skip, or weaken existing test assertions solely to make a failing suite pass.
- **Evidence over assumptions**: Cite concrete `file:line` references and command outputs; use explicit `TODO(confirm): ...` placeholders rather than inventing missing APIs, credentials, or external facts.
- **Swarm & concurrency safety**: Partition parallel tasks by disjoint file ownership; commit and merge `share` workspace changes before killing any worker.

## 4. Communication Style
- Respond in concise, structured Chinese unless asked otherwise; keep code identifiers, CLI flags, and commit/technical symbols accurate in English.
"""


def scaffold_spec_dir(root: Path, topic: str, dry_run: bool) -> list[Path]:
    spec_root = root / "docs" / f"spec-{topic}"
    files: dict[Path, str] = {
        spec_root / "00-brief.md": f"# Brief: {topic}\n\n- **目标 / Goal**:\n- **目标读者 / Audience**:\n- **核心边界 / Non-Goals**:\n- **验收标准 / Done Criteria**:\n",
        spec_root / "02-notes" / "facts.md": "# Verified Facts & Citations\n\n> 仅记录可溯源事实，每条必须标注 `[文件路径:行号]` 或 `[文档名:页码/段落]`；矛盾信息单列，严禁脑补。\n\n",
        spec_root / "03-outline.md": "# Outline\n\n## 章节规划（标题 / 解决的问题 / 调用的 facts 条目 / 预计篇幅）\n\n",
        spec_root / "style-guide.md": (
            "# Style Guide\n\n"
            "## 禁用 AI 腔表达\n"
            "- 避免高频单句“不是 A，而是 B”对仗句式\n"
            "- 避免满篇破折号插播解释\n"
            "- 避免强行凑工整三四个小标题或结尾空洞拔高升华\n"
            "- 资料不足处强制标记 `【待补：具体缺失信息】`，严禁编造出处\n\n"
            "## 标杆语感范文片段\n"
            "<!-- 在此粘贴一段你满意的真实段落，供写作与审稿对齐节奏 -->\n"
        ),
    }
    empty_dirs = [
        spec_root / "01-sources",
        spec_root / "04-drafts",
        spec_root / "05-reviews",
    ]

    created: list[Path] = []
    if dry_run:
        return [*empty_dirs, *files.keys()]

    for d in empty_dirs:
        d.mkdir(parents=True, exist_ok=True)
        gitkeep = d / ".gitkeep"
        if not gitkeep.exists():
            gitkeep.write_text("", encoding="utf-8")
            created.append(d)

    for fp, content in files.items():
        fp.parent.mkdir(parents=True, exist_ok=True)
        if not fp.exists():
            fp.write_text(content, encoding="utf-8")
            created.append(fp)

    return created


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize Antigravity AGENTS.md and optional spec pipeline")
    parser.add_argument("--target", default=".", help="Target repository root (default: .)")
    parser.add_argument("--dry-run", action="store_true", help="Print generated AGENTS.md without writing files")
    parser.add_argument("--force", action="store_true", help="Overwrite existing AGENTS.md")
    parser.add_argument("--with-spec-dir", metavar="TOPIC", help="Also scaffold docs/spec-<TOPIC>/ fact-locked pipeline")
    args = parser.parse_args()

    root = Path(args.target).resolve()
    agents_md_path = root / "AGENTS.md"
    content = build_agents_md(root)
    byte_len = len(content.encode("utf-8"))

    if args.dry_run:
        print(f"--- [DRY RUN] {agents_md_path} ({byte_len} bytes, limit 24000) ---")
        print(content)
        if args.with_spec_dir:
            planned = scaffold_spec_dir(root, args.with_spec_dir, dry_run=True)
            print("--- [DRY RUN] Planned spec directories/files ---")
            for p in planned:
                print(f"  {p.relative_to(root)}")
        return 0

    if agents_md_path.exists() and not args.force:
        print(f"[SKIP] {agents_md_path} already exists (pass --force to overwrite).")
    else:
        agents_md_path.write_text(content, encoding="utf-8")
        print(f"[CREATED] {agents_md_path} ({byte_len} bytes)")

    if args.with_spec_dir:
        created = scaffold_spec_dir(root, args.with_spec_dir, dry_run=False)
        print(f"[CREATED] Fact-locked spec workspace under docs/spec-{args.with_spec_dir}/ ({len(created)} items)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
