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
PREFLIGHT_SCRIPT = SKILL_DIR / "scripts" / "preflight_check.py"
INIT_SCRIPT = SKILL_DIR / "scripts" / "init_agy_project.py"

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

    # --- A3: SKILL.md frontmatter & relative link integrity ---
    skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    fm_match = re.match(r"^---\n(.*?)\n---\n", skill_md, re.DOTALL)
    fm_ok = bool(fm_match and "name: agy-project-pilot" in fm_match.group(1) and "description:" in fm_match.group(1))
    broken_links: list[str] = []
    for md_file in [SKILL_DIR / "SKILL.md", *sorted((SKILL_DIR / "references").glob("*.md"))]:
        txt = md_file.read_text(encoding="utf-8")
        for m in re.finditer(r"\]\((\.[^)#]+)\)", txt):
            rel_target = (md_file.parent / m.group(1)).resolve()
            if not rel_target.exists():
                broken_links.append(f"{md_file.name} -> {m.group(1)}")
    record(
        "S03_skill_links_and_frontmatter",
        "static_quality",
        fm_ok and not broken_links,
        f"frontmatter_ok={fm_ok}, broken_links={broken_links}",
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

    # --- S04: Progressive-disclosure runbook completeness & ONLY-when gating ---
    expected_refs = {
        "architecture-sync-and-delta-qa.md",
        "ui-and-visual-craft.md",
        "swarm-and-subagents-playbook.md",
        "project-memory-and-rules.md",
        "mode-and-quota-guide.md",
    }
    actual_refs = {p.name for p in (SKILL_DIR / "references").glob("*.md")}
    only_when_gates = len(re.findall(r"ONLY when", skill_md))
    s04_ok = expected_refs.issubset(actual_refs) and only_when_gates >= 5
    record(
        "S04_progressive_runbooks_and_gates",
        "static_quality",
        s04_ok,
        f"refs={len(actual_refs)}/{len(expected_refs)}, only_when_gates={only_when_gates}",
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
