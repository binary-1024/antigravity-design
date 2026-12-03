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
import errno
import json
import os
import re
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


def _scan_subpackage_jsons(root: Path) -> list[dict]:
    found: list[dict] = []
    ignore = {"node_modules", ".git", "dist", "build", ".next"}
    for sub_pkg in sorted(root.glob("*/*/package.json")):
        if any(part in ignore or part.startswith(".") for part in sub_pkg.relative_to(root).parts):
            continue
        try:
            found.append(json.loads(sub_pkg.read_text(encoding="utf-8", errors="replace")))
        except Exception:
            continue
    return found


def _python_tooling_flags(root: Path) -> tuple[bool, bool]:
    blob_parts: list[str] = []
    for candidate in [root / "pyproject.toml", *sorted(root.glob("requirements*.txt")), root / "setup.cfg"]:
        if candidate.is_file():
            blob_parts.append(candidate.read_text(encoding="utf-8", errors="replace").lower())
    blob = "\n".join(blob_parts)
    has_pytest = ("pytest" in blob) or (root / "pytest.ini").is_file() or (root / "conftest.py").is_file()
    has_ruff = ("ruff" in blob) or (root / "ruff.toml").is_file() or (root / ".ruff.toml").is_file()
    return has_pytest, has_ruff


def _detect_make_or_just_targets(root: Path) -> list[tuple[str, str]]:
    discovered: list[tuple[str, str]] = []
    wanted = ("test", "unit-test", "lint", "typecheck", "check", "build")
    for mk_name in ("Makefile", "GNUmakefile"):
        mk = root / mk_name
        if mk.is_file():
            text = mk.read_text(encoding="utf-8", errors="replace")
            targets = {m.group(1) for m in re.finditer(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", text, re.MULTILINE)}
            for t in wanted:
                if t in targets:
                    discovered.append((t, f"make {t}"))
            break
    just = root / "justfile"
    if just.is_file():
        text = just.read_text(encoding="utf-8", errors="replace")
        targets = {m.group(1) for m in re.finditer(r"^([A-Za-z0-9_.-]+)\s*:", text, re.MULTILINE)}
        for t in wanted:
            if t in targets:
                discovered.append((t, f"just {t}"))
    return discovered


def detect_stack_and_commands(root: Path) -> tuple[list[str], list[str]]:
    stacks: list[str] = []
    cmds: list[str] = []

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
        is_monorepo = is_pnpm_ws or bool(isinstance(data, dict) and data.get("workspaces")) or (root / "turbo.json").is_file()
        stacks.append(f"Node/JS ({pm}{', monorepo' if is_monorepo else ''})")
        scripts = data.get("scripts", {}) if isinstance(data, dict) else {}
        deps = {
            **(data.get("dependencies") or {}),
            **(data.get("devDependencies") or {}),
        } if isinstance(data, dict) else {}

        sub_pkgs = _scan_subpackage_jsons(root) if is_monorepo else []
        sub_deps: dict = {}
        sample_pkg_with_test = None
        for sp in sub_pkgs:
            if isinstance(sp, dict):
                sub_deps.update(sp.get("dependencies") or {})
                sub_deps.update(sp.get("devDependencies") or {})
                if not sample_pkg_with_test and isinstance(sp.get("scripts"), dict) and "test" in sp["scripts"]:
                    sample_pkg_with_test = sp.get("name")

        all_deps = {**sub_deps, **deps}
        if "vitest" in all_deps:
            cmds.append("Single test: npx vitest run <file>")
        elif "jest" in all_deps:
            cmds.append("Single test: npx jest <file>")
        elif "test" in scripts:
            cmds.append(f"Test suite:  {pm} test")

        if is_monorepo and sample_pkg_with_test and pm == "pnpm":
            cmds.append(f"Pkg test:    pnpm --filter {sample_pkg_with_test} test")

        for key in ("typecheck", "check", "lint", "build"):
            if key in scripts:
                run_prefix = f"{pm} run " if pm == "npm" else f"{pm} "
                cmds.append(f"{key.capitalize():12s} {run_prefix}{key}")

    py_files_exist = (
        (root / "pyproject.toml").is_file()
        or bool(list(root.glob("requirements*.txt")))
        or (root / "tests").is_dir()
    )
    if py_files_exist and (
        (root / "pyproject.toml").is_file()
        or bool(list(root.glob("requirements*.txt")))
        or bool(list((root / "tests").glob("test_*.py")) if (root / "tests").is_dir() else [])
    ):
        has_pytest, has_ruff = _python_tooling_flags(root)
        stacks.append(f"Python ({'pytest' if has_pytest else 'unittest'})")
        if has_pytest:
            cmds.append("Single test: pytest <path/to/test_file.py> -q")
        else:
            cmds.append("Single test: python3 -m unittest <tests/test_file.py>")
            cmds.append("Test suite:  python3 -m unittest discover -s tests")
        if has_ruff:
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

    mk_targets = _detect_make_or_just_targets(root)
    if mk_targets:
        if not stacks:
            stacks.append("Makefile / Taskfile")
        for label, cmd_str in mk_targets:
            if not any(cmd_str in existing for existing in cmds):
                cmds.append(f"Make {label:7s} {cmd_str}")

    return stacks, cmds


def detect_subshell_path_gaps() -> tuple[list[str], list[str]]:
    """Detect developer binaries residing outside minimal non-login PATH (/usr/bin:/bin)."""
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
    key_bins = ("rg", "uv", "node", "pnpm", "npx", "go", "cargo", "just")

    needed_dirs: list[str] = []
    found_tools: list[str] = []

    for b in key_bins:
        if any((bd / b).is_file() for bd in base_dirs):
            continue
        for cd in candidate_dirs:
            if (cd / b).is_file():
                pretty_dir = str(cd).replace(str(home), "$HOME")
                if pretty_dir not in needed_dirs:
                    needed_dirs.append(pretty_dir)
                found_tools.append(f"{b} ({pretty_dir}/{b})")
                break

    return needed_dirs, found_tools


def probe_venv_and_git_sandbox(root: Path) -> list[str]:
    """Distinguish missing .venv vs macOS sandbox/volume EPERM (exit=127) & read-only .git."""
    notes: list[str] = []
    for venv_name in (".venv", "venv"):
        vpy = root / venv_name / "bin" / "python"
        if not (vpy.exists() or vpy.is_symlink()):
            continue
        rel = f"{venv_name}/bin/python"
        if not vpy.exists():
            notes.append(f"[!] Venv Broken Symlink: `{rel}` target does not exist — use system `python3` / `uv`.")
            continue
        try:
            proc = subprocess.run(
                [str(vpy), "-V"],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=3,
            )
            combined = f"{proc.stdout}\n{proc.stderr}".strip()
            if proc.returncode == 0:
                notes.append(f"[OK] Venv Executable: `{rel}` ({combined})")
            elif "operation not permitted" in combined.lower() or "permission denied" in combined.lower():
                notes.append(
                    f"[!] Sandbox EPERM Blocked: `{rel}` returned Operation not permitted / Permission denied "
                    "(zsh often reports exit=127; 0 retries — use sanctioned host `python3` or delegate to parent session)."
                )
            else:
                notes.append(f"[!] Venv Exec Failed: `{rel}` exited {proc.returncode} ({combined[:120]}).")
        except PermissionError as exc:
            kind = "EPERM" if getattr(exc, "errno", None) == errno.EPERM else "PermissionError"
            notes.append(
                f"[!] Sandbox {kind} Blocked: `{rel}` cannot execute ({exc}; zsh reports exit=127 — "
                "do NOT retry `.venv` wrappers; use sanctioned host `python3` or parent session)."
            )
        except OSError as exc:
            notes.append(f"[!] Venv OS Exec Error: `{rel}` failed ({exc}) — fall back to host `python3`.")

    git_dir = root / ".git"
    if git_dir.is_dir() and not os.access(git_dir, os.W_OK):
        notes.append(
            "[!] Read-Only `.git/` Sandbox: `.git/index.lock` writes will fail with `Operation not permitted` — "
            "avoid mutating Git commands or return to permitted parent session."
        )
    return notes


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

    # 3b. Non-login Subshell PATH Gaps
    needed_dirs, found_tools = detect_subshell_path_gaps()
    if needed_dirs:
        export_stmt = f'export PATH="{":".join(needed_dirs)}:$PATH"'
        print("\n[Subshell PATH] Extra directories required in non-login zsh:")
        print(f"    - Detected tools: {', '.join(found_tools)}")
        print(f"    - Recommended prefix: {export_stmt}")

    # 3c. Venv Execution & Git Lock Sandbox Probe
    sandbox_notes = probe_venv_and_git_sandbox(root)
    if sandbox_notes:
        print("\n[Sandbox & Runtime Exec Probe]")
        for sn in sandbox_notes:
            print(f"    - {sn}")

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
