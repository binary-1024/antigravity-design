#!/usr/bin/env python3
"""Antigravity Workspace Preflight & Readiness Check (Zero-Mutation).

Audits a project directory for Antigravity best practices:
1. Path safety (spaces / non-ASCII characters that trip unquoted shell runners)
2. Git & worktree state (readiness for `swarm` with `workspace:"share"`)
3. Rule file sizes vs Antigravity's 24,000-byte per-file & ~20,000-token budget
4. Discovered `.agents/` customizations + legacy agent configs to migrate
5. Detected tech stack & fast single-target verification commands
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

PER_FILE_BYTE_LIMIT = 24_000
RECOMMENDED_ROOT_RULE_BYTES = 4_096
AGGREGATE_TOKEN_BUDGET = 20_000


def run_git(cwd: Path, *args: str) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=5,
        )
        return proc.returncode, proc.stdout.strip()
    except Exception as exc:
        return 1, str(exc)


def check_path_safety(root: Path) -> list[str]:
    warnings: list[str] = []
    path_str = str(root)
    if " " in path_str:
        warnings.append(
            f"Workspace path contains spaces ({path_str!r}); unquoted CLI scripts or hooks may fail."
        )
    if not path_str.isascii():
        warnings.append(
            f"Workspace path contains non-ASCII characters ({path_str!r}); some native build tools/subagents may error."
        )
    return warnings


def detect_stack_and_commands(root: Path) -> tuple[list[str], list[str]]:
    stacks: list[str] = []
    cmds: list[str] = []

    pkg_json = root / "package.json"
    if pkg_json.is_file():
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            data = {}
        pm = "pnpm" if (root / "pnpm-lock.yaml").exists() else (
            "yarn" if (root / "yarn.lock").exists() else (
                "bun" if (root / "bun.lockb").exists() or (root / "bun.lock").exists() else "npm"
            )
        )
        stacks.append(f"Node/JS ({pm})")
        scripts = data.get("scripts", {}) if isinstance(data, dict) else {}
        deps = {
            **(data.get("dependencies") or {}),
            **(data.get("devDependencies") or {}),
        } if isinstance(data, dict) else {}

        if "vitest" in deps:
            cmds.append(f"Single test: npx vitest run <file>")
        elif "jest" in deps:
            cmds.append(f"Single test: npx jest <file>")
        elif "test" in scripts:
            cmds.append(f"Test suite:  {pm} test")

        for key in ("typecheck", "check", "lint", "build"):
            if key in scripts:
                run_prefix = f"{pm} run " if pm == "npm" else f"{pm} "
                cmds.append(f"{key.capitalize():12s} {run_prefix}{key}")

    if (root / "pyproject.toml").is_file() or (root / "requirements.txt").is_file():
        stacks.append("Python")
        cmds.append("Single test: pytest <path/to/test_file.py> -q")
        if (root / "ruff.toml").is_file() or (root / "pyproject.toml").is_file():
            cmds.append("Lint/Check:  ruff check .")

    if (root / "go.mod").is_file():
        stacks.append("Go")
        cmds.append("Pkg test:    go test ./path/to/pkg/...")
        cmds.append("Race check:  go test -race ./...")

    if (root / "Cargo.toml").is_file():
        stacks.append("Rust")
        cmds.append("Target test: cargo test <test_name>")
        cmds.append("Fast check:  cargo check --all-targets")

    if (root / "Package.swift").is_file() or list(root.glob("*.xcodeproj")):
        stacks.append("Swift / Apple")
        if (root / "Package.swift").is_file():
            cmds.append("Swift test:  swift test --filter <TargetTests>")

    return stacks, cmds


def audit_rules_and_customizations(root: Path) -> dict:
    rule_files: list[Path] = []
    for name in ("AGENTS.md", "GEMINI.md"):
        p = root / name
        if p.is_file():
            rule_files.append(p)

    for folder_name in (".agents", ".agent", "_agents", "_agent"):
        rules_dir = root / folder_name / "rules"
        if rules_dir.is_dir():
            rule_files.extend(sorted(rules_dir.glob("*.md")))

    skills: list[str] = []
    for folder_name in (".agents", ".agent", "_agents", "_agent"):
        skills_dir = root / folder_name / "skills"
        if skills_dir.is_dir():
            for sk in sorted(skills_dir.glob("*/SKILL.md")):
                skills.append(str(sk.relative_to(root)))

    legacy_configs: list[str] = []
    for candidate in (".cursorrules", ".cursor/rules", "CLAUDE.md", ".claude", ".codex"):
        if (root / candidate).exists():
            legacy_configs.append(candidate)

    rule_stats = []
    total_bytes = 0
    for rf in rule_files:
        size = rf.stat().st_size
        total_bytes += size
        rule_stats.append((str(rf.relative_to(root)), size))

    # Rough conservative estimate: ~3.5 bytes per token across mixed EN/ZH markdown
    est_tokens = int(total_bytes / 3.5)

    return {
        "rule_stats": rule_stats,
        "total_bytes": total_bytes,
        "est_tokens": est_tokens,
        "skills": skills,
        "legacy_configs": legacy_configs,
        "has_hooks": any((root / f / "hooks.json").is_file() for f in (".agents", ".agent")) or (root / "hooks.json").is_file(),
        "has_mcp": any((root / f / "mcp_config.json").is_file() for f in (".agents", ".agent")) or (root / "mcp_config.json").is_file(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Antigravity Workspace Preflight Check")
    parser.add_argument("--root", default=".", help="Workspace root directory (default: current directory)")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    print(f"=== Antigravity Project Preflight: {root.name} ===")
    print(f"Path: {root}\n")

    # 1. Path safety
    path_warnings = check_path_safety(root)
    if path_warnings:
        print("[!] Path Warnings:")
        for w in path_warnings:
            print(f"    - {w}")
    else:
        print("[OK] Path Safety: Clean ASCII path with no spaces.")

    # 2. Git & Swarm readiness
    rc, branch = run_git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if rc == 0:
        _, status_out = run_git(root, "status", "--porcelain")
        dirty_count = len([ln for ln in status_out.splitlines() if ln.strip()])
        _, wt_out = run_git(root, "worktree", "list")
        wt_count = len([ln for ln in wt_out.splitlines() if ln.strip()])
        state_label = "clean" if dirty_count == 0 else f"{dirty_count} modified/untracked entries"
        print(f"[OK] Git Repo: branch={branch}, working_tree={state_label}, worktrees={wt_count}")
        if dirty_count > 0:
            print("    -> Tip: Commit or stash changes before launching multi-author `/swarm` (`workspace:\"share\"`).")
    else:
        print("[!] Git Repo: Not a Git repository (`workspace:\"share\"` / worktree isolation requires VCS).")

    # 3. Stack & Fast Verification
    stacks, cmds = detect_stack_and_commands(root)
    print(f"\n[Stack] {', '.join(stacks) if stacks else 'No standard build manifest detected (docs/data/custom repo)'}")
    if cmds:
        print("[Fast Verification Candidates for Orchestrator / Verifier]")
        for c in cmds:
            print(f"    - {c}")

    # 4. Customizations & Rule Budget
    cust = audit_rules_and_customizations(root)
    print("\n[Antigravity Customizations]")
    if cust["rule_stats"]:
        for rel_path, size in cust["rule_stats"]:
            flag = "OVER 24KB CAP (TRUNCATED!)" if size > PER_FILE_BYTE_LIMIT else (
                "large (>4KB; consider moving runbooks to .agents/skills/)" if size > RECOMMENDED_ROOT_RULE_BYTES else "optimal"
            )
            print(f"    - Rule: {rel_path} ({size} bytes) [{flag}]")
        budget_flag = "OVER BUDGET!" if cust["est_tokens"] > AGGREGATE_TOKEN_BUDGET else "within 20K token budget"
        print(f"    - Aggregate Rules Estimate: ~{cust['est_tokens']} tokens ({budget_flag})")
    else:
        print("    - Rules: None (`AGENTS.md` / `GEMINI.md` missing — run `init_agy_project.py` to save discovery tokens)")

    global_plugin_manifest = Path.home() / ".gemini" / "config" / "plugins" / "agy-project-pilot" / "plugin.json"
    if global_plugin_manifest.is_file():
        try:
            gp_data = json.loads(global_plugin_manifest.read_text(encoding="utf-8", errors="replace"))
            gp_ver = gp_data.get("version", "unknown")
        except Exception:
            gp_ver = "unknown"
        print(f"    - Global Plugin: agy-project-pilot v{gp_ver} (~/.gemini/config/plugins/agy-project-pilot)")

    print(f"    - Workspace Skills ({len(cust['skills'])}): {', '.join(cust['skills']) if cust['skills'] else 'none'}")
    print(f"    - Hooks / MCP Config: hooks={'yes' if cust['has_hooks'] else 'no'}, mcp={'yes' if cust['has_mcp'] else 'no'}")
    if cust["legacy_configs"]:
        print(f"    - Legacy Agent Configs Found: {', '.join(cust['legacy_configs'])} (can import via `migrate-agent-settings` skill)")

    print("\n=== Preflight Complete ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
