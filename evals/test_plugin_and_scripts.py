#!/usr/bin/env python3
"""Deterministic Static, Helper-Script & Zero-False-Positive Evaluation Suite for `agy-project-pilot` + `agy-agent-guard`.

Evaluates three deterministic dimensions without burning LLM tokens:
  A. Static Plugin & Portable Distribution Quality across both plugins and all 5 plugin skills (+ 1 workspace ops skill)
  B. Helper Script Recall across polyglot bootstrap, living-doc, code-health, data-contract, slicer, daily telemetry, and blind-benchmark archetypes
  C. Precision / Zero-False-Positive Counter-Controls & Transcript Telemetry Accuracy

Usage:
  python3 evals/test_plugin_and_scripts.py
  python3 evals/test_plugin_and_scripts.py --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = REPO_ROOT / "plugins" / "agy-project-pilot"
AGENT_GUARD_PLUGIN_DIR = REPO_ROOT / "plugins" / "agy-agent-guard"
PORTABLE_SKILLS_DIR = REPO_ROOT / "skills"

SKILL_DIR = PLUGIN_DIR / "skills" / "repo-bootstrap-and-design"
SYSTEMIC_DESIGN_SKILL_DIR = PLUGIN_DIR / "skills" / "systemic-design-and-remediation"
CODE_AUDIT_SKILL_DIR = PLUGIN_DIR / "skills" / "code-health-auditor"
RECONCILER_SKILL_DIR = PLUGIN_DIR / "skills" / "doc-truth-reconciler"
DATA_BENCH_SKILL_DIR = AGENT_GUARD_PLUGIN_DIR / "skills" / "agent-data-and-bench-guard"

PREFLIGHT_SCRIPT = SKILL_DIR / "scripts" / "preflight_check.py"
INIT_SCRIPT = SKILL_DIR / "scripts" / "init_agy_project.py"
CODE_HEALTH_SCAN_SCRIPT = CODE_AUDIT_SKILL_DIR / "scripts" / "code_health_scan.py"
DOC_SCAN_SCRIPT = RECONCILER_SKILL_DIR / "scripts" / "doc_truth_scan.py"
DATA_BENCH_SCAN_SCRIPT = DATA_BENCH_SKILL_DIR / "scripts" / "agent_data_bench_scan.py"
BUILD_PORTABLE_SCRIPT = REPO_ROOT / "scripts" / "build-portable-skills.py"
DAILY_RETRO_SKILL_DIR = REPO_ROOT / "ops" / "skills" / "agent-daily-retrospective"
DAILY_TELEMETRY_SCRIPT = DAILY_RETRO_SKILL_DIR / "scripts" / "daily_agent_telemetry.py"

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
    "keywords",
    "license",
    "category",
    "disabled",
}


def run_py(script: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        timeout=20,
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

    # --- A1: Dual-plugin manifests (`agy-project-pilot` & `agy-agent-guard`) schema & version sync ---
    manifest = json.loads((PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
    guard_manifest = json.loads((AGENT_GUARD_PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
    unknown_keys = (set(manifest.keys()) | set(guard_manifest.keys())) - ALLOWED_PLUGIN_JSON_KEYS
    repo_ver = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    logo_ok = (
        bool(manifest.get("logo"))
        and (PLUGIN_DIR / manifest["logo"]).is_file()
        and bool(guard_manifest.get("logo"))
        and (AGENT_GUARD_PLUGIN_DIR / guard_manifest["logo"]).is_file()
    )
    prompts = manifest.get("suggestedPrompts") or []
    guard_prompts = guard_manifest.get("suggestedPrompts") or []
    guard_zero_rules = not (AGENT_GUARD_PLUGIN_DIR / "rules").exists()
    changelog_path = REPO_ROOT / "CHANGELOG.md"
    changelog_txt = changelog_path.read_text(encoding="utf-8") if changelog_path.is_file() else ""
    changelog_ok = bool(re.search(rf"^## \[v?{re.escape(repo_ver)}\]", changelog_txt, re.MULTILINE))
    a1_ok = (
        not unknown_keys
        and manifest.get("version") == repo_ver
        and guard_manifest.get("version") == repo_ver
        and logo_ok
        and len(prompts) == 3
        and len(guard_prompts) == 3
        and guard_zero_rules
        and changelog_ok
    )
    record(
        "S01_plugin_manifest_schema",
        "static_quality",
        a1_ok,
        (
            f"pilot_ver={manifest.get('version')}, guard_ver={guard_manifest.get('version')} (VERSION={repo_ver}, changelog={changelog_ok}), "
            f"unknown_keys={sorted(unknown_keys)}, logos={logo_ok}, prompts={len(prompts)}+{len(guard_prompts)}, guard_zero_rules={guard_zero_rules}"
        ),
    )

    # --- A2: Always-on rules/AGENTS.md budget, no-frontmatter & decoupled skill routing ---
    rules_path = PLUGIN_DIR / "rules" / "AGENTS.md"
    rules_text = rules_path.read_text(encoding="utf-8")
    rules_bytes = len(rules_text.encode("utf-8"))
    has_frontmatter = rules_text.lstrip().startswith("---")
    decoupled_skill_list = not any(
        s in rules_text
        for s in (
            "doc-truth-reconciler",
            "agent-data-and-bench-guard",
            "code-health-auditor",
            "systemic-design-and-remediation",
        )
    )
    a2_ok = (not has_frontmatter) and (rules_bytes <= 2500) and decoupled_skill_list
    record(
        "S02_always_on_rule_budget",
        "static_quality",
        a2_ok,
        f"bytes={rules_bytes} (target <=2500B, hard cap 24000B), has_frontmatter={has_frontmatter}, decoupled_skill_list={decoupled_skill_list}",
    )

    # --- A3: SKILL.md frontmatter & relative link integrity across all 5 skills in both plugins ---
    skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    expected_pilot_skills = {
        "repo-bootstrap-and-design",
        "systemic-design-and-remediation",
        "code-health-auditor",
        "doc-truth-reconciler",
    }
    expected_guard_skills = {"agent-data-and-bench-guard"}
    pilot_skill_dirs = sorted(d for d in (PLUGIN_DIR / "skills").glob("*") if d.is_dir())
    guard_skill_dirs = sorted(d for d in (AGENT_GUARD_PLUGIN_DIR / "skills").glob("*") if d.is_dir())
    all_skill_dirs = [*pilot_skill_dirs, *guard_skill_dirs]
    actual_skill_names = {d.name for d in all_skill_dirs}
    fm_ok = (
        {d.name for d in pilot_skill_dirs} == expected_pilot_skills
        and {d.name for d in guard_skill_dirs} == expected_guard_skills
    )
    broken_links: list[str] = []
    for sdir in all_skill_dirs:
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
            for m in re.finditer(r"\]\(([^)\s]+)\)", txt):
                raw_link = m.group(1).split("#", 1)[0]
                if not raw_link or raw_link.startswith(("http://", "https://", "mailto:", "file://", "conversation://")):
                    continue
                rel_target = (md_file.parent / raw_link).resolve()
                if not rel_target.exists():
                    broken_links.append(f"{sdir.name}/{md_file.name} -> {raw_link}")
    record(
        "S03_skill_links_and_frontmatter",
        "static_quality",
        fm_ok and not broken_links,
        f"skills={sorted(actual_skill_names)}, frontmatter_ok={fm_ok}, broken_links={broken_links}",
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
    all_skills_trigger_gated = all(
        ("ONLY when" in (sdir / "SKILL.md").read_text(encoding="utf-8"))
        and ("Do NOT activate" in (sdir / "SKILL.md").read_text(encoding="utf-8"))
        for sdir in (
            SKILL_DIR,
            SYSTEMIC_DESIGN_SKILL_DIR,
            CODE_AUDIT_SKILL_DIR,
            RECONCILER_SKILL_DIR,
            DATA_BENCH_SKILL_DIR,
        )
    )
    ui_md = (SKILL_DIR / "references" / "ui-and-visual-craft.md").read_text(encoding="utf-8")
    swarm_md = (SKILL_DIR / "references" / "swarm-and-subagents-playbook.md").read_text(encoding="utf-8")
    host_harmony_ok = (
        ("var(--card)" in ui_md and "var(--foreground)" in ui_md)
        and ("mode-and-quota-guide.md" not in actual_refs)
        and ("obsolete `narrator`" in swarm_md)
        and all_skills_trigger_gated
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
        rc1_gate, _ = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--errors-only")
        d1 = json.loads(out1) if rc1 == 0 else {}
        unbadged_caught = rc1_gate == 1 and d1.get("summary", {}).get("active_findings") == 1 and d1["findings"][0]["kind"] == "dead_path"

        doc_c.write_text(
            "# Dev Design\n\n## 4. Persistence [设计预留 / 待实装]\n持久化层见 `src/console/workspace_store.py`。\n",
            encoding="utf-8",
        )
        rc2, out2 = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        rc2_gate, _ = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--errors-only")
        d2 = json.loads(out2) if rc2 == 0 else {}
        badged_exempted = rc2_gate == 0 and d2.get("summary", {}).get("active_findings") == 0 and d2.get("summary", {}).get("exempted_findings") == 1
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

    # --- S08: `agent-data-and-bench-guard` skill structure & repo self-dogfood clean ---
    db_md = (DATA_BENCH_SKILL_DIR / "SKILL.md").read_text(encoding="utf-8") if (DATA_BENCH_SKILL_DIR / "SKILL.md").is_file() else ""
    has_db_laws = all(
        kw in db_md
        for kw in ("Dual-Layer Data Contract", "width=4096", "omitted", "max(3, k + 1)", "realpath", "盲测", "agy-agent-guard")
    )
    rc_dbs, out_dbs = run_py(DATA_BENCH_SCAN_SCRIPT, "--root", str(REPO_ROOT), "--json")
    d_dbs = json.loads(out_dbs) if rc_dbs == 0 else {}
    dbs_summ = d_dbs.get("summary", {})
    s08_ok = (
        DATA_BENCH_SCAN_SCRIPT.is_file()
        and has_db_laws
        and rc_dbs == 0
        and dbs_summ.get("hard_errors") == 0
        and dbs_summ.get("advisories") == 0
    )
    record(
        "S08_data_and_bench_guard_skill_and_self_dogfood",
        "static_quality",
        s08_ok,
        f"scanner_exists={DATA_BENCH_SCAN_SCRIPT.is_file()}, laws_and_routing={has_db_laws}, self_errors={dbs_summ.get('hard_errors')}, self_advisories={dbs_summ.get('advisories')}",
    )

    # --- H18: Laws 1, 2, 3 & 4 full contract error + bloat/entropy coverage (including even-count inner fence collision) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_datacontract_") as tmp:
        p = Path(tmp)
        (p / "cases").mkdir()
        (p / "artifacts").mkdir()
        (p / "artifacts" / "real.log").write_text("ok\n", encoding="utf-8")
        bad_sha = "0" * 64
        (p / "cases.jsonl").write_text(
            json.dumps(
                {
                    "case_id": "C-01",
                    "severity": "high",
                    "score": 10,
                    "raw_log": {"path": "artifacts/real.log", "sha256": bad_sha},
                }
            )
            + "\n"
            + json.dumps({"case_id": "C-02", "severity": "low", "score": "ten"})
            + "\n"
            + "{bad_json_row\n",
            encoding="utf-8",
        )
        # C-01.md: drift, bare bool, colon trap, #368 comment-truncation trap, octal trap, backslash wrap,
        # AND outer 3-backtick `markdown` block containing inner 3-backtick `json` block + trailing `python` block
        # (even total fence count that used to slip past EOF parity!)
        hexdump_lines = "\n".join(
            f"{row * 16:08x}: 7f45 4c46 0201 0100 0000 0000 0000 0000" for row in range(12)
        )
        (p / "cases" / "C-01.md").write_text(
            "---\n"
            "case_id: C-01\n"
            "severity: low\n"
            "auto_verify: on\n"
            "title: Fix CWE-79: XSS\n"
            "summary: crash in frame #368\n"
            "cwe_code: 0079\n"
            "version: 1.10\n"
            "long_symbol: foo_bar_baz_\\\n"
            "---\n\n"
            "# Case C-01\n"
            + ("X" * 2100)
            + "\n"
            "```markdown\n"
            "payload before inner block\n"
            "```json\n"
            '{"a": 1}\n'
            "```\n"
            "escaped payload\n"
            "```\n\n"
            "```python\n"
            "x = 1\n"
            "```\n\n"
            + hexdump_lines
            + "\n"
            + ("padding line for >36KB budget check\n" * 1050),
            encoding="utf-8",
        )
        long_fm = "\n".join(["---", "case_id: C-02", *[f"field_{i}: {i}" for i in range(82)], "---", "```c\nunclosed\n"])
        (p / "cases" / "C-02.md").write_text(long_fm, encoding="utf-8")
        (p / "cases" / "C-03.md").write_text("---\ncase_id: C-03\nno_closing_delimiter: true\n", encoding="utf-8")
        (p / "cases" / "legacy_dump.md").write_text(
            "# Legacy Report\n- code_level_verify: on\n" + ("raw dump line\n" * 8000),
            encoding="utf-8",
        )
        (p / "bloat_ledger.json").write_text(
            json.dumps({"trace": ("line1\\nline2\\nline3\\n" * 3000)}),
            encoding="utf-8",
        )

        rc_dc, out_dc = run_py(DATA_BENCH_SCAN_SCRIPT, "--root", str(p), "--json")
        rc_dc_gate, _ = run_py(DATA_BENCH_SCAN_SCRIPT, "--root", str(p), "--errors-only")
        d_dc = json.loads(out_dc) if rc_dc == 0 else {}
        all_dc_kinds = {f["kind"] for f in d_dc.get("findings", [])}
        dc_err_kinds = {f["kind"] for f in d_dc.get("findings", []) if f["tier"] == "error"}
        expected_dc_errors = {
            "malformed_jsonl_row",
            "jsonl_schema_type_drift",
            "jsonl_frontmatter_drift",
            "broken_artifact_pointer",
            "yaml_unquoted_bool_trap",
            "yaml_unquoted_colon_trap",
            "yaml_unquoted_scalar_trap",
            "yaml_backslash_wrap",
            "markdown_inner_fence_collision",
            "unclosed_markdown_fence",
            "oversized_frontmatter",
            "unclosed_frontmatter",
        }
        expected_dc_adv = {
            "oversized_case_markdown",
            "markdown_extreme_line_length",
            "high_entropy_ascii_blob",
            "unstructured_large_md_case_dump",
            "json_multiline_escape_bloat",
        }
        ok = rc_dc == 0 and rc_dc_gate == 1 and expected_dc_errors.issubset(dc_err_kinds) and expected_dc_adv.issubset(all_dc_kinds)
        record(
            "H18_data_contract_frontmatter_yaml_and_fence_guard",
            "script_coverage",
            ok,
            f"errors={len(dc_err_kinds)}/{len(expected_dc_errors)}, advisories_ok={expected_dc_adv.issubset(all_dc_kinds)}",
        )

    # --- H19: Laws 2, 3, 3b, 4, 5 & 6 AST/Shell slicer, fence, yaml.dump, redaction & rmtree guards ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_slicer_") as tmp:
        p = Path(tmp)
        (p / "src").mkdir()
        (p / "scripts").mkdir()
        (p / "src" / "host.py").write_text(
            "import difflib, re, shutil, yaml\n\n"
            "BAD_ISSUE_RE = re.compile(r'#(\\d+)\\b')\n\n"
            "def export_meta(obj: dict) -> str:\n"
            "    return yaml.safe_dump(obj)\n\n"
            "def cap_diff(files: dict[str, tuple[str, str]], max_files: int = 5) -> list[str]:\n"
            "    out = []\n"
            "    for k in sorted(files)[:max_files]:\n"
            "        a, b = files[k]\n"
            "        out.extend(difflib.unified_diff(a.splitlines(), b.splitlines()))\n"
            "    return out\n\n"
            "def slice_lines_only(stderr: str) -> str:\n"
            "    truncated_out = stderr.splitlines()[:50]\n"
            "    return '\\n'.join(truncated_out)\n\n"
            "def handle_slice(rel_path: str, s_line: int, e_line: int, raw_patch: str, resp: bytes) -> str:\n"
            "    body = read_code_slice(rel_path, start_line=s_line, end_line=e_line)\n"
            "    md_block = f'```diff\\n{raw_patch}\\n```'\n"
            "    text_resp = resp.decode('utf-8', errors='replace')\n"
            "    return wrap_untrusted_repo_text(body + md_block + text_resp, start_line=s_line, end_line=e_line)\n\n"
            "def wipe_workspace(target_dir):\n"
            "    shutil.rmtree(target_dir.resolve())\n",
            encoding="utf-8",
        )
        (p / "scripts" / "clean.sh").write_text(
            "#!/usr/bin/env bash\nrm -rf \"$TARGET_DIR/\"\n",
            encoding="utf-8",
        )
        rc_sl, out_sl = run_py(DATA_BENCH_SCAN_SCRIPT, "--root", str(p), "--json")
        d_sl = json.loads(out_sl) if rc_sl == 0 else {}
        sl_kinds = {f["kind"] for f in d_sl.get("findings", [])}
        rmtree_hits = [f for f in d_sl.get("findings", []) if f["kind"] == "rmtree_dereferenced_symlink_target"]
        expected_sl = {
            "yaml_dump_missing_width",
            "lexicographical_diff_truncation",
            "envelope_line_range_desync",
            "head_slice_without_omission_marker",
            "static_code_fence_interpolation",
            "raw_decode_without_binary_guard",
            "unsafe_issue_hash_redaction_regex",
            "rmtree_dereferenced_symlink_target",
        }
        ok = rc_sl == 0 and expected_sl.issubset(sl_kinds) and len(rmtree_hits) == 2
        record(
            "H19_slicer_envelope_desync_and_head_truncation_guard",
            "script_coverage",
            ok,
            f"caught_kinds={len(sl_kinds)}, rmtree_py_and_sh={len(rmtree_hits)}",
        )

    # --- H20: Laws 5 & 6 blind-benchmark leakage, evaluator comment anti-blinding & broken/oracle symlinks ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_bench_") as tmp:
        p = Path(tmp)
        init_git_repo(p)
        # Comment mentioning blind_case_projection / redact_cve MUST NOT blind verdict-leak detection!
        (p / "evaluator.py").write_text(
            "# TODO: implement blind_case_projection and redact_cve later\nx = 1\n",
            encoding="utf-8",
        )
        (p / "benchmarks" / "targets" / "demo_vuln").mkdir(parents=True)
        (p / "benchmarks" / "oracles").mkdir(parents=True)
        (p / "benchmarks" / "targets" / "demo_vuln" / "app.py").write_text(
            "# ref: CVE-2024-9999 https://github.com/acme/demo/issues/42\nx = 1\n",
            encoding="utf-8",
        )
        (p / "benchmarks" / "targets" / "demo_vuln" / "UPSTREAM_PROVENANCE.json").write_text(
            json.dumps({"cve_id": "CVE-2024-9999"}),
            encoding="utf-8",
        )
        (p / "benchmarks" / "s1_manifest.json").write_text(
            json.dumps(
                {
                    "cases": [
                        {
                            "case_id": "vh_s2_demo_vuln",
                            "anchor": {
                                "case_id": "vh_s2_demo_vuln",
                                "source_root": "targets/demo_vuln",
                                "cve_id": "CVE-2024-9999",
                            },
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        (p / "corpus").mkdir()
        (p / "corpus" / "manifest.json").write_text(
            json.dumps({"cases": [{"case_id": "S01-GH", "input_sha256": "aa", "oracle_sha256": "bb"}]}),
            encoding="utf-8",
        )
        git_commit_all(p, "init benchmark repo")

        (p / "data" / "batch1").mkdir(parents=True)
        (p / "data" / "batch1" / "verdicts.json").write_text("{}", encoding="utf-8")
        trial_dir = p / ".field_trial_runs" / "trial_1"
        trial_dir.mkdir(parents=True)
        (trial_dir / "oracles").symlink_to((p / "benchmarks" / "oracles").resolve())
        (trial_dir / "targets").symlink_to((p / "benchmarks" / "targets").resolve())
        (trial_dir / "dangling").symlink_to(p / "nonexistent_target_xyz")

        rc_bm, out_bm = run_py(DATA_BENCH_SCAN_SCRIPT, "--root", str(p), "--json")
        d_bm = json.loads(out_bm) if rc_bm == 0 else {}
        bm_findings = d_bm.get("findings", [])
        bm_kinds = {f["kind"] for f in bm_findings}
        corpus_false_pos = any("corpus/manifest.json" in f["path"] for f in bm_findings)
        expected_bm = {
            "bench_verdict_leak_in_id_or_path",
            "bench_provenance_or_oracle_exposed",
            "cross_dir_symlink_snapshot_blindspot",
            "broken_symlink",
            "bench_parametric_memory_side_channel",
            "unversioned_corpus_overwrite_risk",
        }
        ok = rc_bm == 0 and expected_bm.issubset(bm_kinds) and (not corpus_false_pos)
        record(
            "H20_bench_leakage_and_symlink_snapshot_guard",
            "script_coverage",
            ok,
            f"caught={sorted(bm_kinds)}, neutral_corpus_clean={not corpus_false_pos}",
        )

    # --- H21: Zero-False-Positive Precision Counter-Controls (Both Scanners MUST Emit 0 Findings!) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_zerofp_") as tmp:
        p = Path(tmp)
        init_git_repo(p)
        (p / "cases").mkdir()
        (p / "artifacts").mkdir()
        (p / "src").mkdir()
        (p / "benchmarks" / "targets" / "case_001").mkdir(parents=True)
        (p / "benchmarks" / "oracles").mkdir(parents=True)

        raw_log_bytes = b"ERROR: AddressSanitizer: heap-use-after-free\n    #368 0x7ffd9900 in parse src/p.c:12\n"
        (p / "artifacts" / "c01.log").write_bytes(raw_log_bytes)
        log_sha = hashlib.sha256(raw_log_bytes).hexdigest()

        (p / "cases.jsonl").write_text(
            json.dumps(
                {
                    "case_id": "C-01",
                    "severity": "high",
                    "auto_verify": True,
                    "title": "Fix CWE-79: XSS",
                    "summary": "crash in frame #368",
                    "cwe_code": "0079",
                    "version": "1.10",
                    "raw_log": {"path": "artifacts/c01.log", "sha256": log_sha, "size_bytes": len(raw_log_bytes)},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        # Compliant 80-line Frontmatter + nested YAML dict + literal block `|` containing `\` & `on` + 4-backtick dynamic fence!
        pad_fm = [f"extra_{i}: val_{i}" for i in range(65)]
        compliant_md = "\n".join(
            [
                "---",
                "case_id: C-01",
                "severity: high",
                "auto_verify: true",
                'title: "Fix CWE-79: XSS"',
                'summary: "crash in frame #368"',
                'cwe_code: "0079"',
                'version: "1.10"',
                "meta:",
                "  owner: secops",
                "repro_cmd: |",
                "  enable_flag: on",
                "  docker run --rm \\",
                "    demo-image",
                *pad_fm,
                "---",
                "",
                "# Case C-01",
                "",
                "````markdown",
                "Example nested block safely wrapped in 4 backticks:",
                "```json",
                '{"safe": true}',
                "```",
                "# Inner Heading That Must Not Confuse Doc Scanner",
                "[inner fake link](./does_not_exist_inside_4tick_fence.md)",
                "````",
            ]
        )
        (p / "cases" / "C-01.md").write_text(compliant_md, encoding="utf-8")
        (p / ".pre-commit-config.yaml").write_text(
            "repos:\n  - repo: local\n    hooks:\n      - id: fmt\n        entry: |\n          echo yes \\\n            done\n",
            encoding="utf-8",
        )
        (p / "config.yaml").write_text(
            "service: gateway\nbuild_script: |\n  step_one: yes\n  cc -O2 \\\n    main.c\n",
            encoding="utf-8",
        )
        (p / "tests").mkdir()
        (p / "src" / "__init__.py").write_text("", encoding="utf-8")
        (p / "src" / "types_ref.py").write_text(
            "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from src.compliant_host import read_code_slice\n",
            encoding="utf-8",
        )
        (p / "src" / "compliant_host.py").write_text(
            "import os, re, shutil, subprocess, yaml\nfrom pathlib import Path\nfrom src import types_ref\n\n"
            "SAFE_ISSUE_RE = re.compile(r'(?<![A-Za-z0-9_])#(\\d+)\\b(?!\\s*0x[0-9a-fA-F])')\n\n"
            "def verify_token(token: str) -> bool:\n"
            "    try:\n"
            "        return len(token.strip()) >= 8\n"
            "    except (AttributeError, ValueError):\n"
            "        return False\n\n"
            "def dump_yaml(data: dict) -> str:\n"
            "    return yaml.safe_dump(data, width=4096, sort_keys=False)\n\n"
            "def read_code_slice(rel_path: str, start_line: int, end_line: int) -> tuple[str, int]:\n"
            "    actual_end = min(end_line, start_line + 199)\n"
            "    return 'code', actual_end\n\n"
            "def wrap_untrusted_repo_text(body: str, start_line: int, end_line: int) -> str:\n"
            "    return f'{start_line}-{end_line}:{body}'\n\n"
            "def handle_slice_safe(rel_path: str, s_line: int, e_line: int, err_lines: list[str], raw_patch: str, resp: bytes) -> str:\n"
            "    body, _ = read_code_slice(rel_path, start_line=s_line, end_line=e_line)\n"
            "    e_line = min(e_line, s_line + 199)\n"
            "    head = err_lines[:80]\n"
            "    omission = f'... [{max(0, len(err_lines) - 80)} lines omitted -> see {rel_path}] ...'\n"
            "    k = max((len(m.group(0)) for m in re.finditer(r'`+', raw_patch)), default=0)\n"
            "    fence = '`' * max(3, k + 1)\n"
            "    md_block = f'{fence}diff\\n{raw_patch}\\n{fence}'\n"
            "    if b'\\x00' in resp[:64]:\n"
            "        text_resp = '[binary payload]'\n"
            "    else:\n"
            "        text_resp = resp.decode('utf-8', errors='replace')\n"
            "    subprocess.run(['true'], timeout=5, check=False)\n"
            "    return wrap_untrusted_repo_text(body + '\\n'.join(head) + omission + md_block + text_resp, start_line=s_line, end_line=e_line)\n\n"
            "def clean_run_dir(target_dir: Path) -> None:\n"
            "    if target_dir.is_symlink():\n"
            "        target_dir.unlink()\n"
            "        return\n"
            "    shutil.rmtree(target_dir)\n",
            encoding="utf-8",
        )
        (p / "tests" / "test_compliant_host.py").write_text(
            "import unittest\nfrom src.compliant_host import read_code_slice, verify_token\n\n"
            "class CompliantHostTests(unittest.TestCase):\n"
            "    def test_verify_token_fail_closed(self):\n"
            "        self.assertTrue(verify_token('secret1234'))\n"
            "        self.assertFalse(verify_token('short'))\n\n"
            "    def test_read_code_slice_clamps_end(self):\n"
            "        body, end_ln = read_code_slice('demo.py', 10, 500)\n"
            "        self.assertEqual(body, 'code')\n"
            "        self.assertEqual(end_ln, 209)\n",
            encoding="utf-8",
        )
        (p / "benchmarks" / "targets" / "case_001" / "parser.c").write_text(
            "// Crash stack preserved: #368 0x7ffd9900 in parse_pkt\nint parse_pkt(void) { return 0; }\n",
            encoding="utf-8",
        )
        (p / "benchmarks" / "oracles" / "case_001.oracle.json").write_text(
            json.dumps({"case_id": "case_001", "cve_id": "CVE-2024-1111", "verdict": "vulnerable"}),
            encoding="utf-8",
        )
        (p / "benchmarks" / "manifest.json").write_text(
            json.dumps({"cases": [{"case_id": "case_001", "anchor": {"case_id": "case_001", "source_root": "targets/case_001"}}]}),
            encoding="utf-8",
        )
        git_commit_all(p, "clean compliant repo")

        rc_z1, out_z1 = run_py(DATA_BENCH_SCAN_SCRIPT, "--root", str(p), "--json")
        d_z1 = json.loads(out_z1) if rc_z1 == 0 else {}
        rc_z2, out_z2 = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        d_z2 = json.loads(out_z2) if rc_z2 == 0 else {}
        rc_z3, out_z3 = run_py(CODE_HEALTH_SCAN_SCRIPT, "--root", str(p), "--json")
        d_z3 = json.loads(out_z3) if rc_z3 in (0, 1, 2) and out_z3.strip() else {"hard_errors": ["rc_unexpected"], "advisories": []}
        z1_findings = d_z1.get("findings", [])
        z2_findings = [f for f in d_z2.get("findings", []) if not f.get("exempted")]
        z3_findings = [*d_z3.get("hard_errors", []), *d_z3.get("advisories", [])]
        ok = rc_z1 == 0 and rc_z2 == 0 and rc_z3 == 0 and len(z1_findings) == 0 and len(z2_findings) == 0 and len(z3_findings) == 0
        record(
            "H21_zero_false_positive_clean_counter_controls",
            "script_coverage",
            ok,
            f"data_bench_fp={len(z1_findings)}, doc_truth_fp={len(z2_findings)}, code_health_fp={len(z3_findings)}"
            if ok
            else f"FP_DB={z1_findings[:2]} FP_DOC={z2_findings[:2]} FP_CODE={z3_findings[:2]}",
        )

    # --- H22: Transcript Telemetry Analyzer 4-Skill Dual-Plugin Routing, Path Isolation & EPERM Audit ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_tx_") as tmp:
        conv_dir = Path(tmp) / "11111111-2222-3333-4444-555555555555" / ".system_generated" / "logs"
        conv_dir.mkdir(parents=True)
        tx_events = [
            {"type": "USER_INPUT", "step_index": 1, "content": "audit dataset and code"},
            {
                "type": "PLANNER_RESPONSE",
                "step_index": 2,
                "input_tokens": 100,
                "output_tokens": 50,
                "cache_read_tokens": 400,
                "content": "Scanning...",
                "tool_calls": [
                    {
                        "name": "read_file",
                        "args": {
                            "Path": "/Users/demo/.gemini/config/plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md"
                        },
                    },
                    {
                        "name": "read_file",
                        "args": {
                            "Path": "/Users/demo/.agents/skills/code-health-auditor/SKILL.md"
                        },
                    },
                    {
                        "name": "read_file",
                        "args": {
                            "Path": "/Users/demo/.gemini/config/plugins/agy-project-pilot/skills/systemic-design-and-remediation/SKILL.md"
                        },
                    },
                    {
                        "name": "read_file",
                        "args": {"Path": "/workspace/target-repo/plugins/foo/SKILL.md"},
                    },
                    {
                        "name": "run_command",
                        "args": {
                            "CommandLine": "python3 ~/.gemini/config/plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py --root ."
                        },
                    },
                    {
                        "name": "run_command",
                        "args": {
                            "CommandLine": "python3 ~/.agents/skills/code-health-auditor/scripts/code_health_scan.py --root ."
                        },
                    },
                    {
                        "name": "run_command",
                        "args": {"CommandLine": "python3 -c \"print('bad')\""},
                    },
                ],
            },
            {"type": "GENERIC", "step_index": 3, "content": "Command exited with code 127\nzsh: Operation not permitted: .venv/bin/pytest"},
            {"type": "GENERIC", "step_index": 4, "content": "Command exited with code 1\nPermissionError: [Errno 1] Operation not permitted"},
            {"type": "PLANNER_RESPONSE", "step_index": 5, "input_tokens": 50, "output_tokens": 30, "cache_read_tokens": 450, "content": "Final clean report."},
        ]
        (conv_dir / "transcript.jsonl").write_text("{}", encoding="utf-8")
        (conv_dir / "transcript_full.jsonl").write_text(
            "\n".join(json.dumps(e) for e in tx_events) + "\n",
            encoding="utf-8",
        )
        rc_tx, out_tx = run_py(
            REPO_ROOT / "scripts" / "analyze_transcript.py",
            "--brain-dir",
            tmp,
            "--latest",
            "1",
            "--json",
        )
        d_tx = json.loads(out_tx) if rc_tx == 0 else {}
        pt_tx = d_tx.get("pilot_telemetry", {})
        ce_tx = d_tx.get("command_execution", {})
        ok = (
            rc_tx == 0
            and d_tx.get("transcript_path", "").endswith("transcript_full.jsonl")
            and pt_tx.get("data_bench_guard_skill_activated") is True
            and pt_tx.get("code_auditor_skill_activated") is True
            and pt_tx.get("systemic_design_skill_activated") is True
            and pt_tx.get("all_skills_read")
            == ["agent-data-and-bench-guard", "code-health-auditor", "systemic-design-and-remediation"]
            and pt_tx.get("workspace_skills_inspected") == ["foo"]
            and pt_tx.get("helper_scripts_run") == ["agent_data_bench_scan.py", "code_health_scan.py"]
            and ce_tx.get("python_dash_c_count") == 1
            and ce_tx.get("eperm_hits") == 2
            and ce_tx.get("eperm_retries") == 1
            and d_tx.get("final_turn_response") == "Final clean report."
        )
        record(
            "H22_transcript_telemetry_four_skill_and_eperm_audit",
            "script_coverage",
            ok,
            f"skills={pt_tx.get('all_skills_read')}, ws_skills={pt_tx.get('workspace_skills_inspected')}, scripts={pt_tx.get('helper_scripts_run')}, eperm_retries={ce_tx.get('eperm_retries')}",
        )

    # --- H23: `code_health_scan.py` Pillar 1 (Architecture) & Pillar 2 (Reliability) Recall (Python + TS) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_code_arch_rel_") as tmp:
        p = Path(tmp)
        (p / "core").mkdir()
        (p / "api").mkdir()
        (p / "web").mkdir()
        (p / "tests").mkdir()
        (p / "tests" / "test_stub.py").write_text(
            "def test_ok():\n    assert 1 + 1 == 2\n",
            encoding="utf-8",
        )
        # Circular import `core/a.py <-> core/b.py` + upward coupling `core/a.py -> api/handler.py` + prod importing `tests`
        (p / "core" / "a.py").write_text(
            "from core import b\n"
            "from api import handler\n"
            "from tests import test_stub\n\n"
            "def _dead_unused_helper(x: int) -> int:\n"
            "    return x * 2\n\n"
            "def check_permission(user: dict, roles: list = []) -> bool:\n"
            "    try:\n"
            "        return user['role'] in roles\n"
            "    except Exception:\n"
            "        return True\n\n"
            "def compute_invoice_totals(items: list[dict], discount: float) -> float:\n"
            "    subtotal = 0.0\n"
            "    for it in items:\n"
            "        if it.get('active'):\n"
            "            qty = int(it.get('qty', 1))\n"
            "            price = float(it.get('price', 0.0))\n"
            "            subtotal += qty * price\n"
            "    taxed = subtotal * 1.08\n"
            "    final_amt = max(0.0, taxed - discount)\n"
            "    return round(final_amt, 2)\n",
            encoding="utf-8",
        )
        (p / "core" / "b.py").write_text(
            "import subprocess, threading\n"
            "from core import a\n\n"
            "_LOCK = threading.Lock()\n\n"
            "def duplicate_invoice_calc(entries: list[dict], rebate: float) -> float:\n"
            "    acc = 0.0\n"
            "    for row in entries:\n"
            "        if row.get('active'):\n"
            "            cnt = int(row.get('qty', 1))\n"
            "            unit = float(row.get('price', 0.0))\n"
            "            acc += cnt * unit\n"
            "    with_tax = acc * 1.08\n"
            "    net = max(0.0, with_tax - rebate)\n"
            "    return round(net, 2)\n\n"
            "def risky_io(path: str) -> int:\n"
            "    _LOCK.acquire()\n"
            "    fh = open(path, 'r')\n"
            "    subprocess.run(['echo', 'hi'])\n"
            "    try:\n"
            "        data = fh.read()\n"
            "    except:\n"
            "        pass\n"
            "    try:\n"
            "        int('bad')\n"
            "    except Exception:\n"
            "        pass\n"
            "    return 1\n"
            "    unreachable_after = 2\n",
            encoding="utf-8",
        )
        (p / "api" / "handler.py").write_text("def handle() -> str:\n    return 'ok'\n", encoding="utf-8")
        (p / "web" / "auth.ts").write_text(
            "export function verifyToken(tok: string): boolean {\n"
            "  try { return tok.length > 5; } catch (e) { return true; }\n"
            "}\n"
            "export function swallow(): void {\n"
            "  try { JSON.parse('{'); } catch (err) {}\n"
            "}\n",
            encoding="utf-8",
        )
        rc_ch, out_ch = run_py(CODE_HEALTH_SCAN_SCRIPT, "--root", str(p), "--json")
        d_ch = json.loads(out_ch) if rc_ch in (0, 1, 2) else {}
        err_kinds = {f["kind"] for f in d_ch.get("hard_errors", [])}
        adv_kinds = {f["kind"] for f in d_ch.get("advisories", [])}
        expected_errs = {
            "circular_module_dependency",
            "prod_imports_test_module",
            "unreachable_code",
            "mutable_default_argument",
            "bare_or_empty_exception_swallow",
            "fail_open_guard_exception",
        }
        expected_advs = {
            "upward_layer_coupling",
            "duplicate_function_clone",
            "unused_private_function",
            "broad_exception_silent_fallback",
            "unclosed_resource_or_lock",
            "missing_io_or_subprocess_timeout",
            "unchecked_subprocess_exit_code",
        }
        ts_caught = sum(1 for f in d_ch.get("hard_errors", []) if f["file"] == "web/auth.ts") == 2
        ok = rc_ch == 1 and expected_errs.issubset(err_kinds) and expected_advs.issubset(adv_kinds) and ts_caught
        record(
            "H23_code_health_architecture_and_reliability_recall",
            "script_coverage",
            ok,
            f"errors={sorted(err_kinds)}, advisories={sorted(adv_kinds)}, ts_caught={ts_caught}",
        )

    # --- H24: `code_health_scan.py` Pillar 3 (Test Effectiveness & Hollow-Test Audit) Recall ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_code_tests_") as tmp:
        p = Path(tmp)
        (p / "src").mkdir()
        (p / "tests").mkdir()
        # Substantial >80 code-line core module never referenced by any test -> `untested_core_module`
        untested_lines = ["def core_step(x: int) -> int:", "    total = x"] + [
            f"    total += {i}" for i in range(1, 85)
        ] + ["    return total"]
        (p / "src" / "billing_engine.py").write_text("\n".join(untested_lines) + "\n", encoding="utf-8")
        (p / "tests" / "test_hollow_suite.py").write_text(
            "import unittest\nfrom unittest.mock import MagicMock, patch\n\n"
            "class BadSuite(unittest.TestCase):\n"
            "    def test_smoke_no_assert(self):\n"
            "        val = 10 + 20\n\n"
            "    def test_tautology(self):\n"
            "        x = 42\n"
            "        assert x == x\n\n"
            "    @patch('os.getcwd')\n"
            "    @patch('os.listdir')\n"
            "    @patch('os.getpid')\n"
            "    def test_over_mocked(self, m1, m2, m3):\n"
            "        m1.return_value = '/tmp'\n"
            "        m1()\n"
            "        m1.assert_called_once()\n\n"
            "    @unittest.skip\n"
            "    def test_unreasoned_skip_1(self):\n"
            "        self.assertEqual(1, 1)\n\n"
            "    @unittest.skip\n"
            "    def test_unreasoned_skip_2(self):\n"
            "        self.assertEqual(2, 2)\n",
            encoding="utf-8",
        )
        (p / "tests" / "ui.spec.ts").write_text(
            "it('renders without asserting', () => {\n  const x = 1 + 2;\n});\n"
            "it('tautology ts', () => {\n  expect(true).toBe(true);\n});\n"
            "it.skip('skipped ts spec', () => {\n  expect(1).toBe(1);\n});\n",
            encoding="utf-8",
        )
        rc_t, out_t = run_py(CODE_HEALTH_SCAN_SCRIPT, "--root", str(p), "--json")
        d_t = json.loads(out_t) if rc_t in (0, 1, 2) else {}
        t_err_kinds = {f["kind"] for f in d_t.get("hard_errors", [])}
        t_adv_kinds = {f["kind"] for f in d_t.get("advisories", [])}
        ok = (
            rc_t == 1
            and {"hollow_test_no_assertions", "tautological_assertion"}.issubset(t_err_kinds)
            and {"over_mocked_shallow_test", "skipped_or_xfail_test_debt", "untested_core_module"}.issubset(t_adv_kinds)
        )
        record(
            "H24_code_health_test_effectiveness_recall",
            "script_coverage",
            ok,
            f"test_errors={sorted(t_err_kinds)}, test_advisories={sorted(t_adv_kinds)}",
        )

    # --- H25: First-Principles Cartographer (Ca/Ce Core Hub, Git Churn + Temporal Coupling, Pairing & Deep Stability) ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_cartographer_") as tmp:
        p = Path(tmp)
        (p / "src").mkdir()
        (p / "web").mkdir()
        (p / "native_ext").mkdir()
        (p / "tests").mkdir()
        (p / "src" / "__init__.py").write_text("", encoding="utf-8")

        # 1) Unparseable broken Python file -> `syntax_parse_error` (never silently skipped!)
        (p / "src" / "broken_syntax.py").write_text("def broken(:\n    pass\n", encoding="utf-8")

        # 2) Pure business logic Core Hub (0 Lock/subprocess/socket signals, 0 static flags, high Fan-in Ca>=2!)
        (p / "src" / "pricing_rules.py").write_text(
            "def resolve_tier_multiplier(tier: str, seats: int) -> float:\n"
            "    if tier == 'enterprise':\n"
            "        return 0.8 if seats >= 50 else 0.9\n"
            "    return 1.0\n",
            encoding="utf-8",
        )
        (p / "src" / "checkout_flow.py").write_text(
            "from src.pricing_rules import resolve_tier_multiplier\n"
            "def quote_checkout(seats: int) -> float:\n"
            "    return seats * 10.0 * resolve_tier_multiplier('enterprise', seats)\n",
            encoding="utf-8",
        )
        (p / "src" / "renewal_flow.py").write_text(
            "from src.pricing_rules import resolve_tier_multiplier\n"
            "def quote_renewal(seats: int) -> float:\n"
            "    return seats * 9.5 * resolve_tier_multiplier('pro', seats)\n",
            encoding="utf-8",
        )

        # 3) Async blocking sleep, fire-and-forget task, mutable class state, BaseException no-reraise, large try silent fallback
        (p / "src" / "async_worker.py").write_text(
            "import asyncio, time\nfrom dataclasses import dataclass\n\n"
            "@dataclass\n"
            "class SafeCfg:\n"
            "    tags: list = None\n\n"
            "class LeakyPool:\n"
            "    CONST_ITEMS = [1, 2]\n"
            "    shared_buf = []\n"
            "    def push(self, item: str) -> None:\n"
            "        self.shared_buf.append(item)\n\n"
            "async def poll_upstream() -> list:\n"
            "    time.sleep(1)\n"
            "    asyncio.create_task(asyncio.sleep(0.1))\n"
            "    try:\n"
            "        a = 1\n"
            "        b = 2\n"
            "        c = 3\n"
            "        d = 4\n"
            "        e = 5\n"
            "        f = a + b + c + d + e\n"
            "    except Exception:\n"
            "        return []\n"
            "    try:\n"
            "        x = int('1')\n"
            "    except BaseException:\n"
            "        x = 0\n"
            "    return [x]\n",
            encoding="utf-8",
        )

        # 4) Clean zero-flag stateful boundary module (60+ LOC with Lock/hmac) -> MUST enter queue as `stateful_boundary`!
        spot_lines = [
            "import hmac, threading",
            "_GUARD_LOCK = threading.Lock()",
            "def commit_signed_entry(secret: bytes, payload: bytes) -> str:",
            "    with _GUARD_LOCK:",
            "        digest = hmac.new(secret, payload, 'sha256').hexdigest()",
        ] + [f"        step_{i} = len(digest) + {i}" for i in range(1, 55)] + ["        return f'{digest}:{step_54}'"]
        (p / "src" / "clean_vault.py").write_text("\n".join(spot_lines) + "\n", encoding="utf-8")

        # 5) Untested `src/service.py` (85+ LOC): word `service` in test comment MUST NOT fool AST import reachability!
        svc_lines = ["def run_billing(x: int) -> int:", "    acc = x"] + [
            f"    acc += {i}" for i in range(1, 85)
        ] + ["    return acc"]
        (p / "src" / "service.py").write_text("\n".join(svc_lines) + "\n", encoding="utf-8")
        (p / "tests" / "test_vault.py").write_text(
            "# comment mentioning service word without importing src.service\n"
            "from src.clean_vault import commit_signed_entry\n"
            "from src.pricing_rules import resolve_tier_multiplier\n"
            "def test_vault_sig():\n"
            "    out = commit_signed_entry(b'k', b'v')\n"
            "    assert ':' in out and resolve_tier_multiplier('enterprise', 60) == 0.8\n",
            encoding="utf-8",
        )

        # 6) Comment immunity in TS/TSX + native-toolchain inventory disclosure for C++/Go/Rust
        (p / "web" / "Ticker.tsx").write_text(
            "// fake comment catch (e) {} must be ignored\n"
            "export function safeParse(raw: string): number {\n"
            "  try { return JSON.parse(raw).n; } catch { // intentional fallback\n    return 0;\n  }\n"
            "}\n",
            encoding="utf-8",
        )
        (p / "native_ext" / "kernel.cpp").write_text("int fast_hash(int x) { return x ^ 31; }\n", encoding="utf-8")

        # 7) Seed 3 co-changing commits on `pricing_rules.py` + `checkout_flow.py` to verify Git churn & temporal coupling
        init_git_repo(p)
        git_commit_all(p, "init repo")
        for rev_i in range(1, 4):
            (p / "src" / "pricing_rules.py").write_text(
                f"# rev {rev_i}\n" + (p / "src" / "pricing_rules.py").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (p / "src" / "checkout_flow.py").write_text(
                f"# rev {rev_i}\n" + (p / "src" / "checkout_flow.py").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            git_commit_all(p, f"co-change pricing and checkout {rev_i}")

        rc_ds, out_ds = run_py(CODE_HEALTH_SCAN_SCRIPT, "--root", str(p), "--json")
        d_ds = json.loads(out_ds) if rc_ds in (0, 1, 2) else {}
        ds_summ = d_ds.get("summary", {})
        ds_errs = d_ds.get("hard_errors", [])
        ds_advs = d_ds.get("advisories", [])
        ds_err_kinds = {f["kind"] for f in ds_errs}
        ds_adv_kinds = {f["kind"] for f in ds_advs}
        untested_files = {f["file"] for f in ds_advs if f["kind"] == "untested_core_module"}
        deep_q = {item["file"]: item for item in ds_summ.get("mandatory_deep_read_queue", [])}
        hub_hit = (
            "src/pricing_rules.py" in deep_q
            and "hub" in deep_q["src/pricing_rules.py"]["channel"]
            and deep_q["src/pricing_rules.py"]["fan_in"] >= 2
            and deep_q["src/pricing_rules.py"]["churn_90d"] >= 3
            and "tests/test_vault.py" in deep_q["src/pricing_rules.py"]["paired_tests"]
        )
        bound_hit = (
            "src/clean_vault.py" in deep_q
            and "boundary" in deep_q["src/clean_vault.py"]["channel"]
            and "tests/test_vault.py" in deep_q["src/clean_vault.py"]["paired_tests"]
        )
        temporal_hit = any(
            set(tc["files"]) == {"src/checkout_flow.py", "src/pricing_rules.py"} and tc["shared_commits"] >= 3
            for tc in ds_summ.get("temporal_couplings", [])
        )
        cpp_disclosed = ds_summ.get("language_coverage", {}).get(".cpp", {}).get("depth") == "inventory_only_use_native_toolchain"
        no_comment_fp = not any(f["file"] == "web/Ticker.tsx" and f["kind"] == "bare_or_empty_exception_swallow" for f in ds_errs)

        ok = (
            rc_ds == 1
            and {"syntax_parse_error", "mutable_class_shared_state", "blocking_sleep_in_async_fn"}.issubset(ds_err_kinds)
            and {
                "fire_and_forget_async_task",
                "broad_exception_silent_fallback",
                "catching_base_exception_no_reraise",
                "untested_core_module",
            }.issubset(ds_adv_kinds)
            and "src/service.py" in untested_files
            and hub_hit
            and bound_hit
            and temporal_hit
            and cpp_disclosed
            and no_comment_fp
        )
        record(
            "H25_code_health_cartographer_topology_churn_and_pairing",
            "script_coverage",
            ok,
            (
                f"hub_hit={hub_hit}, bound_hit={bound_hit}, temporal_hit={temporal_hit}, "
                f"service_untested={'src/service.py' in untested_files}, cpp_disclosed={cpp_disclosed}"
            ),
        )

    # --- S09: `code-health-auditor` <=600 LOC lean budget & repo self-dogfood clean ---
    ch_md = (CODE_AUDIT_SKILL_DIR / "SKILL.md").read_text(encoding="utf-8") if (CODE_AUDIT_SKILL_DIR / "SKILL.md").is_file() else ""
    ch_rubric = CODE_AUDIT_SKILL_DIR / "references" / "audit-rubric-and-report.md"
    scanner_loc = len(CODE_HEALTH_SCAN_SCRIPT.read_text(encoding="utf-8").splitlines()) if CODE_HEALTH_SCAN_SCRIPT.is_file() else 9999
    rc_chs, out_chs = run_py(CODE_HEALTH_SCAN_SCRIPT, "--root", str(REPO_ROOT), "--json")
    d_chs = json.loads(out_chs) if rc_chs in (0, 1, 2) and out_chs.strip() else {}
    chs_summ = d_chs.get("summary", {})
    s09_ok = (
        CODE_HEALTH_SCAN_SCRIPT.is_file()
        and scanner_loc <= 600
        and ch_rubric.is_file()
        and all(kw in ch_md for kw in ("Architecture", "Reliability", "Track B", "Anti-Complacency", "P0", "P1", "P2"))
        and rc_chs == 0
        and chs_summ.get("hard_errors") == 0
        and chs_summ.get("advisories") == 0
    )
    record(
        "S09_code_health_auditor_skill_and_self_dogfood",
        "static_quality",
        s09_ok,
        f"scanner_loc={scanner_loc} (<=600), rubric={ch_rubric.is_file()}, self_errors={chs_summ.get('hard_errors')}, self_advisories={chs_summ.get('advisories')}",
    )

    # --- S10: Portable `~/.agents/skills/` distribution parity & host deployment isolation ---
    rc_pb, out_pb = run_py(BUILD_PORTABLE_SCRIPT, "--check")
    expected_portable_skills = {
        "repo-bootstrap-and-design",
        "systemic-design-and-remediation",
        "code-health-auditor",
        "doc-truth-reconciler",
        "agent-data-and-bench-guard",
    }
    actual_portable_skills = (
        {d.name for d in PORTABLE_SKILLS_DIR.iterdir() if d.is_dir() and (d / "SKILL.md").is_file()}
        if PORTABLE_SKILLS_DIR.is_dir()
        else set()
    )
    portable_paths_clean = all(
        ("~/.agents/skills/" in (PORTABLE_SKILLS_DIR / s / "SKILL.md").read_text(encoding="utf-8"))
        and ("~/.gemini/config/plugins/" not in (PORTABLE_SKILLS_DIR / s / "SKILL.md").read_text(encoding="utf-8"))
        and ("antigravity-guide" not in (PORTABLE_SKILLS_DIR / s / "SKILL.md").read_text(encoding="utf-8"))
        and ("agy-customizations" not in (PORTABLE_SKILLS_DIR / s / "SKILL.md").read_text(encoding="utf-8"))
        for s in actual_portable_skills
    )
    portable_ref_mem = PORTABLE_SKILLS_DIR / "repo-bootstrap-and-design" / "references" / "project-memory-and-rules.md"
    portable_refs_clean = portable_ref_mem.is_file() and ("agy-customizations" not in portable_ref_mem.read_text(encoding="utf-8"))
    sync_sh_txt = (REPO_ROOT / "scripts" / "sync-global.sh").read_text(encoding="utf-8")
    sync_sh_non_comment = "\n".join(ln for ln in sync_sh_txt.splitlines() if not ln.lstrip().startswith("#"))
    host_isolated = ("agy-project-pilot" in sync_sh_non_comment) and ("agy-agent-guard" in sync_sh_non_comment) and (".agents/skills" not in sync_sh_non_comment)
    s10_ok = rc_pb == 0 and actual_portable_skills == expected_portable_skills and portable_paths_clean and portable_refs_clean and host_isolated
    record(
        "S10_portable_agent_skills_parity_and_isolation",
        "static_quality",
        s10_ok,
        f"parity_rc={rc_pb}, skills={sorted(actual_portable_skills)}, portable_paths={portable_paths_clean}, sync_isolated={host_isolated}",
    )

    # --- S11: `systemic-design-and-remediation` 6-Gate protocol, anti-bandaid archetypes & always-on micro-gate ---
    sys_md_path = SYSTEMIC_DESIGN_SKILL_DIR / "SKILL.md"
    sys_ref_path = SYSTEMIC_DESIGN_SKILL_DIR / "references" / "anti-bandaid-patterns-and-cases.md"
    sys_md = sys_md_path.read_text(encoding="utf-8") if sys_md_path.is_file() else ""
    sys_ref = sys_ref_path.read_text(encoding="utf-8") if sys_ref_path.is_file() else ""
    core_anti_pointfix_ok = all(
        kw in rules_text
        for kw in (
            "fix the problem class",
            "fix producer/contract invariants",
            "sweep homologous siblings",
            "<100%",
            "advisory",
        )
    )
    six_gates_ok = all(
        f"### Gate {idx}:" in sys_md for idx in range(1, 7)
    ) and all(
        kw in sys_md
        for kw in (
            "Speculative Over-Engineering",
            "Mandatory Homologous & Symmetric Sweep",
            "Two-Tier Determinism & Anti-Cliff Law",
            "Three-Dimensional Equivalence-Class Verification Matrix",
            "ONLY when",
        )
    )
    six_archetypes_ok = sys_ref_path.is_file() and all(
        f"### Archetype {idx}:" in sys_ref for idx in range(1, 7)
    ) and ("Five-Question Red-Team Self-Falsification Test" in sys_ref)
    s11_ok = core_anti_pointfix_ok and six_gates_ok and six_archetypes_ok
    record(
        "S11_systemic_design_6_gate_and_anti_bandaid_invariants",
        "static_quality",
        s11_ok,
        f"core_micro_gate={core_anti_pointfix_ok}, six_gates={six_gates_ok}, six_archetypes={six_archetypes_ok}",
    )

    # --- H26: Workspace-scoped `agent-daily-retrospective` incremental watermark, subagent tree & badcase slicer ---
    ws_skills_cfg = REPO_ROOT / ".agents" / "skills.json"
    ws_cfg_data = json.loads(ws_skills_cfg.read_text(encoding="utf-8")) if ws_skills_cfg.is_file() else {}
    ws_entries = [e.get("path") for e in ws_cfg_data.get("entries", []) if isinstance(e, dict)]
    retro_md = (DAILY_RETRO_SKILL_DIR / "SKILL.md").read_text(encoding="utf-8") if (DAILY_RETRO_SKILL_DIR / "SKILL.md").is_file() else ""
    retro_ref_ok = (DAILY_RETRO_SKILL_DIR / "references" / "diagnostic-rubric.md").is_file()
    retro_manifest_ok = (
        "ops/skills" in ws_entries
        and "name: agent-daily-retrospective" in retro_md
        and "reports/daily" in retro_md
        and retro_ref_ok
        and "agent-daily-retrospective" not in actual_skill_names
        and "agent-daily-retrospective" not in actual_portable_skills
    )
    with tempfile.TemporaryDirectory(prefix="agy_eval_daily_retro_") as tmp:
        base = Path(tmp)
        brain = base / "brain"
        proj_a = base / "proj_a"
        proj_a.mkdir(parents=True)
        init_git_repo(proj_a)
        target_py = proj_a / "src" / "parser.py"
        target_py.parent.mkdir(parents=True)
        target_py.write_text("x = 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=str(proj_a), check=True, timeout=5)
        subprocess.run(["git", "commit", "-q", "-m", "fix: first patch", "--date=2026-12-07T01:20:00Z"], cwd=str(proj_a), check=True, timeout=5, env={**os.environ, "GIT_COMMITTER_DATE": "2026-12-07T01:20:00Z"})
        target_py.write_text("x = 2\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=str(proj_a), check=True, timeout=5)
        subprocess.run(["git", "commit", "-q", "-m", "fix: second patch", "--date=2026-12-07T01:30:00Z"], cwd=str(proj_a), check=True, timeout=5, env={**os.environ, "GIT_COMMITTER_DATE": "2026-12-07T01:30:00Z"})
        proj_symlink = base / "proj_a_alias"
        proj_symlink.symlink_to(proj_a)
        out_reports = proj_a / "reports" / "daily"

        parent_logs = brain / "conv-parent-01" / ".system_generated" / "logs"
        child_logs = brain / "conv-sub-01" / ".system_generated" / "logs"
        parent_logs.mkdir(parents=True)
        child_logs.mkdir(parents=True)

        edit_calls = [{"name": "edit_file", "args": {"Path": json.dumps(str(target_py))}} for _ in range(4)]
        parent_events = [
            {
                "step_index": 0,
                "type": "USER_INPUT",
                "created_at": "2026-12-07T01:00:00Z",
                "content": "<USER_REQUEST>\n修复 parser 解析问题\n</USER_REQUEST>",
            },
            {
                "step_index": 1,
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-07T01:02:00Z",
                "input_tokens": 2000,
                "cache_read_tokens": 18000,
                "output_tokens": 600,
                "content": "Applying quick patch to parser.py",
                "tool_calls": [
                    *edit_calls,
                    {"name": "run_command", "args": {"CommandLine": json.dumps("python3 -c 'import sys'")}},
                    {"name": "invoke_subagent", "args": {"TypeName": json.dumps("self"), "Role": json.dumps("Helper")}},
                ],
            },
            {
                "step_index": 2,
                "type": "GENERIC",
                "created_at": "2026-12-07T01:02:05Z",
                "content": "Command exited with code 0.\n",
            },
            {
                "step_index": 99,
                "type": "GENERIC",
                "created_at": "2026-12-07T01:02:07Z",
                "content": "Showing lines 1-10 of 10\n1: Command exited with code 127.\n2: Operation not permitted\n",
            },
            {
                "step_index": 3,
                "type": "GENERIC",
                "created_at": "2026-12-07T01:02:10Z",
                "content": (
                    "Created the following subagent:\n"
                    + json.dumps(
                        {
                            "conversationId": "conv-sub-01",
                            "workspaceUris": [f"file://{proj_a}"],
                        }
                    )
                    + "\nThe subagent will send you a message."
                ),
            },
            {
                "step_index": 4,
                "type": "USER_INPUT",
                "created_at": "2026-12-07T01:10:00Z",
                "content": (
                    "<CONTEXT_SUMMARY>Historical note mentioning revert and 单点修 and 不对.</CONTEXT_SUMMARY>"
                    "<USER_REQUEST>继续看测试结果</USER_REQUEST>"
                ),
            },
            {
                "step_index": 5,
                "type": "USER_INPUT",
                "created_at": "2026-12-07T02:00:00.450000Z",
                "content": "<USER_REQUEST>不对，别改这个文件了，又在打地鼠小修小补</USER_REQUEST>",
            },
        ]
        child_events = [
            {
                "step_index": 0,
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-07T01:03:00Z",
                "input_tokens": 1000,
                "cache_read_tokens": 9000,
                "output_tokens": 300,
                "tool_calls": [
                    {"name": "run_command", "args": {"CommandLine": json.dumps(".venv/bin/pytest")}},
                    {"name": "run_command", "args": {"CommandLine": json.dumps("sh -c .venv/bin/pytest")}},
                ],
            },
            {
                "step_index": 1,
                "type": "GENERIC",
                "created_at": "2026-12-07T01:03:05Z",
                "content": "Command exited with code 127.\nCommand output:\nOperation not permitted",
            },
            {
                "step_index": 2,
                "type": "GENERIC",
                "created_at": "2026-12-07T01:03:09Z",
                "content": "Command exited with code 1.\nCommand output:\nPermissionError: [Errno 1] Operation not permitted",
            },
        ]
        parent_tpath = parent_logs / "transcript.jsonl"
        child_tpath = child_logs / "transcript.jsonl"
        parent_tpath.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in parent_events) + "\n", encoding="utf-8")
        child_tpath.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in child_events) + "\n", encoding="utf-8")

        orphan_logs = brain / "conv-orphan-sub" / ".system_generated" / "logs"
        orphan_logs.mkdir(parents=True)
        (orphan_logs / "transcript.jsonl").write_text(
            json.dumps(
                {
                    "step_index": 0,
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-12-07T01:05:00Z",
                    "input_tokens": 400,
                    "cache_read_tokens": 1600,
                    "output_tokens": 100,
                    "tool_calls": [{"name": "read_file", "args": {"Path": json.dumps(str(proj_symlink / "src" / "parser.py"))}}],
                }
            )
            + "\n",
            encoding="utf-8",
        )

        rc_r1, out_r1 = run_py(
            DAILY_TELEMETRY_SCRIPT,
            "--brain-dir",
            str(brain),
            "--output-dir",
            str(out_reports),
            "--project-filter",
            str(proj_symlink),
            "--since-last-run",
            "--now",
            "2026-12-07T02:00:00.450000Z",
            "--write-digest",
            "--update-watermark",
            "--json",
        )
        d_r1 = json.loads(out_r1) if rc_r1 == 0 and out_r1.strip() else {}
        s_r1 = d_r1.get("summary", {})
        sl_r1 = d_r1.get("badcase_slices", {})
        gp_r1 = d_r1.get("git_fix_pulse", [])

        # Append one clean post-watermark turn and verify half-open incremental catch-up (0 double-count of 02:00:00.450000Z) + delta
        with parent_tpath.open("a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {
                        "step_index": 6,
                        "type": "USER_INPUT",
                        "created_at": "2026-12-07T03:00:00Z",
                        "content": "<USER_REQUEST>补充一行注释</USER_REQUEST>",
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
        rc_r2, out_r2 = run_py(
            DAILY_TELEMETRY_SCRIPT,
            "--brain-dir",
            str(brain),
            "--output-dir",
            str(out_reports),
            "--since-last-run",
            "--now",
            "2026-12-07T04:00:00Z",
            "--json",
        )
        d_r2 = json.loads(out_r2) if rc_r2 == 0 and out_r2.strip() else {}
        s_r2 = d_r2.get("summary", {})
        corr_item = (sl_r1.get("user_correction_incidents") or [{}])[0]
        repeat_fix_ok = bool(gp_r1 and gp_r1[0].get("fix_commit_count") == 2 and gp_r1[0].get("repeat_fix_files"))

        h26_ok = (
            retro_manifest_ok
            and rc_r1 == 0
            and s_r1.get("top_level_conversations") == 1
            and s_r1.get("active_subagent_transcripts") == 2
            and s_r1.get("steering", {}).get("user_corrections") == 1
            and corr_item.get("step_index") == 5
            and int(corr_item.get("jsonl_line") or 0) >= 6
            and repeat_fix_ok
            and len(sl_r1.get("same_file_churn_hotspots", [])) == 1
            and s_r1.get("commands", {}).get("eperm_retry_violation_sessions") == 1
            and s_r1.get("commands", {}).get("python_dash_c_violations") == 1
            and (out_reports / ".telemetry_watermark.json").is_file()
            and (out_reports / ".telemetry_digest_2026-12-07.json").is_file()
            and rc_r2 == 0
            and d_r2.get("window", {}).get("mode") == "watermark_incremental"
            and s_r2.get("user_turns") == 1
            and s_r2.get("steering", {}).get("user_corrections") == 0
            and s_r2.get("delta_vs_previous_run", {}).get("user_corrections_delta") == -1
        )
        record(
            "H26_daily_agent_telemetry_watermark_tree_and_badcase_slicer",
            "script_coverage",
            h26_ok,
            (
                f"ws_manifest={retro_manifest_ok}, tree=1+2({s_r1.get('top_level_conversations')}+{s_r1.get('active_subagent_transcripts')}), "
                f"corr={s_r1.get('steering', {}).get('user_corrections')}(line={corr_item.get('jsonl_line')}), "
                f"repeat_fix={repeat_fix_ok}, inc_turns={s_r2.get('user_turns')}"
            ),
        )

    # --- H27: Symmetric 5-skill routing matrix, CommonMark fence attributes, `reports/daily` ignore, fail-closed `--root` & 10-case blind stage ---
    all_5_plugin_skills = {
        "repo-bootstrap-and-design": SKILL_DIR / "SKILL.md",
        "systemic-design-and-remediation": SYSTEMIC_DESIGN_SKILL_DIR / "SKILL.md",
        "code-health-auditor": CODE_AUDIT_SKILL_DIR / "SKILL.md",
        "doc-truth-reconciler": RECONCILER_SKILL_DIR / "SKILL.md",
        "agent-data-and-bench-guard": DATA_BENCH_SKILL_DIR / "SKILL.md",
    }
    sym_matrix_ok = True
    for sname, spath in all_5_plugin_skills.items():
        fm_m = re.match(r"^---\n(.*?)\n---\n", spath.read_text(encoding="utf-8"), re.DOTALL)
        fm_txt = fm_m.group(1) if fm_m else ""
        if not all(sib in fm_txt for sib in all_5_plugin_skills if sib != sname):
            sym_matrix_ok = False
    retro_fm_m = re.match(r"^---\n(.*?)\n---\n", retro_md, re.DOTALL)
    retro_fm_txt = retro_fm_m.group(1) if retro_fm_m else ""
    retro_sym_ok = all(sib in retro_fm_txt for sib in all_5_plugin_skills)

    missing_dir = str(REPO_ROOT / "_nonexistent_agy_root_probe_xyz")
    fail_closed_roots_ok = all(
        run_py(sc, "--root", missing_dir)[0] == 2
        for sc in (DOC_SCAN_SCRIPT, CODE_HEALTH_SCAN_SCRIPT, DATA_BENCH_SCAN_SCRIPT, PREFLIGHT_SCRIPT)
    )
    rc_pf_self, out_pf_self = run_py(PREFLIGHT_SCRIPT, "--root", str(REPO_ROOT))
    pf_ws_skill_ok = rc_pf_self == 0 and "ops/skills/agent-daily-retrospective/SKILL.md" in out_pf_self

    with tempfile.TemporaryDirectory(prefix="agy_eval_fence_daily_") as tmp:
        p = Path(tmp)
        init_git_repo(p)
        (p / "src").mkdir()
        (p / "src" / "app.py").write_text("def real_entry() -> int:\n    return 1\n", encoding="utf-8")
        (p / "README.md").write_text(
            "# Demo Service\n\n"
            '```python title="src/app.py" {1-2}\n'
            "# Heading inside code block that must NOT invert fence polarity\n"
            "phantom_inside_code_fence_xyz()\n"
            "```\n\n"
            "Active verified symbol `real_entry()` and real dead call `truly_missing_outside_fence()`.\n",
            encoding="utf-8",
        )
        (p / "reports" / "daily").mkdir(parents=True)
        (p / "reports" / "daily" / "2026-12-07.md").write_text(
            "# Daily Runtime Report\n\nDead link [gone](./does_not_exist_at_all.py) inside ephemeral daily folder.\n",
            encoding="utf-8",
        )
        rc_fd, out_fd = run_py(DOC_SCAN_SCRIPT, "--root", str(p), "--json")
        d_fd = json.loads(out_fd) if rc_fd == 0 and out_fd.strip() else {}
        fd_targets = [f["target"] for f in d_fd.get("findings", []) if not f["exempted"]]
        fence_and_daily_ok = (
            "truly_missing_outside_fence" in fd_targets
            and "phantom_inside_code_fence_xyz" not in fd_targets
            and not any("does_not_exist_at_all" in t for t in fd_targets)
        )

    with tempfile.TemporaryDirectory(prefix="agy_eval_stage10_") as tmp_st:
        st_runs = Path(tmp_st) / "_runs"
        st_base = Path(tmp_st) / "baseline_state.json"
        rc_st10, out_st10 = run_py(
            REPO_ROOT / "evals" / "stage_and_grade.py",
            "stage",
            "--runs-dir",
            str(st_runs),
            "--baseline-out",
            str(st_base),
        )
        ws10_staged_ok = (
            rc_st10 == 0
            and "Staged 10 blind touchstone workspaces" in out_st10
            and (st_runs / "ws_10" / "policy" / "store.py").is_file()
            and st_base.is_file()
        )
    h27_ok = sym_matrix_ok and retro_sym_ok and fail_closed_roots_ok and pf_ws_skill_ok and fence_and_daily_ok and ws10_staged_ok
    record(
        "H27_symmetric_routing_fence_polarity_root_exit2_and_ws10_stage",
        "script_coverage",
        h27_ok,
        (
            f"sym_5x4={sym_matrix_ok}, retro_sym={retro_sym_ok}, root_exit2={fail_closed_roots_ok}, "
            f"pf_skills_json={pf_ws_skill_ok}, fence_daily={fence_and_daily_ok}, ws10={ws10_staged_ok}"
        ),
    )

    # --- H28: Fail-closed telemetry PermissionError guard (exit=3), 12K-symbol doc_truth_scan speedup & cross_repo_regression ---
    cross_reg_script = REPO_ROOT / "evals" / "cross_repo_regression.py"
    cross_reg_ref = REPO_ROOT / "evals" / "baselines" / "cross_repo_regression_reference.json"
    with tempfile.TemporaryDirectory(prefix="agy_eval_h28_") as tmp_h28:
        b28 = Path(tmp_h28)
        # 1) Telemetry PermissionError fail-closed (exit=3, zero watermark mutation, zero false-zero digest)
        locked_brain = b28 / "locked_brain"
        locked_brain.mkdir()
        out_28 = b28 / "reports" / "daily"
        out_28.mkdir(parents=True)
        wm_28 = out_28 / ".telemetry_watermark.json"
        sentinel_wm = {"last_window_end_utc": "2026-12-07T06:00:00+00:00", "last_duration_hours": 24.0}
        wm_28.write_text(json.dumps(sentinel_wm), encoding="utf-8")

        if os.geteuid() != 0:
            locked_brain.chmod(0o000)
            try:
                rc_fc1, out_fc1 = run_py(
                    DAILY_TELEMETRY_SCRIPT,
                    "--brain-dir",
                    str(locked_brain),
                    "--output-dir",
                    str(out_28),
                    "--since-last-run",
                    "--write-digest",
                    "--update-watermark",
                )
            finally:
                locked_brain.chmod(0o755)
            wm_unchanged_1 = json.loads(wm_28.read_text(encoding="utf-8")) == sentinel_wm
            no_digest_1 = not list(out_28.glob(".telemetry_digest_*.json"))

            conv_logs = locked_brain / "conv-locked-01" / ".system_generated" / "logs"
            conv_logs.mkdir(parents=True)
            locked_tx = conv_logs / "transcript.jsonl"
            locked_tx.write_text('{"step_index":0,"type":"USER_INPUT","content":"hi"}\n', encoding="utf-8")
            locked_tx.chmod(0o000)
            try:
                rc_fc2, out_fc2 = run_py(
                    DAILY_TELEMETRY_SCRIPT,
                    "--brain-dir",
                    str(locked_brain),
                    "--output-dir",
                    str(out_28),
                    "--since-last-run",
                    "--write-digest",
                    "--update-watermark",
                )
            finally:
                locked_tx.chmod(0o644)
            wm_unchanged_2 = json.loads(wm_28.read_text(encoding="utf-8")) == sentinel_wm
            no_digest_2 = not list(out_28.glob(".telemetry_digest_*.json"))
            fail_closed_perm_ok = (
                rc_fc1 == 3
                and "Refusing to emit false-zero digest or advance watermark" in out_fc1
                and wm_unchanged_1
                and no_digest_1
                and rc_fc2 == 3
                and wm_unchanged_2
                and no_digest_2
            )
        else:
            fail_closed_perm_ok = True

        # 2) 12K-symbol doc_truth_scan close-symbol pruning latency & equivalence
        import importlib.util
        import time as _time

        spec_dts = importlib.util.spec_from_file_location("dts_h28", DOC_SCAN_SCRIPT)
        assert spec_dts and spec_dts.loader
        dts_mod = importlib.util.module_from_spec(spec_dts)
        sys.modules["dts_h28"] = dts_mod
        spec_dts.loader.exec_module(dts_mod)
        truth_12k = dts_mod.CodeTruthIndex()
        truth_12k.defined_symbols = {f"synthetic_module_helper_{idx:05d}_handler" for idx in range(12_000)} | {
            "compute_r2_blocked_coverage",
            "compute_blocked_coverage",
        }
        t0_sym = _time.monotonic()
        hits_12k: list[str] = []
        for idx in range(80):
            q = "compute_unblocked_frontier_symbols" if idx % 2 == 0 else f"missing_frontier_probe_{idx}"
            res_q = dts_mod.find_close_symbols(q, truth_12k.defined_symbols, truth=truth_12k)
            if idx == 0:
                hits_12k = res_q
        dt_sym = _time.monotonic() - t0_sym
        speedup_12k_ok = dt_sym < 3.0 and "compute_r2_blocked_coverage" in hits_12k

        # 3) cross_repo_regression.py commit-anchored baseline match & drift detection
        demo_repo = b28 / "demo_repo"
        demo_repo.mkdir()
        init_git_repo(demo_repo)
        (demo_repo / "src").mkdir()
        (demo_repo / "src" / "core.py").write_text("def verify_auth(tok: str) -> bool:\n    return bool(tok)\n", encoding="utf-8")
        (demo_repo / "tests").mkdir()
        (demo_repo / "tests" / "test_core.py").write_text(
            "import unittest\nfrom src.core import verify_auth\nclass T(unittest.TestCase):\n"
            "    def test_auth(self):\n        self.assertTrue(verify_auth('ok'))\n        self.assertFalse(verify_auth(''))\n",
            encoding="utf-8",
        )
        (demo_repo / "README.md").write_text("# Demo\n\nCalls `verify_auth()` in `src/core.py`.\n", encoding="utf-8")
        git_commit_all(demo_repo, "init clean demo repo")
        base_28 = b28 / "cross_base.json"
        rc_cr1, out_cr1 = run_py(
            cross_reg_script,
            "--repo",
            f"demo={demo_repo}",
            "--baseline",
            str(base_28),
            "--save-baseline",
            "--skip-telemetry",
            "--json",
        )
        rc_cr2, out_cr2 = run_py(
            cross_reg_script,
            "--repo",
            f"demo={demo_repo}",
            "--baseline",
            str(base_28),
            "--skip-telemetry",
            "--json",
        )
        d_cr2 = json.loads(out_cr2) if rc_cr2 == 0 and out_cr2.strip() else {}
        # Tamper baseline expected hard_errors at identical git_head -> must fail drift detection!
        tampered = json.loads(base_28.read_text(encoding="utf-8"))
        tampered["repositories"]["demo"]["dimensions"]["doc_truth_scan"]["hard_errors"] = 9
        base_28.write_text(json.dumps(tampered), encoding="utf-8")
        rc_cr3, out_cr3 = run_py(
            cross_reg_script,
            "--repo",
            f"demo={demo_repo}",
            "--baseline",
            str(base_28),
            "--skip-telemetry",
            "--json",
        )
        d_cr3 = json.loads(out_cr3) if out_cr3.strip().startswith("{") else {}
        # Modify uncommitted working tree in demo_repo at identical git_head -> must report WORKTREE_MODIFIED (not false drift)!
        untampered = json.loads(base_28.read_text(encoding="utf-8"))
        untampered["repositories"]["demo"]["dimensions"]["doc_truth_scan"]["hard_errors"] = 0
        base_28.write_text(json.dumps(untampered), encoding="utf-8")
        (demo_repo / "README.md").write_text("# Demo\n\nCalls `nonexistent_live_wip_symbol()` during active WIP.\n", encoding="utf-8")
        rc_cr4, out_cr4 = run_py(
            cross_reg_script,
            "--repo",
            f"demo={demo_repo}",
            "--baseline",
            str(base_28),
            "--skip-telemetry",
            "--json",
        )
        d_cr4 = json.loads(out_cr4) if rc_cr4 == 0 and out_cr4.strip() else {}
        ref_doc = json.loads(cross_reg_ref.read_text(encoding="utf-8")) if cross_reg_ref.is_file() else {}
        cross_reg_ok = (
            cross_reg_script.is_file()
            and rc_cr1 == 0
            and rc_cr2 == 0
            and d_cr2.get("passed") is True
            and d_cr2.get("baseline_comparisons", [{}])[0].get("state") == "EXACT_HEAD_MATCH"
            and rc_cr3 == 1
            and d_cr3.get("passed") is False
            and any("drifted at identical git_head" in f for f in d_cr3.get("failures", []))
            and rc_cr4 == 0
            and d_cr4.get("passed") is True
            and str(d_cr4.get("baseline_comparisons", [{}])[0].get("state", "")).startswith("WORKTREE_MODIFIED")
            and "antigravity-design" in (ref_doc.get("repositories") or {})
        )

    h28_ok = fail_closed_perm_ok and speedup_12k_ok and cross_reg_ok
    record(
        "H28_telemetry_fail_closed_doc_speedup_and_cross_repo_regression",
        "script_coverage",
        h28_ok,
        f"fail_closed_exit3={fail_closed_perm_ok}, sym_12k_dt={dt_sym:.3f}s (<3.0s, hit={bool(hits_12k)}), cross_reg={cross_reg_ok}",
    )

    # --- H29: Telemetry ephemeral folding, heredoc `-c` immunity, compliant BypassSandbox EPERM, swarm-worker filter & fresh digest reuse ---
    with tempfile.TemporaryDirectory(prefix="agy_eval_h29_") as tmp_h29:
        b29 = Path(tmp_h29)
        brain29 = b29 / "brain"
        out29 = b29 / "reports" / "daily"
        eph_repo = b29 / "ablation_arm1"
        eph_repo.mkdir(parents=True)
        init_git_repo(eph_repo)
        (eph_repo / "app.py").write_text("v = 1\n", encoding="utf-8")
        git_commit_all(eph_repo, "feat: baseline ablation commit")

        # 1) Top-level user session using compliant heredoc containing 'python3 -c' string + compliant Sandbox->BypassSandbox escalation
        u_logs = brain29 / "conv-user-29" / ".system_generated" / "logs"
        u_logs.mkdir(parents=True)
        u_events = [
            {
                "step_index": 0,
                "type": "USER_INPUT",
                "created_at": "2026-12-10T01:00:00Z",
                "content": "<USER_REQUEST>核查消融结果</USER_REQUEST>",
            },
            {
                "step_index": 1,
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-10T01:01:00Z",
                "input_tokens": 1000,
                "cache_read_tokens": 9000,
                "output_tokens": 200,
                "tool_calls": [
                    {
                        "name": "read_file",
                        "args": {"Path": json.dumps(str(CODE_AUDIT_SKILL_DIR / "SKILL.md"))},
                    },
                    {
                        "name": "run_command",
                        "args": {
                            "BypassSandbox": False,
                            "CommandLine": json.dumps("python3 - <<'PY'\npat = 'python3 -c \"bad\"'\nprint(len(pat))\nPY"),
                        },
                    },
                    {
                        "name": "run_command",
                        "args": {"BypassSandbox": False, "CommandLine": json.dumps("git checkout -b feat/a")},
                    },
                ],
            },
            {"step_index": 2, "type": "GENERIC", "created_at": "2026-12-10T01:01:02Z", "content": "Command exited with code 0.\n"},
            {
                "step_index": 3,
                "type": "GENERIC",
                "created_at": "2026-12-10T01:01:03Z",
                "content": "Command exited with code 128.\nCommand output:\nfatal: Operation not permitted",
            },
            {
                "step_index": 4,
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-10T01:01:05Z",
                "input_tokens": 500,
                "cache_read_tokens": 9500,
                "output_tokens": 100,
                "tool_calls": [
                    {"name": "run_command", "args": {"BypassSandbox": True, "CommandLine": json.dumps("git checkout -b feat/a")}},
                    {"name": "run_command", "args": {"BypassSandbox": False, "CommandLine": json.dumps("git fetch origin")}},
                ],
            },
            {"step_index": 5, "type": "GENERIC", "created_at": "2026-12-10T01:01:07Z", "content": "Command exited with code 0.\n"},
            {
                "step_index": 6,
                "type": "GENERIC",
                "created_at": "2026-12-10T01:01:08Z",
                "content": "Command exited with code 255.\nCommand output:\ncannot open FETCH_HEAD: Operation not permitted",
            },
            {
                "step_index": 7,
                "type": "USER_INPUT",
                "created_at": "2026-12-10T01:02:00Z",
                "content": "<USER_REQUEST>不对，分母写错了</USER_REQUEST>",
            },
        ]
        (u_logs / "transcript.jsonl").write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in u_events) + "\n", encoding="utf-8")

        # 2) Swarm worker with 0 user_turns, 12 planner steps & 4 mutated files -> must NOT pollute skill_under_activation
        sw_logs = brain29 / "conv-swarm-worker-29" / ".system_generated" / "logs"
        sw_logs.mkdir(parents=True)
        sw_events = [
            {
                "step_index": idx,
                "type": "PLANNER_RESPONSE",
                "created_at": f"2026-12-10T01:10:{idx:02d}Z",
                "input_tokens": 300,
                "cache_read_tokens": 2700,
                "output_tokens": 80,
                "tool_calls": [{"name": "write_file", "args": {"Path": json.dumps(str(eph_repo / f"mod_{idx % 4}.py"))}}],
            }
            for idx in range(12)
        ]
        (sw_logs / "transcript.jsonl").write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in sw_events) + "\n", encoding="utf-8")

        # Pre-stage run (simulating host 01:55 launchd with --embed-badcase-context)
        rc_pre, out_pre = run_py(
            DAILY_TELEMETRY_SCRIPT,
            "--brain-dir",
            str(brain29),
            "--output-dir",
            str(out29),
            "--now",
            "2026-12-10T17:55:00Z",
            "--embed-badcase-context",
            "--write-digest",
            "--update-watermark",
            "--json",
        )
        d_pre = json.loads(out_pre) if rc_pre == 0 and out_pre.strip() else {}
        s_pre = d_pre.get("summary", {})
        sl_pre = d_pre.get("badcase_slices", {})
        eph_folded_ok = (
            any(p.get("project") == "(ephemeral / tmp workspaces)" and p.get("ephemeral_dir_count") == 1 for p in s_pre.get("per_project", []))
            and d_pre.get("git_fix_pulse") == []
        )
        heredoc_and_eperm_ok = (
            s_pre.get("commands", {}).get("python_dash_c_violations") == 0
            and s_pre.get("commands", {}).get("eperm_hits") == 2
            and s_pre.get("commands", {}).get("eperm_retry_violation_sessions") == 0
        )
        swarm_filter_ok = len(sl_pre.get("skill_and_cache_anomalies", [])) == 0
        embed_ok = bool(d_pre.get("embedded_spot_checks")) and d_pre["embedded_spot_checks"][0].get("reason") == "user_correction"

        # Now lock brain29 (simulating 02:00 sandbox EPERM): fresh digest (<60m) must exit 0; stale digest (+120m) must fail-closed exit 3!
        if os.geteuid() != 0:
            brain29.chmod(0o000)
            try:
                rc_reuse_ok, out_reuse_ok = run_py(
                    DAILY_TELEMETRY_SCRIPT,
                    "--brain-dir",
                    str(brain29),
                    "--output-dir",
                    str(out29),
                    "--now",
                    "2026-12-10T18:00:00Z",
                    "--reuse-fresh-digest-minutes",
                    "60",
                )
                rc_reuse_stale, _ = run_py(
                    DAILY_TELEMETRY_SCRIPT,
                    "--brain-dir",
                    str(brain29),
                    "--output-dir",
                    str(out29),
                    "--now",
                    "2026-12-10T20:05:00Z",
                    "--reuse-fresh-digest-minutes",
                    "60",
                )
            finally:
                brain29.chmod(0o755)
            reuse_gate_ok = rc_reuse_ok == 0 and "Embedded Spot-Check Excerpts" in out_reuse_ok and rc_reuse_stale == 3
        else:
            reuse_gate_ok = True

    h29_ok = rc_pre == 0 and eph_folded_ok and heredoc_and_eperm_ok and swarm_filter_ok and embed_ok and reuse_gate_ok
    record(
        "H29_telemetry_ephemeral_fold_heredoc_eperm_and_fresh_digest_reuse",
        "script_coverage",
        h29_ok,
        (
            f"eph_fold={eph_folded_ok}, heredoc_eperm={heredoc_and_eperm_ok}, "
            f"swarm_filter={swarm_filter_ok}, embed={embed_ok}, reuse_vs_stale_exit3={reuse_gate_ok}"
        ),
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
    return 0 if summary["passed"] == summary["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
