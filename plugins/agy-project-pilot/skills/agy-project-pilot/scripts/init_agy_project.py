#!/usr/bin/env python3
"""Scaffold Lean, Zero-Duplication Project `AGENTS.md` & Optional Design/Spec Suites.

Writes ONLY repository-specific physical facts (directory map, polyglot `.venv`-aware
fast verification commands, subshell `PATH` setup, and repo-specific boundaries) so
workspace `AGENTS.md` never duplicates or drifts from global `agy-project-pilot` rules.

Usage examples:
  python3 ~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/init_agy_project.py --dry-run
  python3 ~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/init_agy_project.py --target . --with-design-suite
  python3 ~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/init_agy_project.py --target . --with-spec-dir auth-redesign
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from preflight_check import (  # noqa: E402
    SCAN_IGNORE_DIRS,
    detect_make_or_just_targets,
    detect_subshell_path_gaps,
    probe_venv_runtime,
    python_tooling_flags,
    scan_subpackage_jsons,
)


def detect_commands(root: Path, venv_state: str = "none", venv_bin: str = "") -> dict[str, str]:
    """Collect verification commands across ALL detected stacks (never truncate polyglot repos)."""
    installs: list[str] = []
    single_tests: list[str] = []
    typecheck_lints: list[str] = []
    full_tests: list[str] = []
    dev_servers: list[str] = []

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
            for sp in scan_subpackage_jsons(root):
                sub_deps.update(sp.get("dependencies") or {})
                sub_deps.update(sp.get("devDependencies") or {})
                if not sample_pkg_test and isinstance(sp.get("scripts"), dict) and "test" in sp["scripts"]:
                    sample_pkg_test = sp.get("name")

        all_deps = {**sub_deps, **deps}
        installs.append(f"{pm} install")
        if "vitest" in all_deps:
            single_tests.append("npx vitest run <path/to/file.test.ts>")
        elif "jest" in all_deps:
            single_tests.append("npx jest <path/to/file.test.ts>")
        elif sample_pkg_test and pm == "pnpm":
            single_tests.append(f"pnpm --filter {sample_pkg_test} test")

        if "test" in scripts:
            full_tests.append(f"{pm} test")
        elif is_monorepo and pm == "pnpm":
            full_tests.append("pnpm -r test")
        if "dev" in scripts:
            dev_servers.append(f"{run_p}dev")
        checks = [f"{run_p}{k}" for k in ("typecheck", "lint") if k in scripts]
        if checks:
            typecheck_lints.append(" && ".join(checks))

    has_py_manifest = (
        (root / "pyproject.toml").is_file()
        or bool(list(root.glob("requirements*.txt")))
        or (root / "setup.py").is_file()
        or (root / "setup.cfg").is_file()
    )
    has_py_tests = (root / "tests").is_dir() and bool(list((root / "tests").glob("test_*.py")))
    if has_py_manifest or has_py_tests:
        has_pytest, has_ruff = python_tooling_flags(root)
        py_exec = f"{venv_bin}/python" if venv_state == "ok" else "python3"
        pytest_exec = (
            f"{venv_bin}/pytest"
            if (venv_state == "ok" and (root / venv_bin / "pytest").exists())
            else "pytest"
        )
        ruff_exec = (
            f"{venv_bin}/ruff"
            if (venv_state == "ok" and (root / venv_bin / "ruff").exists())
            else "ruff"
        )
        pip_exec = (
            f"{venv_bin}/pip"
            if (venv_state == "ok" and (root / venv_bin / "pip").exists())
            else "pip"
        )

        if (root / "uv.lock").exists():
            installs.append("uv sync")
        elif (root / "requirements.txt").exists():
            installs.append(f"{pip_exec} install -r requirements.txt")
        elif has_py_manifest:
            installs.append(f"{pip_exec} install -e .")

        if has_pytest:
            single_tests.append(f"{pytest_exec} <tests/test_module.py> -q")
            full_tests.append(pytest_exec)
        else:
            single_tests.append(f"{py_exec} -m unittest <tests/test_module.py>")
            full_tests.append(f"{py_exec} -m unittest discover -s tests")

        typecheck_lints.append(f"{ruff_exec} check ." if has_ruff else f"{py_exec} -m compileall -q .")

    if (root / "go.mod").is_file():
        installs.append("go mod download")
        single_tests.append("go test ./<pkg>/... -run <TestName>")
        typecheck_lints.append("go vet ./...")
        full_tests.append("go test -race ./...")

    if (root / "Cargo.toml").is_file():
        installs.append("cargo fetch")
        single_tests.append("cargo test <test_name>")
        typecheck_lints.append("cargo check --all-targets")
        full_tests.append("cargo test")

    mk_map = dict(detect_make_or_just_targets(root))
    if mk_map:
        if not full_tests and "test" in mk_map:
            full_tests.append(mk_map["test"])
        if not single_tests:
            if "unit-test" in mk_map:
                single_tests.append(mk_map["unit-test"])
            elif "test" in mk_map:
                single_tests.append(mk_map["test"])
        if not typecheck_lints:
            mk_checks = [mk_map[k] for k in ("typecheck", "lint", "check") if k in mk_map]
            if mk_checks:
                typecheck_lints.append(" && ".join(mk_checks))
        if not dev_servers and "dev" in mk_map:
            dev_servers.append(mk_map["dev"])

    return {
        "install": " && ".join(installs) if installs else "# TODO(confirm): e.g. npm install / uv sync",
        "single_test": " ; ".join(single_tests) if single_tests else "# TODO(confirm): e.g. npx vitest run <file> / python3 -m unittest <file>",
        "typecheck_lint": " && ".join(typecheck_lints) if typecheck_lints else "# TODO(confirm): e.g. npm run typecheck && npm run lint",
        "full_test": " && ".join(full_tests) if full_tests else "# TODO(confirm): e.g. npm test / pytest / go test -race ./...",
        "dev_server": " ; ".join(dev_servers) if dev_servers else "# TODO(confirm): e.g. npm run dev",
    }


def list_top_dirs(root: Path) -> list[str]:
    dirs = [
        f"- `{p.name}/`: <!-- brief purpose -->"
        for p in sorted(root.iterdir())
        if p.is_dir() and p.name not in SCAN_IGNORE_DIRS and not p.name.startswith(".")
    ]
    return dirs[:10] or ["- `src/`: <!-- main source code -->"]


def build_agents_md(root: Path) -> str:
    venv_state, venv_bin, venv_detail = probe_venv_runtime(root)
    cmds = detect_commands(root, venv_state=venv_state, venv_bin=venv_bin)
    dir_lines = "\n".join(list_top_dirs(root))

    needed_dirs, _ = detect_subshell_path_gaps()
    path_entries = ([venv_bin] if venv_state == "ok" else []) + needed_dirs
    path_export = f'export PATH="{":".join(path_entries)}:$PATH"' if path_entries else ""
    path_line = f"- **Subshell PATH setup**: `{path_export}`\n" if path_export else ""

    venv_line = ""
    if venv_state == "ok":
        venv_line = f"- **Python virtualenv**: `{venv_bin}` active (use `{venv_bin}/python` / `{venv_bin}/pytest`).\n"
    elif venv_state == "blocked":
        venv_line = f"- **Sandbox venv guard**: {venv_detail}\n"

    legacy_found = [c for c in (".cursorrules", ".cursor/rules", "CLAUDE.md") if (root / c).exists()]
    legacy_line = (
        f"- **Migrated repo conventions**: Fold project-specific rules from `{', '.join(legacy_found)}` here.\n"
        if legacy_found
        else ""
    )

    return f"""# Project Agent Rules (`{root.name}`)

## 1. Repository Map
{dir_lines}

## 2. Environment & Fast Verification Commands
{path_line}{venv_line}- **Single-file / targeted test**: `{cmds["single_test"]}`
- **Typecheck & lint**: `{cmds["typecheck_lint"]}`
- **Full test suite**: `{cmds["full_test"]}`
- **Install / sync**: `{cmds["install"]}`
- **Dev server**: `{cmds["dev_server"]}`

## 3. Project-Specific Boundaries
{legacy_line}- <!-- Record ONLY repo-specific domain invariants here (e.g. migration locks, generated code dirs, schema contracts); global workflow protocols already live in agy-project-pilot. -->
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
            "> **活体契约同轮同步铁律（In-Place Sync）**：任何边界、算法或签名演进必须在正文章节（`§1..§N`）**原地覆写**并记录简短 Changelog，严禁只往文末追加；尚未实装的模块必须显式标注 **`[设计预留 / 待实装]`**；文档超过 `40 KB` 时运行 `doc_truth_scan.py --root . --sync-toc` 维护章节行号索引。\n"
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
    parser = argparse.ArgumentParser(description="Initialize lean project-specific AGENTS.md and optional suites")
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
