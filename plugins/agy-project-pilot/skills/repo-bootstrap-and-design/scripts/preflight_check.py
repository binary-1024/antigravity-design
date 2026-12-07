#!/usr/bin/env python3
"""Antigravity Workspace Preflight & Readiness Check (Zero-Mutation).

Audits a project directory for deterministic physical facts:
1. Path safety (spaces / non-ASCII characters that trip unquoted shell runners)
2. Git & worktree state (readiness for `swarm` with `workspace:"share"`)
3. Polyglot tech stacks & fast single-target verification commands
4. Non-login zsh `PATH` gaps & live `.venv` execution / sandbox status
5. Workspace + global rule file sizes vs Antigravity's 24KB per-file & 20K-token budget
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
SCAN_IGNORE_DIRS = {
    "node_modules",
    ".git",
    "dist",
    "build",
    "out",
    "coverage",
    ".next",
    ".venv",
    "venv",
    "vendor",
    "third_party",
    "target",
    "__pycache__",
    "_runs",
    ".runs",
    ".run_ledgers",
}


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


def scan_subpackage_jsons(root: Path) -> list[dict]:
    """Scan monorepo subpackage manifests across depths 1..3."""
    found: list[dict] = []
    seen: set[Path] = set()
    for pattern in ("*/package.json", "*/*/package.json", "*/*/*/package.json"):
        for sub_pkg in sorted(root.glob(pattern)):
            if sub_pkg in seen:
                continue
            rel_parts = sub_pkg.relative_to(root).parts[:-1]
            if any(part in SCAN_IGNORE_DIRS or part.startswith(".") for part in rel_parts):
                continue
            seen.add(sub_pkg)
            try:
                data = json.loads(sub_pkg.read_text(encoding="utf-8", errors="replace"))
                if isinstance(data, dict):
                    found.append(data)
            except Exception:
                continue
    return found


def python_tooling_flags(root: Path) -> tuple[bool, bool]:
    """Detect pytest and ruff declarations ignoring comment lines and substring collisions."""
    active_lines: list[str] = []
    for candidate in [root / "pyproject.toml", *sorted(root.glob("requirements*.txt")), root / "setup.cfg"]:
        if candidate.is_file():
            for raw_ln in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
                stripped = raw_ln.strip()
                if stripped and not stripped.startswith("#"):
                    active_lines.append(stripped.lower())
    blob = "\n".join(active_lines)
    has_pytest = (
        bool(re.search(r"\bpytest\b", blob))
        or (root / "pytest.ini").is_file()
        or (root / "conftest.py").is_file()
    )
    has_ruff = (
        bool(re.search(r"\bruff\b", blob))
        or (root / "ruff.toml").is_file()
        or (root / ".ruff.toml").is_file()
    )
    return has_pytest, has_ruff


def detect_make_or_just_targets(root: Path) -> list[tuple[str, str]]:
    discovered: list[tuple[str, str]] = []
    wanted = ("test", "unit-test", "lint", "typecheck", "check", "build", "dev")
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
        targets = {
            m.group(1)
            for m in re.finditer(r"^([A-Za-z0-9_.-]+)(?:\s+[^:\n]+)?\s*:(?!=)", text, re.MULTILINE)
        }
        for t in wanted:
            if t in targets:
                discovered.append((t, f"just {t}"))
    return discovered


def probe_venv_runtime(root: Path) -> tuple[str, str, str]:
    """Probe live `.venv`/`venv` execution.

    Returns `(state, venv_bin_rel, detail)` where `state` is `'ok' | 'blocked' | 'none'`.
    """
    for venv_name in (".venv", "venv"):
        vpy = root / venv_name / "bin" / "python"
        if not (vpy.exists() or vpy.is_symlink()):
            continue
        rel = f"{venv_name}/bin/python"
        if not vpy.exists():
            return (
                "blocked",
                "",
                f"[!] Venv Broken Symlink: `{rel}` target does not exist — use system `python3` / `uv` (do NOT retry `{venv_name}`).",
            )
        try:
            proc = subprocess.run(
                [str(vpy), "-V"],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=8,
            )
            combined = f"{proc.stdout}\n{proc.stderr}".strip()
            if proc.returncode == 0:
                return "ok", f"{venv_name}/bin", f"[OK] Venv Executable: `{rel}` ({combined})"
            if "operation not permitted" in combined.lower() or "permission denied" in combined.lower():
                return (
                    "blocked",
                    "",
                    f"[!] Sandbox EPERM Blocked: `{rel}` returned Operation not permitted / Permission denied "
                    "(zsh often reports exit=127; 0 retries — use sanctioned host `python3` or delegate to parent session).",
                )
            return "blocked", "", f"[!] Venv Exec Failed: `{rel}` exited {proc.returncode} ({combined[:120]})."
        except PermissionError as exc:
            kind = "EPERM" if getattr(exc, "errno", None) == errno.EPERM else "EACCES/PermissionError"
            return (
                "blocked",
                "",
                f"[!] Sandbox EPERM Blocked ({kind}): `{rel}` cannot execute ({exc}; zsh reports exit=127 — "
                "do NOT retry `.venv` wrappers; use sanctioned host `python3` or parent session).",
            )
        except subprocess.TimeoutExpired:
            return (
                "blocked",
                "",
                f"[!] Venv Probe Timeout Blocked: `{rel} -V` hung >8s — fall back to host `python3`.",
            )
        except OSError as exc:
            return "blocked", "", f"[!] Venv OS Exec Blocked: `{rel}` failed ({exc}) — fall back to host `python3`."
    return "none", "", ""


def probe_venv_and_git_sandbox(root: Path, preprobed: tuple[str, str, str] | None = None) -> list[str]:
    """Check current-process `.venv` execution and `.git` writability."""
    notes: list[str] = []
    state, _, detail = preprobed if preprobed is not None else probe_venv_runtime(root)
    if state != "none" and detail:
        notes.append(detail)

    git_dir = root / ".git"
    if git_dir.is_dir() and not os.access(git_dir, os.W_OK):
        notes.append(
            "[!] Read-Only `.git/` Sandbox: `.git/index.lock` writes will fail with `Operation not permitted` — "
            "avoid mutating Git commands or return to permitted parent session."
        )
    return notes


def detect_stack_and_commands(
    root: Path, preprobed_venv: tuple[str, str, str] | None = None
) -> tuple[list[str], list[str]]:
    stacks: list[str] = []
    cmds: list[str] = []
    venv_state, venv_bin, _ = preprobed_venv if preprobed_venv is not None else probe_venv_runtime(root)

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

        sub_pkgs = scan_subpackage_jsons(root) if is_monorepo else []
        sub_deps: dict = {}
        sample_pkg_with_test = None
        for sp in sub_pkgs:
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
        stacks.append(f"Python ({'pytest' if has_pytest else 'unittest'})")
        if has_pytest:
            cmds.append(f"Single test: {pytest_exec} <path/to/test_file.py> -q")
        else:
            cmds.append(f"Single test: {py_exec} -m unittest <tests/test_file.py>")
            cmds.append(f"Test suite:  {py_exec} -m unittest discover -s tests")
        if has_ruff:
            cmds.append(f"Lint/Check:  {ruff_exec} check .")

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

    mk_targets = detect_make_or_just_targets(root)
    if mk_targets:
        if not stacks:
            stacks.append("Makefile / Taskfile")
        for label, cmd_str in mk_targets:
            if label != "dev" and not any(cmd_str in existing for existing in cmds):
                cmds.append(f"Make {label:7s} {cmd_str}")

    return stacks, cmds


def detect_subshell_path_gaps() -> tuple[list[str], list[str]]:
    """Detect developer binaries residing outside minimal non-login PATH (/usr/bin:/bin)."""
    home = Path.home()
    nvm_bins = (
        sorted((home / ".nvm" / "versions" / "node").glob("*/bin"), reverse=True)[:1]
        if (home / ".nvm" / "versions" / "node").is_dir()
        else []
    )
    candidate_dirs = [
        home / ".local" / "bin",
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        Path("/usr/local/go/bin"),
        home / ".cargo" / "bin",
        home / ".bun" / "bin",
        home / "Library" / "pnpm",
        home / ".local" / "share" / "mise" / "shims",
        home / ".asdf" / "shims",
        home / ".pyenv" / "shims",
        home / ".volta" / "bin",
        *nvm_bins,
    ]
    base_dirs = {Path("/usr/bin"), Path("/bin"), Path("/usr/sbin"), Path("/sbin")}
    key_bins = ("rg", "uv", "node", "pnpm", "npx", "bun", "go", "cargo", "just")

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


def audit_rules_and_customizations(root: Path) -> dict:
    rule_files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in sorted(dirnames) if d not in SCAN_IGNORE_DIRS and not (d.startswith(".") and d not in {".agents", ".agent", "_agents", "_agent"})
        ]
        curr = Path(dirpath)
        rel_dir = curr.relative_to(root)
        if rel_dir.parts and rel_dir.parts[0] in {".agents", ".agent", "_agents", "_agent"}:
            continue
        for name in ("AGENTS.md", "GEMINI.md"):
            if name in filenames and (curr / name).is_file():
                # Skip plugin bundle source files inside plugin-authoring repos
                if "plugins" in rel_dir.parts and "rules" in rel_dir.parts:
                    continue
                rule_files.append(curr / name)

    for folder_name in (".agents", ".agent", "_agents", "_agent"):
        rules_dir = root / folder_name / "rules"
        if rules_dir.is_dir():
            rule_files.extend(sorted(rules_dir.glob("*.md")))

    global_rule_bytes = 0
    cfg_root = Path.home() / ".gemini" / "config"
    if cfg_root.is_dir():
        for name in ("AGENTS.md", "GEMINI.md"):
            gp = cfg_root / name
            if gp.is_file():
                global_rule_bytes += gp.stat().st_size
        if (cfg_root / "rules").is_dir():
            for gr in (cfg_root / "rules").glob("*.md"):
                global_rule_bytes += gr.stat().st_size
        if (cfg_root / "plugins").is_dir():
            for pdir in sorted((cfg_root / "plugins").iterdir()):
                if not pdir.is_dir():
                    continue
                pmanifest = pdir / "plugin.json"
                if pmanifest.is_file():
                    try:
                        pdata = json.loads(pmanifest.read_text(encoding="utf-8", errors="replace"))
                        if isinstance(pdata, dict) and pdata.get("disabled"):
                            continue
                    except (OSError, ValueError):
                        pass
                prules = pdir / "rules"
                if prules.is_dir():
                    for pr in prules.glob("*.md"):
                        global_rule_bytes += pr.stat().st_size

    skills: list[str] = []
    seen_skills: set[str] = set()
    for folder_name in (".agents", ".agent", "_agents", "_agent"):
        skills_dir = root / folder_name / "skills"
        if skills_dir.is_dir():
            for sk in sorted(skills_dir.glob("*/SKILL.md")):
                rel_sk = str(sk.relative_to(root))
                if rel_sk not in seen_skills:
                    seen_skills.add(rel_sk)
                    skills.append(rel_sk)
        skills_cfg = root / folder_name / "skills.json"
        if skills_cfg.is_file():
            try:
                cfg_data = json.loads(skills_cfg.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                cfg_data = {}
            for entry in (cfg_data.get("entries") or []) if isinstance(cfg_data, dict) else []:
                raw_entry_path = entry.get("path") if isinstance(entry, dict) else None
                if isinstance(raw_entry_path, str) and raw_entry_path.strip():
                    ep = Path(raw_entry_path).expanduser()
                    target_dir = ep if ep.is_absolute() else (root / ep)
                    if target_dir.is_dir():
                        for sk in sorted(target_dir.glob("*/SKILL.md")):
                            rel_sk = str(sk.relative_to(root)) if sk.is_relative_to(root) else str(sk)
                            if rel_sk not in seen_skills:
                                seen_skills.add(rel_sk)
                                skills.append(rel_sk)

    legacy_configs: list[str] = []
    for candidate in (".cursorrules", ".cursor/rules", "CLAUDE.md", ".claude", ".codex"):
        if (root / candidate).exists():
            legacy_configs.append(candidate)

    rule_stats = []
    workspace_bytes = 0
    for rf in rule_files:
        size = rf.stat().st_size
        workspace_bytes += size
        rule_stats.append((str(rf.relative_to(root)), size))

    combined_bytes = workspace_bytes + global_rule_bytes
    est_tokens = int(combined_bytes / 3.5)

    return {
        "rule_stats": rule_stats,
        "workspace_bytes": workspace_bytes,
        "global_rule_bytes": global_rule_bytes,
        "total_bytes": combined_bytes,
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

    if not Path(args.root).is_dir():
        print(f"[preflight_check] Error: directory not found: {args.root}", file=sys.stderr)
        return 2
    root = Path(args.root).resolve()
    print(f"=== Antigravity Project Preflight: {root.name} ===")
    print(f"Path: {root}\n")

    path_warnings = check_path_safety(root)
    if path_warnings:
        print("[!] Path Warnings:")
        for w in path_warnings:
            print(f"    - {w}")
    else:
        print("[OK] Path Safety: Clean ASCII path with no spaces.")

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

    venv_probe = probe_venv_runtime(root)
    stacks, cmds = detect_stack_and_commands(root, preprobed_venv=venv_probe)
    print(f"\n[Stack] {', '.join(stacks) if stacks else 'No standard build manifest detected (docs/data/custom repo)'}")
    if cmds:
        print("[Fast Verification Candidates]")
        for c in cmds:
            print(f"    - {c}")
    data_plane_dirs = [
        d for d in ("benchmarks", "vulhub_benchmarks", "field_trials", "corpus", "case_docs", "datasets")
        if (root / d).exists()
    ]
    if data_plane_dirs:
        print(
            f"[Agent Data & Benchmark Plane] Detected {', '.join(data_plane_dirs)} -> "
            "consider running `agent_data_bench_scan.py --root .` (`agent-data-and-bench-guard`)."
        )

    needed_dirs, found_tools = detect_subshell_path_gaps()
    if needed_dirs:
        export_stmt = f'export PATH="{":".join(needed_dirs)}:$PATH"'
        print("\n[Subshell PATH] Extra directories required in non-login zsh:")
        print(f"    - Detected tools: {', '.join(found_tools)}")
        print(f"    - Recommended prefix: {export_stmt}")

    sandbox_notes = probe_venv_and_git_sandbox(root, preprobed=venv_probe)
    if sandbox_notes:
        print("\n[Current-Session Runtime & Sandbox Probe]")
        for sn in sandbox_notes:
            print(f"    - {sn}")

    cust = audit_rules_and_customizations(root)
    print("\n[Antigravity Customizations & Budget]")
    if cust["rule_stats"]:
        for rel_path, size in cust["rule_stats"]:
            flag = "OVER 24KB CAP (TRUNCATED!)" if size > PER_FILE_BYTE_LIMIT else (
                "large (>4KB; move runbooks to .agents/skills/)" if size > RECOMMENDED_ROOT_RULE_BYTES else "optimal"
            )
            print(f"    - Workspace Rule: {rel_path} ({size} bytes) [{flag}]")
    else:
        print("    - Workspace Rules: None (`AGENTS.md` / `GEMINI.md` missing — run `init_agy_project.py` to record fast test commands)")

    budget_flag = "OVER BUDGET!" if cust["est_tokens"] > AGGREGATE_TOKEN_BUDGET else "within 20K token budget"
    print(
        f"    - Combined Always-On Budget (workspace {cust['workspace_bytes']}B + global {cust['global_rule_bytes']}B): "
        f"~{cust['est_tokens']} tokens ({budget_flag})"
    )

    for plugin_slug in ("agy-project-pilot", "agy-agent-guard"):
        global_plugin_manifest = Path.home() / ".gemini" / "config" / "plugins" / plugin_slug / "plugin.json"
        if global_plugin_manifest.is_file():
            try:
                gp_data = json.loads(global_plugin_manifest.read_text(encoding="utf-8", errors="replace"))
                gp_ver = gp_data.get("version", "unknown")
            except Exception:
                gp_ver = "unknown"
            print(f"    - Global Plugin: {plugin_slug} v{gp_ver} (~/.gemini/config/plugins/{plugin_slug})")

    print(f"    - Workspace Skills ({len(cust['skills'])}): {', '.join(cust['skills']) if cust['skills'] else 'none'}")
    print(f"    - Hooks / MCP Config: hooks={'yes' if cust['has_hooks'] else 'no'}, mcp={'yes' if cust['has_mcp'] else 'no'}")
    if cust["legacy_configs"]:
        print(f"    - Legacy Agent Configs Found: {', '.join(cust['legacy_configs'])} (fold project-specific rules into `AGENTS.md` or use `migrate-agent-settings`)")

    print("\n=== Preflight Complete ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
