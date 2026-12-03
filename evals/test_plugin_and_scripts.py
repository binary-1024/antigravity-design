#!/usr/bin/env python3
"""Deterministic Static & Helper-Script Evaluation Suite for `agy-project-pilot`.

Evaluates two dimensions without burning LLM tokens:
  A. Static Plugin Quality (manifest schema, always-on rule budget, frontmatter, link integrity)
  B. Helper Script Accuracy & Coverage across 7 diverse repository archetypes
     (including realistic edge cases like pnpm Monorepos, stdlib unittest, and Makefiles
     to expose real optimization gaps in v0.0.1).

Usage:
  python3 evals/test_plugin_and_scripts.py
  python3 evals/test_plugin_and_scripts.py --json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = REPO_ROOT / "plugins" / "agy-project-pilot"
SKILL_DIR = PLUGIN_DIR / "skills" / "agy-project-pilot"
RECONCILER_SKILL_DIR = PLUGIN_DIR / "skills" / "doc-truth-reconciler"
PREFLIGHT_SCRIPT = SKILL_DIR / "scripts" / "preflight_check.py"
INIT_SCRIPT = SKILL_DIR / "scripts" / "init_agy_project.py"
DOC_SCAN_SCRIPT = RECONCILER_SKILL_DIR / "scripts" / "doc_truth_scan.py"

ALLOWED_PLUGIN_JSON_KEYS = {
    "name",
    "description",
    "logo",
    "suggestedPrompts",
    "displayName",
    "version",
    "author",
    "homepage",
    "repository",
    "disabled",
}


def run_py(script: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        timeout=10,
    )
    return proc.returncode, (proc.stdout + "\n" + proc.stderr).strip()


def run_all_checks() -> dict[str, Any]:
    results: list[dict[str, Any]] = []

    def record(check_id: str, category: str, passed: bool, detail: str) -> None:
        results.append(
            {
                "id": check_id,
                "category": category,
                "passed": passed,
                "detail": detail,
            }
        )

    # --- A1: plugin.json schema & version sync ---
    manifest = json.loads((PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
    unknown_keys = set(manifest.keys()) - ALLOWED_PLUGIN_JSON_KEYS
    repo_ver = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    logo_ok = bool(manifest.get("logo")) and (PLUGIN_DIR / manifest["logo"]).is_file()
    prompts = manifest.get("suggestedPrompts") or []
    a1_ok = (
        not unknown_keys
        and manifest.get("version") == repo_ver
        and logo_ok
        and 1 <= len(prompts) <= 3
    )
    record(
        "S01_plugin_manifest_schema",
        "static_quality",
        a1_ok,
        f"version={manifest.get('version')} (VERSION={repo_ver}), unknown_keys={sorted(unknown_keys)}, logo_exists={logo_ok}, prompts={len(prompts)}",
    )

    # --- A2: Always-on rules/AGENTS.md budget & no-frontmatter constraint ---
    rules_path = PLUGIN_DIR / "rules" / "AGENTS.md"
    rules_text = rules_path.read_text(encoding="utf-8")
    rules_bytes = len(rules_text.encode("utf-8"))
    has_frontmatter = rules_text.lstrip().startswith("---")
    a2_ok = (not has_frontmatter) and (rules_bytes <= 2500)
    record(
        "S02_always_on_rule_budget",
        "static_quality",
        a2_ok,
        f"bytes={rules_bytes} (target <=2500B, hard cap 24000B), has_frontmatter={has_frontmatter}",
    )

    # --- A3: SKILL.md frontmatter & relative link integrity across all plugin skills ---
    skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    all_skill_dirs = sorted((PLUGIN_DIR / "skills").glob("*"))
    fm_ok = len(all_skill_dirs) >= 2
    broken_links: list[str] = []
    for sdir in all_skill_dirs:
        if not sdir.is_dir():
            continue
        smd_path = sdir / "SKILL.md"
        if not smd_path.is_file():
            fm_ok = False
            continue
        smd_txt = smd_path.read_text(encoding="utf-8")
        fm_match = re.match(r"^---\n(.*?)\n---\n", smd_txt, re.DOTALL)
        if not (fm_match and f"name: {sdir.name}" in fm_match.group(1) and "description:" in fm_match.group(1)):
            fm_ok = False
        md_candidates = [smd_path]
        if (sdir / "references").is_dir():
            md_candidates.extend(sorted((sdir / "references").glob("*.md")))
        for md_file in md_candidates:
            txt = md_file.read_text(encoding="utf-8")
            for m in re.finditer(r"\]\((\.[^)#]+)\)", txt):
                rel_target = (md_file.parent / m.group(1)).resolve()
                if not rel_target.exists():
                    broken_links.append(f"{sdir.name}/{md_file.name} -> {m.group(1)}")
    record(
        "S03_skill_links_and_frontmatter",
        "static_quality",
        fm_ok and not broken_links,
        f"skills={len(all_skill_dirs)}, frontmatter_ok={fm_ok}, broken_links={broken_links}",
    )

    # --- B1: Node + pnpm + Vitest standard repo ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_node_") as tmp:
        p = Path(tmp)
        (p / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        (p / "package.json").write_text(
            json.dumps(
                {
                    "name": "demo-web",
                    "scripts": {"test": "vitest", "typecheck": "tsc --noEmit", "lint": "eslint ."},
                    "devDependencies": {"vitest": "^2.0.0"},
                }
            ),
            encoding="utf-8",
        )
        rc, out = run_py(INIT_SCRIPT, "--target", str(p), "--dry-run")
        ok = rc == 0 and "npx vitest run" in out and "pnpm typecheck && pnpm lint" in out
        record("H01_node_pnpm_vitest_detect", "script_coverage", ok, out.splitlines()[6] if ok else out[:180])

    # --- B2: Path safety warning on spaces & non-ASCII ---
    with tempfile.TemporaryDirectory(prefix="agy eval 中文_") as tmp:
        rc, out = run_py(PREFLIGHT_SCRIPT, "--root", tmp)
        ok = rc == 0 and "contains spaces" in out and "non-ASCII" in out
        record("H02_path_safety_detection", "script_coverage", ok, "Detected spaces + non-ASCII warnings" if ok else out[:180])

    # --- B3: Over-24KB AGENTS.md truncation warning ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_cap_") as tmp:
        p = Path(tmp)
        (p / "AGENTS.md").write_text("x" * 25_100, encoding="utf-8")
        rc, out = run_py(PREFLIGHT_SCRIPT, "--root", str(p))
        ok = rc == 0 and "OVER 24KB CAP" in out
        record("H03_rule_24kb_cap_guard", "script_coverage", ok, "Flagged >24KB AGENTS.md" if ok else out[:180])

    # --- B4: Legacy Cursor/Claude config discovery ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_legacy_") as tmp:
        p = Path(tmp)
        (p / ".cursorrules").write_text("always use strict types", encoding="utf-8")
        (p / "CLAUDE.md").write_text("# Claude rules", encoding="utf-8")
        rc, out = run_py(PREFLIGHT_SCRIPT, "--root", str(p))
        ok = rc == 0 and ".cursorrules" in out and "CLAUDE.md" in out
        record("H04_legacy_config_migration_hint", "script_coverage", ok, "Detected .cursorrules & CLAUDE.md" if ok else out[:180])

    # --- B5 (Edge-Case Probe): Monorepo (`pnpm-workspace.yaml` + subpackages) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_monorepo_") as tmp:
        p = Path(tmp)
        (p / "pnpm-workspace.yaml").write_text("packages:\n  - 'packages/*'\n", encoding="utf-8")
        (p / "package.json").write_text(json.dumps({"name": "mono-root", "private": True}), encoding="utf-8")
        sub = p / "packages" / "billing"
        sub.mkdir(parents=True)
        (sub / "package.json").write_text(
            json.dumps({"name": "@acme/billing", "scripts": {"test": "vitest"}, "devDependencies": {"vitest": "^2.0.0"}}),
            encoding="utf-8",
        )
        rc, out = run_py(PREFLIGHT_SCRIPT, "--root", str(p))
        ok = rc == 0 and ("vitest" in out.lower() or "pnpm --filter" in out.lower())
        record(
            "H05_monorepo_subpackage_probe",
            "script_coverage",
            ok,
            "Detected monorepo subpackage test runner" if ok else "GAP: Root package.json has no test/vitest; subpackages under pnpm-workspace.yaml were not scanned",
        )

    # --- B6 (Edge-Case Probe): Pure stdlib Python repo using `unittest` (no pytest configured) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_pystdlib_") as tmp:
        p = Path(tmp)
        (p / "pyproject.toml").write_text("[project]\nname = 'stdlib-svc'\nversion = '0.1.0'\n", encoding="utf-8")
        tests_dir = p / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_core.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): self.assertEqual(1, 1)\n", encoding="utf-8")
        rc, out = run_py(INIT_SCRIPT, "--target", str(p), "--dry-run")
        ok = rc == 0 and "-m unittest" in out
        record(
            "H06_python_unittest_vs_pytest_probe",
            "script_coverage",
            ok,
            "Correctly recommended python3 -m unittest" if ok else "GAP: Blindly recommended `pytest` & `ruff` even though pyproject.toml has neither and tests/ uses stdlib `unittest`",
        )

    # --- B7 (Edge-Case Probe): Makefile / Justfile project ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_makefile_") as tmp:
        p = Path(tmp)
        (p / "Makefile").write_text("test:\n\tgo test ./...\n\nlint:\n\tgolangci-lint run\n", encoding="utf-8")
        rc, out = run_py(PREFLIGHT_SCRIPT, "--root", str(p))
        ok = rc == 0 and "make test" in out.lower()
        record(
            "H07_makefile_target_probe",
            "script_coverage",
            ok,
            "Detected Makefile test/lint targets" if ok else "GAP: Makefile `test`/`lint` targets ignored when no top-level language manifest is present",
        )

    # --- S04: Consolidated runbook set, ONLY-when gating & host-skill harmony ---
    expected_refs = {
        "architecture-sync-and-delta-qa.md",
        "ui-and-visual-craft.md",
        "swarm-and-subagents-playbook.md",
        "project-memory-and-rules.md",
    }
    actual_refs = {p.name for p in (SKILL_DIR / "references").glob("*.md")}
    only_when_gates = len(re.findall(r"ONLY when", skill_md))
    ui_md = (SKILL_DIR / "references" / "ui-and-visual-craft.md").read_text(encoding="utf-8")
    swarm_md = (SKILL_DIR / "references" / "swarm-and-subagents-playbook.md").read_text(encoding="utf-8")
    host_harmony_ok = (
        ("var(--card)" in ui_md and "var(--foreground)" in ui_md)
        and ("mode-and-quota-guide.md" not in actual_refs)
        and ("obsolete `narrator`" in swarm_md)
    )
    s04_ok = (actual_refs == expected_refs) and (only_when_gates >= 4) and host_harmony_ok
    record(
        "S04_progressive_runbooks_and_gates",
        "static_quality",
        s04_ok,
        f"refs={len(actual_refs)}/{len(expected_refs)} (exact={actual_refs == expected_refs}), gates={only_when_gates}, host_harmony={host_harmony_ok}",
    )

    # --- H08: Non-login subshell PATH detection (`export PATH=...`) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_subshell_") as tmp:
        rc1, out1 = run_py(PREFLIGHT_SCRIPT, "--root", tmp)
        rc2, out2 = run_py(INIT_SCRIPT, "--target", tmp, "--dry-run")
        has_extra_bins = Path("/opt/homebrew/bin").is_dir() or (Path.home() / ".local" / "bin").is_dir()
        ok = rc1 == 0 and rc2 == 0 and ((not has_extra_bins) or ("export PATH=" in out1 and "export PATH=" in out2))
        record(
            "H08_subshell_path_auto_inject",
            "script_coverage",
            ok,
            "Detected & injected non-login subshell PATH export" if ok else out1[:180],
        )

    # --- H09: 5-Stage Design Suite + STATUS.md scaffolding (`--with-design-suite`) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_dsuite_") as tmp:
        p = Path(tmp)
        rc, _ = run_py(INIT_SCRIPT, "--target", str(p), "--with-design-suite")
        expected_ds = [
            p / "AGENTS.md",
            p / "docs" / "STATUS.md",
            p / "docs" / "design" / "README.md",
            p / "docs" / "design" / "01-feasibility-analysis.md",
            p / "docs" / "design" / "02-architecture-design.md",
            p / "docs" / "design" / "03-solution-design.md",
            p / "docs" / "design" / "04-detailed-dev-design.md",
            p / "docs" / "design" / "05-verification-design.md",
        ]
        ok = rc == 0 and all(fp.is_file() for fp in expected_ds)
        record(
            "H09_five_stage_design_suite_scaffold",
            "script_coverage",
            ok,
            f"Created {sum(fp.is_file() for fp in expected_ds)}/{len(expected_ds)} files (AGENTS.md + STATUS.md + 01..05)",
        )

    # --- S05: `doc-truth-reconciler` skill structure & JSON contract ---
    rec_md = (RECONCILER_SKILL_DIR / "SKILL.md").read_text(encoding="utf-8") if (RECONCILER_SKILL_DIR / "SKILL.md").is_file() else ""
    has_bilingual_triggers = ("账实核对" in rec_md) and ("reconcile stale docs" in rec_md) and ("设计预留 / 待实装" in rec_md)
    s05_ok = DOC_SCAN_SCRIPT.is_file() and has_bilingual_triggers
    record(
        "S05_doc_reconciler_skill_and_scanner",
        "static_quality",
        s05_ok,
        f"scanner_exists={DOC_SCAN_SCRIPT.is_file()}, bilingual_and_triage_rules={has_bilingual_triggers}",
    )

    def git_commit_all(repo: Path, msg: str) -> None:
        subprocess.run(["git", "add", "-A"], cwd=str(repo), check=True, capture_output=True)
        subprocess.run(["git", "commit", "-q", "-m", msg], cwd=str(repo), check=True, capture_output=True)

    def init_git_repo(repo: Path) -> None:
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=str(repo), check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "eval"], cwd=str(repo), check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "eval@local"], cwd=str(repo), check=True, capture_output=True)

    # --- H10 (Fixture A): Intra-file Append-Only blame skew (`blame_append_only_skew`) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_fixA_") as tmp:
        p = Path(tmp)
        init_git_repo(p)
        (p / "src").mkdir()
        (p / "docs" / "design").mkdir(parents=True)
        (p / "src" / "filter.py").write_text("def check_pkg(pkg: str) -> bool:\n    return True\n", encoding="utf-8")
        doc03 = p / "docs" / "design" / "03-solution-design.md"
        doc03.write_text(
            "# 03 Solution Design\n\n## 3. Core Filter\n命中非生产清单直接无条件放行。\n",
            encoding="utf-8",
        )
        git_commit_all(p, "c1: initial design and filter")
        for idx in range(2, 7):
            (p / "src" / "filter.py").write_text(
                f"def check_pkg(pkg: str) -> bool:\n    return pkg != 'step_{idx}'\n",
                encoding="utf-8",
            )
            git_commit_all(p, f"c{idx}: evolve filter logic")
        doc03.write_text(
            doc03.read_text(encoding="utf-8")
            + "\n## 8. Milestone Update\n必须先核验目标组件归属再判定是否排除。\n\n## 变更记录 (Changelog)\n- M16: 收紧清单校验规则。\n",
            encoding="utf-8",
        )
        git_commit_all(p, "c7: append milestone update only")
        rc, out = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        data = json.loads(out) if rc == 0 else {}
        skew_hits = [
            f for f in data.get("findings", [])
            if f["kind"] == "blame_append_only_skew" and "3. Core Filter" in f["section"] and not f["exempted"]
        ]
        ok = rc == 0 and len(skew_hits) == 1
        record(
            "H10_doc_scan_blame_append_only_skew",
            "script_coverage",
            ok,
            f"Pinpointed untouched early section: {skew_hits[0]['section']}" if ok else out[:200],
        )

    # --- H11 (Fixture B): Phantom symbol detection + rename candidates + zero stdlib false positives ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_fixB_") as tmp:
        p = Path(tmp)
        (p / "src").mkdir()
        (p / "docs").mkdir()
        (p / "src" / "coverage.py").write_text(
            "def compute_blocked_coverage(graph: dict) -> float:\n    return 1.0\n\n"
            "def compute_r2_blocked_coverage(graph: dict) -> float:\n    return 0.95\n",
            encoding="utf-8",
        )
        (p / "docs" / "02-architecture.md").write_text(
            "# Architecture\n\n## 3.13 Frontier\n"
            "调用 `compute_unblocked_frontier_symbols()` 计算覆盖率；异常时抛出 `ValueError` 或使用 `Path` / `TestCase`。\n",
            encoding="utf-8",
        )
        rc, out = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        data = json.loads(out) if rc == 0 else {}
        active = [f for f in data.get("findings", []) if not f["exempted"]]
        phantom_targets = [f["target"] for f in active if f["kind"] == "phantom_symbol"]
        matches = active[0].get("close_matches", []) if active else []
        ok = (
            rc == 0
            and phantom_targets == ["compute_unblocked_frontier_symbols"]
            and any("blocked_coverage" in m for m in matches)
        )
        record(
            "H11_doc_scan_phantom_symbol_and_close_match",
            "script_coverage",
            ok,
            f"targets={phantom_targets}, close_matches={matches}",
        )

    # --- H12 (Fixture C): Unimplemented module dead_path vs `[设计预留 / 待实装]` exemption ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_fixC_") as tmp:
        p = Path(tmp)
        (p / "src").mkdir()
        (p / "src" / "engine.py").write_text("def run() -> None:\n    pass\n", encoding="utf-8")
        (p / "docs").mkdir()
        doc_c = p / "docs" / "04-dev-design.md"
        doc_c.write_text("# Dev Design\n\n## 4. Persistence\n持久化层见 `src/console/workspace_store.py`。\n", encoding="utf-8")
        rc1, out1 = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        d1 = json.loads(out1) if rc1 == 0 else {}
        unbadged_caught = d1.get("summary", {}).get("active_findings") == 1 and d1["findings"][0]["kind"] == "dead_path"

        doc_c.write_text(
            "# Dev Design\n\n## 4. Persistence [设计预留 / 待实装]\n持久化层见 `src/console/workspace_store.py`。\n",
            encoding="utf-8",
        )
        rc2, out2 = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        d2 = json.loads(out2) if rc2 == 0 else {}
        badged_exempted = d2.get("summary", {}).get("active_findings") == 0 and d2.get("summary", {}).get("exempted_findings") == 1
        ok = unbadged_caught and badged_exempted
        record(
            "H12_doc_scan_dead_path_vs_planned_exemption",
            "script_coverage",
            ok,
            f"unbadged_active={d1.get('summary', {}).get('active_findings')}, badged_active={d2.get('summary', {}).get('active_findings')} (exempted={d2.get('summary', {}).get('exempted_findings')})",
        )

    # --- H13 (Fixture D): Stale L3 eval doc + deprecated term leak vs historical scope immunity ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_fixD_") as tmp:
        p = Path(tmp)
        init_git_repo(p)
        (p / "src").mkdir()
        (p / "docs").mkdir()
        (p / "src" / "agent.py").write_text("def search() -> str:\n    return 'rg'\n", encoding="utf-8")
        eval_doc = p / "docs" / "11-methodology-evaluation.md"
        eval_doc.write_text(
            "# Methodology Evaluation\n\n## 2. 现存瓶颈\n当前仍依赖 tree-sitter 构建静态调用图。\n\n"
            "## 变更记录 (Changelog)\n- M5: 彻底移除 tree-sitter 方案。\n",
            encoding="utf-8",
        )
        git_commit_all(p, "c1: baseline eval doc and agent")
        for idx in range(2, 8):
            (p / "src" / "agent.py").write_text(f"def search() -> str:\n    return 'rg_v{idx}'\n", encoding="utf-8")
            git_commit_all(p, f"c{idx}: improve smart rg")
        rc, out = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--deprecated-terms", "tree-sitter", "--json")
        data = json.loads(out) if rc == 0 else {}
        findings = data.get("findings", [])
        stale_hits = [f for f in findings if f["kind"] == "stale_l3_doc" and not f["exempted"]]
        active_dep = [f for f in findings if f["kind"] == "deprecated_term_leak" and not f["exempted"]]
        exempt_dep = [f for f in findings if f["kind"] == "deprecated_term_leak" and f["exempted"]]
        ok = (
            rc == 0
            and len(stale_hits) == 1
            and len(active_dep) == 1
            and "现存瓶颈" in active_dep[0]["section"]
            and len(exempt_dep) == 1
            and "Changelog" in exempt_dep[0]["section"]
        )
        record(
            "H13_doc_scan_stale_l3_and_deprecated_term_scope",
            "script_coverage",
            ok,
            f"stale_l3={len(stale_hits)}, active_dep={len(active_dep)} (§{active_dep[0]['section'] if active_dep else '?'}), exempt_dep={len(exempt_dep)}",
        )

    # --- S06: v0.3.0 Second-order 4-question gate, sandbox EPERM zero-retry & >40KB TOC rules ---
    arch_md = (SKILL_DIR / "references" / "architecture-sync-and-delta-qa.md").read_text(encoding="utf-8")
    has_4q = all(
        kw in arch_md
        for kw in ("计量与熔断耦合", "终态轮询死循环", "标识清洗碰撞", "Fail-Closed")
    )
    has_eperm_and_toc_in_core = (
        ("Operation not permitted" in rules_text)
        and ("0 retries" in rules_text)
        and (">40KB" in rules_text)
    )
    record(
        "S06_second_order_and_sandbox_eperm_invariants",
        "static_quality",
        has_4q and has_eperm_and_toc_in_core,
        f"four_questions={has_4q}, core_eperm_and_toc_hooks={has_eperm_and_toc_in_core}",
    )

    # --- H14: Sandbox .venv EPERM / exit=127 & PermissionError live probe ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_eperm_") as tmp:
        p = Path(tmp)
        (p / "pyproject.toml").write_text("[project]\nname = 'sandbox-svc'\nversion = '0.1.0'\n", encoding="utf-8")
        vbin = p / ".venv" / "bin"
        vbin.mkdir(parents=True)
        vpy = vbin / "python"
        # Simulate zsh exit=127 Operation not permitted wrapper first
        vpy.write_text("#!/bin/sh\necho 'zsh:1: operation not permitted: .venv/bin/python' >&2\nexit 127\n", encoding="utf-8")
        vpy.chmod(0o755)
        rc_p1, out_p1 = run_py(PREFLIGHT_SCRIPT, "--root", str(p))
        rc_i1, out_i1 = run_py(INIT_SCRIPT, "--target", str(p), "--dry-run")
        # Also test non-executable PermissionError (mode 0644)
        vpy.chmod(0o644)
        rc_p2, out_p2 = run_py(PREFLIGHT_SCRIPT, "--root", str(p))
        ok = (
            rc_p1 == 0
            and rc_i1 == 0
            and rc_p2 == 0
            and "Sandbox EPERM Blocked" in out_p1
            and "Sandbox venv guard" in out_i1
            and "Blocked" in out_p2
        )
        record(
            "H14_venv_eperm_and_broken_exec_probe",
            "script_coverage",
            ok,
            "Detected both zsh exit=127 Operation not permitted & OS PermissionError in .venv" if ok else (out_p1 + "\n" + out_p2)[:220],
        )

    # --- H15: >40KB living design doc Section Line Map detection, --sync-toc & drift guard ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_bigdoc_") as tmp:
        p = Path(tmp)
        (p / "docs" / "design").mkdir(parents=True)
        big_doc = p / "docs" / "design" / "03-solution-design.md"
        sec_blocks = ["# 03 核心方案设计\n"]
        for s_idx in range(1, 9):
            filler = "\n".join([f"第 {s_idx} 节详细架构说明行 {ln}: 保持契约一致性与边界隔离。" * 2 for ln in range(1, 55)])
            sec_blocks.append(f"## {s_idx}. 子系统模块 {s_idx}\n{filler}\n")
        big_doc.write_text("\n".join(sec_blocks), encoding="utf-8")
        assert big_doc.stat().st_size >= 42_000

        # 1) Missing TOC detected
        rc1, out1 = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        d1 = json.loads(out1) if rc1 == 0 else {}
        missing_caught = any(f["kind"] == "missing_large_doc_toc" for f in d1.get("findings", []))

        # 2) --sync-toc generates 0-error TOC and clears findings; second run is idempotent
        rc2, out2 = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--sync-toc", "--json")
        d2 = json.loads(out2) if rc2 == 0 else {}
        synced_ok = d2.get("summary", {}).get("active_findings") == 0 and d2.get("summary", {}).get("synced_toc_count") == 1
        rc2b, out2b = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--sync-toc", "--json")
        d2b = json.loads(out2b) if rc2b == 0 else {}
        idempotent_ok = d2b.get("summary", {}).get("synced_toc_count") == 0

        # 3) Injecting 15 lines in §1 without refreshing TOC triggers stale_large_doc_toc
        mutated = big_doc.read_text(encoding="utf-8").replace(
            "## 1. 子系统模块 1\n",
            "## 1. 子系统模块 1\n" + ("新增演进说明行。\n" * 15),
            1,
        )
        big_doc.write_text(mutated, encoding="utf-8")
        rc3, out3 = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        d3 = json.loads(out3) if rc3 == 0 else {}
        drift_caught = any(f["kind"] == "stale_large_doc_toc" for f in d3.get("findings", []))

        ok = missing_caught and synced_ok and idempotent_ok and drift_caught
        record(
            "H15_large_doc_toc_detect_sync_and_drift_guard",
            "script_coverage",
            ok,
            f"size={big_doc.stat().st_size // 1024}KB, missing={missing_caught}, synced={synced_ok}, idempotent={idempotent_ok}, drift={drift_caught}",
        )

    # --- H16: Polyglot full-stack + active .venv/bin + zero global-rule duplication + --with-spec-dir ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_polyglot_") as tmp:
        p = Path(tmp)
        (p / "package.json").write_text(
            json.dumps({"name": "fullstack-app", "devDependencies": {"vitest": "^2.0.0"}, "scripts": {"lint": "eslint ."}}),
            encoding="utf-8",
        )
        (p / "pyproject.toml").write_text("[project]\nname = 'backend'\ndependencies = ['pytest', 'ruff']\n", encoding="utf-8")
        vbin = p / ".venv" / "bin"
        vbin.mkdir(parents=True)
        vpy = vbin / "python"
        vpy.write_text("#!/bin/sh\necho 'Python 3.12.0'\n", encoding="utf-8")
        vpy.chmod(0o755)
        vpytest = vbin / "pytest"
        vpytest.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        vpytest.chmod(0o755)

        rc_i, out_i = run_py(INIT_SCRIPT, "--target", str(p), "--with-spec-dir", "api-v2")
        agents_txt = (p / "AGENTS.md").read_text(encoding="utf-8") if (p / "AGENTS.md").is_file() else ""
        facts_ok = (p / "docs" / "spec-api-v2" / "02-notes" / "facts.md").is_file()
        both_stacks_kept = ("npx vitest run" in agents_txt) and (".venv/bin/pytest" in agents_txt)
        venv_on_path = 'export PATH=".venv/bin' in agents_txt
        no_global_dup = ("Respond in concise, structured Chinese" not in agents_txt) and (len(agents_txt.encode("utf-8")) <= 1800)
        ok = rc_i == 0 and facts_ok and both_stacks_kept and venv_on_path and no_global_dup
        record(
            "H16_polyglot_venv_and_zero_duplication_init",
            "script_coverage",
            ok,
            f"both_stacks={both_stacks_kept}, venv_path={venv_on_path}, no_global_dup={no_global_dup}, spec_dir={facts_ok}",
        )

    # --- H17: Neuro-symbolic scanner boundaries (AST anti-self-blinding, shell fences, in-place changelog immunity, L2 design nouns) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_neurosym_") as tmp:
        p = Path(tmp)
        init_git_repo(p)
        (p / "scripts").mkdir()
        (p / "tests").mkdir()
        (p / "docs" / "design").mkdir(parents=True)
        (p / "scripts" / "runner.py").write_text(
            "import argparse\nparser = argparse.ArgumentParser()\nparser.add_argument('--strict-check')\n",
            encoding="utf-8",
        )
        # Negative test string MUST NOT blind the scanner to `legacy_phantom_symbol_xyz()`
        (p / "tests" / "test_doc_sync.py").write_text(
            "def test_ban():\n    banned = 'legacy_phantom_symbol_xyz'\n    assert banned\n",
            encoding="utf-8",
        )
        design_doc = p / "docs" / "design" / "audit-service.md"
        design_doc.write_text(
            "# Audit Service Design\n\n## 1. Stable Overview\n保持稳定不变的总览说明。\n\n"
            "## 2. Execution Flow\n调用 `legacy_phantom_symbol_xyz()` 执行检查：\n"
            "```bash\npython3 scripts/runner.py --nonexistent-flag\npython3 scripts/missing_helper.py\n```\n\n"
            "## 变更记录 (Changelog)\n- c1: init\n",
            encoding="utf-8",
        )
        git_commit_all(p, "c1: initial")
        for idx in range(2, 7):
            (p / "scripts" / "runner.py").write_text(
                f"import argparse\n# rev {idx}\nparser = argparse.ArgumentParser()\nparser.add_argument('--strict-check')\n",
                encoding="utf-8",
            )
            git_commit_all(p, f"c{idx}: code update")
        # Proper in-place update of §2 + Changelog (while §1 stays untouched): MUST NOT trigger blame_append_only_skew!
        design_doc.write_text(
            design_doc.read_text(encoding="utf-8")
            .replace("调用 `legacy_phantom_symbol_xyz()` 执行检查：", "更新正文并保留待测调用 `legacy_phantom_symbol_xyz()`：")
            .replace("- c1: init\n", "- c1: init\n- c7: in-place update §2\n"),
            encoding="utf-8",
        )
        git_commit_all(p, "c7: proper in-place body + changelog update")

        rc_ns, out_ns = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        d_ns = json.loads(out_ns) if rc_ns == 0 else {}
        ns_findings = d_ns.get("findings", [])
        targets = {(f["kind"], f["target"]) for f in ns_findings if not f["exempted"]}
        anti_blind_ok = ("phantom_symbol", "legacy_phantom_symbol_xyz") in targets
        shell_fence_ok = ("phantom_symbol", "--nonexistent-flag") in targets and ("dead_path", "scripts/missing_helper.py") in targets
        no_false_skew = not any(f["kind"] == "blame_append_only_skew" for f in ns_findings)
        l2_classified_ok = "docs/design/audit-service.md" in d_ns.get("docs_by_layer", {}).get("L2_design", [])
        ok = rc_ns == 0 and anti_blind_ok and shell_fence_ok and no_false_skew and l2_classified_ok
        record(
            "H17_neuro_symbolic_scanner_boundaries",
            "script_coverage",
            ok,
            f"anti_blind={anti_blind_ok}, shell_fence={shell_fence_ok}, no_false_skew={no_false_skew}, l2_noun={l2_classified_ok}",
        )

    # --- S07: Self-dogfooding gate on `antigravity-design` repository itself ---
    rc_self, out_self = run_py(DOC_SCAN_SCRIPT, "--root", str(REPO_ROOT), "--json")
    d_self = json.loads(out_self) if rc_self == 0 else {}
    self_summ = d_self.get("summary", {})
    self_ok = rc_self == 0 and self_summ.get("hard_errors") == 0 and self_summ.get("active_findings") == 0
    self_leaks = [f"{f['kind']}:{f['doc_path']}:{f['line']}->{f['target']}" for f in d_self.get("findings", []) if not f["exempted"]]
    record(
        "S07_repo_self_dogfood_doc_truth_clean",
        "static_quality",
        self_ok,
        f"hard_errors={self_summ.get('hard_errors')}, advisories={self_summ.get('advisories')}" if self_ok else f"LEAKS={self_leaks[:5]}",
    )

    passed_count = sum(1 for r in results if r["passed"])
    return {
        "total": len(results),
        "passed": passed_count,
        "score_pct": round(passed_count * 100.0 / len(results), 1),
        "checks": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run deterministic static & script checks")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    summary = run_all_checks()
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"=== Static & Helper-Script Benchmark: {summary['passed']}/{summary['total']} ({summary['score_pct']}%) ===")
        for item in summary["checks"]:
            mark = "PASS" if item["passed"] else "FAIL"
            print(f"  [{mark}] {item['id']} ({item['category']}): {item['detail']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
