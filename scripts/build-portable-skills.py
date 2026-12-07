#!/usr/bin/env python3
"""Build and Verify Standalone Portable Agent Skills (`skills/*`) from `plugins/*`.

Maintains `plugins/<plugin>/skills/<skill>/` as the Single Source of Truth while
producing a 100% self-contained, cross-agent portable distribution under top-level
`skills/<skill>/` for users of `~/.agents/skills/`, `npx skills add`, Claude Code,
Codex, Cursor, Windsurf, or Gemini CLI.

Guarantees:
1. Rewrites Antigravity plugin script paths (`~/.gemini/config/plugins/<p>/skills/<s>/scripts/`)
   to standard Agent Skills paths (`~/.agents/skills/<s>/scripts/`).
2. Adapts Antigravity-only `rules/AGENTS.md` preloading notes so every exported skill
   runs standalone without missing context assumptions.
3. Never writes to `~/.agents/skills/` on the local machine (local deployment is handled
   exclusively for Antigravity plugins via `scripts/sync-global.sh`).

Usage:
  python3 scripts/build-portable-skills.py           # Build/refresh top-level `skills/`
  python3 scripts/build-portable-skills.py --check   # Verify byte-for-byte parity (CI/eval gate)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGINS_ROOT = REPO_ROOT / "plugins"
PORTABLE_SKILLS_ROOT = REPO_ROOT / "skills"

PLUGIN_PATH_RE = re.compile(
    r"~/.gemini/config/plugins/[A-Za-z0-9_-]+/skills/([A-Za-z0-9_-]+)/scripts/"
)

SKIP_NAMES = {"__pycache__", ".DS_Store"}

SKILL_CAPABILITY_SUMMARIES = {
    "repo-bootstrap-and-design": (
        "Zero-mutation workspace preflight, lean `<repo>/AGENTS.md` bootstrap, "
        "0-to-1 5-stage system design, UI/visualization craft, `/swarm` slicing & fact-locked RFCs"
    ),
    "systemic-design-and-remediation": (
        "6-Gate first-principles methodology design, 1-to-N solution architecture, and problem-class "
        "root-cause remediation (source-invariant localization, homologous sweep, Two-Tier Determinism & 3D verification)"
    ),
    "code-health-auditor": (
        "Lean `<=600` LOC codebase risk cartographer (`Ca/Ce` topology, Tarjan cycles, `90d churn × Python nesting complexity`, "
        "`Prod ↔ Test` pairing) + native toolchains + anti-complacency paired semantic audit"
    ),
    "doc-truth-reconciler": (
        "5-layer AST/Git code-to-documentation truth scanner (`hard_errors` vs `advisories`), "
        "3-way truth triage & `>40KB` TOC synchronization"
    ),
    "agent-data-and-bench-guard": (
        "Dual-layer JSONL/Frontmatter data contracts, causal code/log truncation envelopes (`Rule 3b`), "
        "blind-benchmark anti-leakage projection & symlink safety scanner"
    ),
}


def transform_markdown_for_portable(text: str, rel_in_skill: str) -> str:
    out = text
    out = out.replace(
        "- Global install: `~/.gemini/config/plugins/",
        "- Global Agent Skills install: `~/.gemini/config/plugins/",
    )
    out = PLUGIN_PATH_RE.sub(r"~/.agents/skills/\1/scripts/", out)
    out = out.replace("**not** the plugin root", "**not** the skill root")
    out = out.replace(
        "Core routing, pre-commit side-effect checks, sandbox boundaries, and living-doc hygiene are already active in global `rules/AGENTS.md`. This skill provides **only the incremental bootstrap scripts and specialized forward-design SOPs** that should never sit in always-on context.",
        "Standalone repository preflight, lean `AGENTS.md` bootstrapping, and structured architecture/design workflows compatible with any Agent Skills host (`~/.agents/skills/` or `.agents/skills/`).",
    )
    out = out.replace(
        "Core routing, pre-commit side-effect checks, sandbox boundaries, and living-doc hygiene are already active in global `rules/AGENTS.md`. This skill provides **only the incremental 6-Gate Systemic Design & Root-Cause Remediation Protocol** that should never sit in always-on context.",
        "Standalone first-principles methodology design, 1-to-N solution design, and 6-Gate problem-class root-cause remediation workflows compatible with any Agent Skills host (`~/.agents/skills/` or `.agents/skills/`).",
    )
    out = out.replace(
        "without duplicating global `rules/AGENTS.md`",
        "without duplicating global agent rules",
    )
    out = out.replace(
        "general Antigravity CLI/IDE help, ",
        "general host CLI/IDE help, ",
    )
    out = out.replace(
        "for Antigravity product/CLI docs use built-in `antigravity-guide`; for customization precedence use built-in `agy-customizations`; ",
        "",
    )
    if rel_in_skill == "references/project-memory-and-rules.md":
        out = out.replace(
            " *(For Antigravity customization loading priority or `.agents/` formats, consult built-in `agy-customizations`.)*",
            "",
        )
        out = out.replace(
            "Antigravity merges global `~/.gemini/config/plugins/.../rules/AGENTS.md` and workspace `<repo>/AGENTS.md` **by file path**.",
            "Coding agents merge global user-level rules and workspace `<repo>/AGENTS.md` **by file path**.",
        )
    return out


def render_portable_readme(skill_records: list[dict[str, str]], version: str) -> str:
    rows = "\n".join(
        f"| [`{r['skill']}`](./{r['skill']}/SKILL.md) | `{r['plugin']}` | {r['summary']} |"
        for r in skill_records
    )
    return f"""# Portable Agent Skills Distribution (`~/.agents/skills/` Compatible · v{version})

