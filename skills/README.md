# Portable Agent Skills Distribution (`~/.agents/skills/` Compatible · v0.5.0)

This directory contains **standalone, cross-agent portable builds** of all skills maintained in [`plugins/`](../plugins), exported automatically by [`scripts/build-portable-skills.py`](../scripts/build-portable-skills.py) for external coding agents (**Claude Code**, **Codex**, **Cursor**, **Gemini CLI**, **Windsurf**, **OpenCode**) and the `npx skills` ecosystem.

> [!NOTE]
> **Local Machine Isolation**: On an Antigravity workstation using `./scripts/sync-global.sh`, only `plugins/*` are installed into `~/.gemini/config/plugins/*`. These portable packages are **not** auto-copied into `~/.agents/skills/` locally so Antigravity never mounts duplicate skills.

## Available Skills

| Skill | Domain Source | Capability Summary |
| :--- | :--- | :--- |
| [`agent-data-and-bench-guard`](./agent-data-and-bench-guard/SKILL.md) | `agy-agent-guard` | Agent Data Contracts & Benchmark Guard (`agent-data-and-bench-guard`) |
| [`code-health-auditor`](./code-health-auditor/SKILL.md) | `agy-project-pilot` | Codebase Health, Topology & Test Auditor (`code-health-auditor`) |
| [`doc-truth-reconciler`](./doc-truth-reconciler/SKILL.md) | `agy-project-pilot` | Documentation Truth Reconciler & GC (`doc-truth-reconciler`) |
| [`repo-bootstrap-and-design`](./repo-bootstrap-and-design/SKILL.md) | `agy-project-pilot` | Repo Bootstrap & Design Workflows (`repo-bootstrap-and-design`) |

## Optional Installation for Other Agents

```bash
# Option A: Install via Open Agent Skills CLI (`npx skills`)
npx skills add binary-1024/antigravity-design@code-health-auditor -g

# Option B: Copy any individual skill into `~/.agents/skills/` (or project `.agents/skills/`)
mkdir -p ~/.agents/skills
cp -R skills/code-health-auditor ~/.agents/skills/
```
