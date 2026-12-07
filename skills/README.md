# Portable Agent Skills Distribution (`~/.agents/skills/` Compatible · v0.7.0)

This directory contains **standalone, cross-agent portable builds** of all skills maintained in [`plugins/`](../plugins), exported automatically by [`scripts/build-portable-skills.py`](../scripts/build-portable-skills.py) for external coding agents (**Claude Code**, **Codex**, **Cursor**, **Gemini CLI**, **Windsurf**, **OpenCode**) and the `npx skills` ecosystem. See [`CHANGELOG.md`](../CHANGELOG.md) for release history.

> [!NOTE]
> **Local Machine Isolation**: On an Antigravity workstation using `./scripts/sync-global.sh`, only `plugins/*` are installed into `~/.gemini/config/plugins/*`. These portable packages are **not** auto-copied into `~/.agents/skills/` locally so Antigravity never mounts duplicate skills.

## Available Skills

| Skill | Domain Source | Capability Summary |
| :--- | :--- | :--- |
| [`agent-data-and-bench-guard`](./agent-data-and-bench-guard/SKILL.md) | `agy-agent-guard` | Dual-layer JSONL/Frontmatter data contracts, causal code/log truncation envelopes (`Rule 3b`), blind-benchmark anti-leakage projection & symlink safety scanner |
| [`code-health-auditor`](./code-health-auditor/SKILL.md) | `agy-project-pilot` | Lean `<=600` LOC codebase risk cartographer (`Ca/Ce` topology, Tarjan cycles, `90d churn × Python nesting complexity`, `Prod ↔ Test` pairing) + native toolchains + anti-complacency paired semantic audit |
| [`doc-truth-reconciler`](./doc-truth-reconciler/SKILL.md) | `agy-project-pilot` | 5-layer AST/Git code-to-documentation truth scanner (`hard_errors` vs `advisories`), 3-way truth triage & `>40KB` TOC synchronization |
| [`repo-bootstrap-and-design`](./repo-bootstrap-and-design/SKILL.md) | `agy-project-pilot` | Zero-mutation workspace preflight, lean `<repo>/AGENTS.md` bootstrap, 0-to-1 5-stage system design, UI/visualization craft, `/swarm` slicing & fact-locked RFCs |
| [`systemic-design-and-remediation`](./systemic-design-and-remediation/SKILL.md) | `agy-project-pilot` | 6-Gate first-principles methodology design, 1-to-N solution architecture, and problem-class root-cause remediation (source-invariant localization, homologous sweep, Two-Tier Determinism & 3D verification) |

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
