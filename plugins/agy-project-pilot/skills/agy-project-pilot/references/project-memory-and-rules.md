# Project Memory, `AGENTS.md` Budget & Anti-Hallucination Pipelines

Antigravity becomes dramatically faster and cheaper when project conventions live on disk instead of being re-discovered on every conversation turn.

---

## 1. Customization Architecture & Context Budget

Choose the right persistence layer so you never blow the context budget:

| Layer | Path | Scope & Loading | Hard Budget / Best Practice |
| :--- | :--- | :--- | :--- |
| **Directory / Repo Rules** | `AGENTS.md` or `GEMINI.md` | Always loaded when working in that directory or its children (hierarchical walk up to repo root) | **24,000 bytes max per file**; **20,000 tokens aggregate** across always-on rules. Keep root `AGENTS.md` **under 3–4 KB**! *(No YAML frontmatter in standalone `AGENTS.md`/`GEMINI.md`.)* |
| **Scoped Rules** | `.agents/rules/*.md` | Workspace-level rules (supports `always_on` or `model_decision` triggers) | Use `trigger: model_decision` for domain-specific rules (e.g. DB migrations, i18n) |
| **Workspace Skills** | `.agents/skills/<name>/SKILL.md` | **Progressive disclosure**: only `name` + `description` loaded by default; full body loaded on demand | Best place for multi-step runbooks, deployment SOPs, templates, and helper scripts |
| **Global Config** | `~/.gemini/config/` | Machine-wide across all workspaces | Personal preferences (e.g. response language, personal skills) |
| **Hooks & MCP** | `hooks.json` / `mcp_config.json` | Lifecycle scripts / external tool integrations | Use hooks for deterministic pre/post checks; MCP for external systems |

### Loading Precedence (Highest -> Lowest)
1. Workspace Project (`.agents/`, `AGENTS.md`, `GEMINI.md`)
2. Workspace Declared JSON (`skills.json`, `plugins.json`)
3. Global Discovery (`~/.gemini/config/`)
4. Built-in Customizations
5. Global Declared JSON

---

## 2. High-Leverage `AGENTS.md` Design (Orchestrator-Optimized)

Why a crisp `AGENTS.md` saves ~20%+ quota:
Without `AGENTS.md`, every new conversation (and every fresh Swarm worker!) wastes 3–8 tool calls guessing package managers, test flags, and directory layout.

### Essential Sections for `AGENTS.md` (Keep < 120 lines)
1. **Tech Stack & Entrypoints**: 3–6 bullets mapping key directories (`src/api`, `src/db`, `tests/`).
2. **Fast Verification Commands** *(Most Important!)*:
   - Single-file test command (e.g. `npx vitest run <path>` or `pytest <path> -q`)
   - Typecheck / lint command (e.g. `npm run typecheck`)
   - Full suite command
3. **Architecture & Safety Invariants**:
   - Forbidden operations (e.g. "Never edit generated migrations", "Never drop columns without backup migration", "Never delete test assertions").
   - Code conventions that differ from framework defaults.
4. **Communication & Workflow Preferences**:
   - Preferred language (e.g. respond in Chinese, keep code comments/identifiers in English).

Use [init_agy_project.py](../scripts/init_agy_project.py) (`python3 ~/.gemini/config/plugins/agy-project-pilot/skills/agy-project-pilot/scripts/init_agy_project.py --target .`) to auto-detect stack commands and scaffold a clean `AGENTS.md`.

---

## 3. Fact-Locked Pipeline for Large Technical Specs, RFCs & Long-Form Docs

> **Scope Gate**: Use this full 4-stage `facts.md` folder pipeline **only** for multi-source (3+ input files) or long-form (3,000+ words) specs/books. For short specs derived from 1–2 small source files, write the output document directly with exact `file:line` citations and `TODO(confirm)` / `【待补】` placeholders — do not create intermediate `facts.md` files or run preflight scripts.

High-capability models (including Gemini 4 Argon / Pro-class models) can sound authoritative while fabricating citations or edge-case behavior when source material is missing. Never draft 5,000+ word RFCs, architecture docs, or books in a single freeform chat turn.

### Standard Disk Layout (Works in Both `Software Engineering` & `Knowledge Work` Layouts)

```text
docs/spec-<topic>/
├── 00-brief.md          # Goal, target audience, scope boundaries, non-goals
├── 01-sources/          # Raw code excerpts, benchmark logs, upstream docs, PDFs
├── 02-notes/
│   └── facts.md         # Verified facts ONLY, each tagged with [file:line] or [source:page]
├── 03-outline.md        # Section plan, mapped facts per section, open questions
├── 04-drafts/           # Section-by-section drafts (sec01.md, sec02.md...)
├── 05-reviews/          # Independent read-only review findings (round1.md)
└── style-guide.md       # Tone, golden sample paragraph, banned AI cliches
```

### Four-Stage Anti-Hallucination Execution Loop

1. **Stage 1 — Interview & Outline (`/plan /grill-me` mindset)**:
   - Ask 1 high-impact clarifying question at a time until scope and trade-offs are locked; write `03-outline.md`.
2. **Stage 2 — Fact Extraction Before Drafting**:
   - Read `01-sources/` (and codebase files) into `02-notes/facts.md` with exact `file:line` or document page citations. Explicitly list contradictions across sources. Add zero speculation.
3. **Stage 3 — Source-Locked Section Drafting**:
   - Draft each section into `04-drafts/` citing **only** `02-notes/facts.md`.
   - **Mandatory Placeholder Rule**: Whenever evidence or data is missing, emit `【待确认/TODO: <exact missing fact>】` — never invent numbers, APIs, or citations.
   - Match the concrete sample prose in `style-guide.md` (avoid repetitive "不是 A 而是 B" contrasts, excessive em-dash asides, forced 3-bullet symmetry, and empty motivational endings).
4. **Stage 4 — Read-Only Verification Pass**:
   - Use a separate subagent or `/swarm` read-only reviewer (ideally cross-model when requested by the user) to verify every citation against `02-notes/facts.md` and `01-sources/`, writing defects to `05-reviews/round1.md` **without directly mutating the draft**.
