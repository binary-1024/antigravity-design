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
import os
import re
import subprocess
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


def _detect_subshell_path_export() -> str:
    home = Path.home()
    nvm_bins = sorted((home / ".nvm" / "versions" / "node").glob("*/bin"), reverse=True)[:1] if (home / ".nvm" / "versions" / "node").is_dir() else []
    candidate_dirs = [
        home / ".local" / "bin",
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        Path("/usr/local/go/bin"),
        home / ".cargo" / "bin",
        home / ".volta" / "bin",
        *nvm_bins,
    ]
    base_dirs = {Path("/usr/bin"), Path("/bin"), Path("/usr/sbin"), Path("/sbin")}
    needed: list[str] = []
    for b in ("rg", "uv", "node", "pnpm", "go", "cargo", "just"):
        if any((bd / b).is_file() for bd in base_dirs):
            continue
        for cd in candidate_dirs:
            if (cd / b).is_file():
                pretty = str(cd).replace(str(home), "$HOME")
                if pretty not in needed:
                    needed.append(pretty)
                break
    return f'export PATH="{":".join(needed)}:$PATH"' if needed else ""


def _probe_venv_status(root: Path) -> tuple[str, str]:
    """Return ('ok'|'blocked'|'none', venv_prefix_or_warning)."""
    for venv_name in (".venv", "venv"):
        vpy = root / venv_name / "bin" / "python"
        if not (vpy.exists() or vpy.is_symlink()):
            continue
        rel = f"{venv_name}/bin/python"
        if not vpy.exists():
            return "blocked", f"`{rel}` is a broken symlink — use `python3`, do NOT retry `{venv_name}`."
        try:
            proc = subprocess.run([str(vpy), "-V"], cwd=str(root), capture_output=True, text=True, timeout=3)
            if proc.returncode == 0:
                return "ok", f"{venv_name}/bin"
            return "blocked", f"`{rel}` failed/blocked (rc={proc.returncode}) — do NOT retry `{venv_name}`; use host `python3`."
        except OSError as exc:
            return "blocked", f"`{rel}` blocked (`{exc.__class__.__name__}`, zsh exit=127) — 0 retries on `{venv_name}`; use host `python3`."
    return "none", ""


def build_agents_md(root: Path) -> str:
    cmds = detect_commands(root)
    dir_lines = "\n".join(list_top_dirs(root))
    path_export = _detect_subshell_path_export()
    path_line = f"- **Subshell PATH setup**: `{path_export}`\n" if path_export else ""
    venv_state, venv_info = _probe_venv_status(root)
    venv_line = f"- **Sandbox venv guard**: {venv_info}\n" if venv_state == "blocked" else ""
    return f"""# Project Agent Rules (`{root.name}`)

## 1. Repository Map
{dir_lines}

## 2. Fast Verification Commands (Run Targeted Checks First)
{path_line}{venv_line}- **Single-file / targeted test**: `{cmds["single_test"]}`
- **Typecheck & lint**: `{cmds["typecheck_lint"]}`
- **Full test suite**: `{cmds["full_test"]}`
- **Install / sync**: `{cmds["install"]}`
- **Dev server**: `{cmds["dev_server"]}`

## 3. Engineering & Safety Invariants
- **Plan & sync before broad edits**: For changes spanning 3+ files or altering public contracts, align on a brief plan and Done Contract first (and keep `docs/design/` + `docs/STATUS.md` in sync if present).
- **Systemic root-cause fixes**: Avoid ad-hoc single-case band-aids; diagnose `Problem -> Context -> Class of Issue -> Systemic Fix -> Verified Impact`.
- **Test integrity**: Never delete, skip, or weaken existing test assertions solely to make a failing suite pass.
- **Evidence & multi-session Git safety**: Cite `file:line` and real command outputs (`TODO(confirm)` for missing facts). Check `git status` & `git log -n 2` before committing; never run blind `git checkout -- .` / `git clean` in shared repos.

## 4. Communication Style
- Respond in concise, structured Chinese unless asked otherwise; keep code identifiers, CLI flags, and commit/technical symbols accurate in English.
"""