This directory contains **standalone, cross-agent portable builds** of all skills maintained in [`plugins/`](../plugins), exported automatically by [`scripts/build-portable-skills.py`](../scripts/build-portable-skills.py) for external coding agents (**Claude Code**, **Codex**, **Cursor**, **Gemini CLI**, **Windsurf**, **OpenCode**) and the `npx skills` ecosystem. See [`CHANGELOG.md`](../CHANGELOG.md) for release history.

> [!NOTE]
> **Local Machine Isolation**: On an Antigravity workstation using `./scripts/sync-global.sh`, only `plugins/*` are installed into `~/.gemini/config/plugins/*`. These portable packages are **not** auto-copied into `~/.agents/skills/` locally so Antigravity never mounts duplicate skills.

## Available Skills

| Skill | Domain Source | Capability Summary |
| :--- | :--- | :--- |
{rows}

## Optional Installation for Other Agents

```bash
# Option A: Install full suite or a single skill via Open Agent Skills CLI (`npx skills`)
npx skills add binary-1024/antigravity-design -g
npx skills add binary-1024/antigravity-design@code-health-auditor -g

# Option B: Copy any individual skill into `~/.agents/skills/` (or project `.agents/skills/`)
mkdir -p ~/.agents/skills
cp -R skills/code-health-auditor ~/.agents/skills/

# Run zero-dependency stdlib scanners directly from `~/.agents/skills/`
python3 ~/.agents/skills/code-health-auditor/scripts/code_health_scan.py --root .
```
"""


def collect_expected_tree() -> dict[str, tuple[bytes, bool]]:
    """Return `{rel_path_under_skills_dir: (expected_bytes, is_executable)}`."""
    version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    expected: dict[str, tuple[bytes, bool]] = {}
    skill_records: list[dict[str, str]] = []

    plugin_dirs = sorted(p for p in PLUGINS_ROOT.iterdir() if p.is_dir() and (p / "plugin.json").is_file())
    seen_skills: dict[str, str] = {}

    for pdir in plugin_dirs:
        pmanifest = json.loads((pdir / "plugin.json").read_text(encoding="utf-8"))
        pname = pmanifest.get("name", pdir.name)
        sroot = pdir / "skills"
        if not sroot.is_dir():
            continue
        for sdir in sorted(s for s in sroot.iterdir() if s.is_dir() and (s / "SKILL.md").is_file()):
            sname = sdir.name
            if sname in seen_skills:
                raise RuntimeError(f"Duplicate skill name `{sname}` across `{seen_skills[sname]}` and `{pname}`")
            seen_skills[sname] = pname

            skill_md_raw = (sdir / "SKILL.md").read_text(encoding="utf-8")
            first_heading_desc = ""
            for ln in skill_md_raw.splitlines():
                if ln.startswith("# "):
                    first_heading_desc = ln[2:].strip()
                    break
            skill_records.append(
                {
                    "skill": sname,
                    "plugin": pname,
                    "summary": SKILL_CAPABILITY_SUMMARIES.get(sname) or first_heading_desc or sname,
                }
            )

            for src_file in sorted(sdir.rglob("*")):
                if src_file.is_dir():
                    continue
                if any(part in SKIP_NAMES or part.endswith(".pyc") for part in src_file.parts):
                    continue
                rel_in_skill = src_file.relative_to(sdir).as_posix()
                out_rel = f"{sname}/{rel_in_skill}"
                is_exec = src_file.suffix == ".py" and "scripts/" in rel_in_skill

                if src_file.suffix == ".md":
                    transformed = transform_markdown_for_portable(
                        src_file.read_text(encoding="utf-8"),
                        rel_in_skill,
                    )
                    expected[out_rel] = (transformed.encode("utf-8"), False)
                else:
                    expected[out_rel] = (src_file.read_bytes(), is_exec)

    readme_bytes = render_portable_readme(skill_records, version).encode("utf-8")
    expected["README.md"] = (readme_bytes, False)
    return expected


def build_portable() -> int:
    expected = collect_expected_tree()
    stage_root = PORTABLE_SKILLS_ROOT.parent / f".skills.staging.{os.getpid()}"
    old_root = PORTABLE_SKILLS_ROOT.parent / f".skills.old.{os.getpid()}"
    if stage_root.exists():
        shutil.rmtree(stage_root)
    if old_root.exists():
        shutil.rmtree(old_root)
    stage_root.mkdir(parents=True, exist_ok=True)

    for rel_path, (content, is_exec) in sorted(expected.items()):
        dest = stage_root / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        if is_exec:
            dest.chmod(0o755)

    if PORTABLE_SKILLS_ROOT.exists():
        PORTABLE_SKILLS_ROOT.rename(old_root)
    stage_root.rename(PORTABLE_SKILLS_ROOT)
    if old_root.exists():
        shutil.rmtree(old_root)

    skill_count = len({k.split("/")[0] for k in expected if "/" in k})
    print(f"[build-portable-skills] Exported {skill_count} standalone skills ({len(expected)} files) -> {PORTABLE_SKILLS_ROOT}")
    return 0


def check_portable() -> int:
    expected = collect_expected_tree()
    if not PORTABLE_SKILLS_ROOT.is_dir():
        print("[build-portable-skills] FAIL: top-level `skills/` directory is missing.", file=sys.stderr)
        return 1

    actual_files: dict[str, bytes] = {}
    for fp in sorted(PORTABLE_SKILLS_ROOT.rglob("*")):
        if fp.is_dir():
            continue
        if any(part in SKIP_NAMES or part.endswith(".pyc") for part in fp.parts):
            continue
        actual_files[fp.relative_to(PORTABLE_SKILLS_ROOT).as_posix()] = fp.read_bytes()

    errors: list[str] = []
    missing = sorted(set(expected.keys()) - set(actual_files.keys()))
    extra = sorted(set(actual_files.keys()) - set(expected.keys()))
    if missing:
        errors.append(f"missing files in skills/: {missing}")
    if extra:
        errors.append(f"stale extra files in skills/: {extra}")

    for rel_path, (exp_bytes, is_exec) in sorted(expected.items()):
        act_bytes = actual_files.get(rel_path)
        if act_bytes is None:
            continue
        if hashlib.sha256(exp_bytes).hexdigest() != hashlib.sha256(act_bytes).hexdigest():
            errors.append(f"content drift in skills/{rel_path}")
        if is_exec and not os.access(PORTABLE_SKILLS_ROOT / rel_path, os.X_OK):
            errors.append(f"missing +x executable bit on skills/{rel_path}")
        if rel_path.endswith(".md") and rel_path != "README.md":
            txt = act_bytes.decode("utf-8", errors="replace")
            if "~/.gemini/config/plugins/" in txt:
                errors.append(f"leaked Antigravity plugin path in skills/{rel_path}")

    if errors:
        for e in errors:
            print(f"[build-portable-skills] DRIFT: {e}", file=sys.stderr)
        return 1

    skill_count = len({k.split("/")[0] for k in expected if "/" in k})
    print(f"[build-portable-skills] OK: {skill_count} portable skills ({len(expected)} files) 100% synced with plugins/.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build or verify portable ~/.agents/skills/ packages from plugins/")
    parser.add_argument("--check", action="store_true", help="Verify byte-for-byte parity without modifying files")
    args = parser.parse_args()
    return check_portable() if args.check else build_portable()


if __name__ == "__main__":
    sys.exit(main())