def scaffold_design_suite(root: Path, dry_run: bool) -> list[Path]:
    design_dir = root / "docs" / "design"
    changelog_stub = "\n## 变更记录 (Changelog)\n| 日期 | 变更摘要 | 关联模块 |\n| :--- | :--- | :--- |\n"
    files: dict[Path, str] = {
        root / "docs" / "STATUS.md": (
            f"# `{root.name}` Project Status Anchor\n\n"
            "- **终极目标 / North Star**: <!-- 一句话核心交付目标 -->\n"
            "- **当前阶段 / Active Milestone**: `M0 (Design & Walking Skeleton)`\n"
            "- **已完成项 / Completed**:\n  - [ ] 五阶段设计基线定稿 (`docs/design/01..05`)\n"
            "- **下一步动作 / Next 3 Actions**:\n  1. \n  2. \n  3. \n"
            "- **待确认决策 / Open Decisions (`TODO(confirm)`)**:\n  - 无\n"
        ),
        design_dir / "README.md": (
            f"# `{root.name}` 5-Stage Design Suite\n\n"
            "1. [01-feasibility-analysis.md](./01-feasibility-analysis.md) — 环境约束、构建/免构建权衡、依赖降级与风险\n"
            "2. [02-architecture-design.md](./02-architecture-design.md) — 模块边界、状态机、生命周期与硬不变量\n"
            "3. [03-solution-design.md](./03-solution-design.md) — 核心算法、协议设计、异常与极端规模处理\n"
            "4. [04-detailed-dev-design.md](./04-detailed-dev-design.md) — 精确文件路径、数据结构、函数签名、配置项\n"
            "5. [05-verification-design.md](./05-verification-design.md) — 单测/集成/基准矩阵（minimal/realistic/malformed）与 Done Contract\n\n"
            "> **同轮同步规则（Living Sync）**：任何需求、边界、算法、签名或验收标准变更，必须在同一轮同步更新对应 `01..05` 文档及其 Changelog。\n"
        ),
        design_dir / "01-feasibility-analysis.md": f"# 01 · 可行性分析与边界约束\n\n## 1. 目标与非目标\n\n## 2. 运行环境与工具链降级策略\n\n## 3. 核心风险与 ROI 评估\n{changelog_stub}",
        design_dir / "02-architecture-design.md": f"# 02 · 架构设计\n\n## 1. 分层与模块职责边界\n\n## 2. 核心数据流与状态机\n\n## 3. 全局架构不变量（Invariants）\n{changelog_stub}",
        design_dir / "03-solution-design.md": f"# 03 · 方案设计\n\n## 1. 核心机制与算法流程\n\n## 2. 边界态、并发与降级兜底设计\n{changelog_stub}",
        design_dir / "04-detailed-dev-design.md": f"# 04 · 具体开发设计\n\n## 1. 目录与源码文件清单\n\n## 2. 核心类型/Schema 与接口签名\n\n## 3. 行走骨架（M0）与里程碑拆分\n{changelog_stub}",
        design_dir / "05-verification-design.md": f"# 05 · 验证与质量保障设计\n\n## 1. 分层测试矩阵（Minimal / Realistic / Malformed）\n\n## 2. 特性后差分回归门禁（Delta QA）\n\n## 3. Done Contract 验收命令\n{changelog_stub}",
    }
    if dry_run:
        return list(files.keys())

    created: list[Path] = []
    for fp, content in files.items():
        fp.parent.mkdir(parents=True, exist_ok=True)
        if not fp.exists():
            fp.write_text(content, encoding="utf-8")
            created.append(fp)
    return created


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
    parser.add_argument("--with-design-suite", action="store_true", help="Also scaffold 5-stage docs/design/01..05-*.md + docs/STATUS.md")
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
        if args.with_design_suite:
            planned_ds = scaffold_design_suite(root, dry_run=True)
            print("--- [DRY RUN] Planned 5-stage design suite ---")
            for p in planned_ds:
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

    if args.with_design_suite:
        created_ds = scaffold_design_suite(root, dry_run=False)
        print(f"[CREATED] 5-stage design suite & STATUS.md under docs/ ({len(created_ds)} items)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
