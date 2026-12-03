# Repo-Specific `AGENTS.md` & Fact-Locked Spec Pipeline

Load this runbook **ONLY** when curating a repository's `AGENTS.md` boundaries or authoring a **large (`3+` source files or `3,000+` words) fact-locked technical spec / RFC**. *(For Antigravity customization loading priority or `.agents/` formats, consult built-in `agy-customizations`.)*

---

## 1. Single-Source `AGENTS.md` Rule (Zero Global Duplication)

Antigravity merges global `~/.gemini/config/plugins/.../rules/AGENTS.md` and workspace `<repo>/AGENTS.md` **by file path**. Copying global workflow rules into `<repo>/AGENTS.md` causes **double token injection every turn** and **cross-version drift**.

Keep `<repo>/AGENTS.md` **under `2–3 KB`** (plain Markdown, **no YAML frontmatter**) containing **ONLY repository-specific physical facts**:
1. **Repository Map**: Key source, config, and test directories (`src/`, `packages/`, `tests/`).
2. **Environment & Fast Verification Commands**:
   - Required non-login subshell `export PATH="..."` and `.venv/bin` runner prefix (or sandbox `EPERM` fallback note).
   - Exact **single-file test**, **typecheck/lint**, **full suite**, and **dev server** commands across all repo stacks.
3. **Repo-Specific Domain Constraints**: Database migration locks, generated code paths never to hand-edit, or legacy conventions migrated from `.cursorrules` / `CLAUDE.md`.

---

## 2. Four-Stage Fact-Locked Spec Pipeline (`3+` Sources or `3,000+` Words Only)

> **Scope Gate**: For short specs from `1–2` small files, write directly with `file:line` citations and `TODO(confirm)` / `【待补】` placeholders (zero extra folders). Use `init_agy_project.py --with-spec-dir <topic>` **only** for multi-source (`3+` files) or long-form (`3,000+` words) specs to decouple **fact extraction** from **prose generation** ($P(\text{draft}\mid\text{facts})\cdot P(\text{facts}\mid\text{sources})$):

```text
docs/spec-<topic>/
├── 00-brief.md          # Goal, audience, scope boundaries, non-goals
├── 01-sources/          # Code excerpts, benchmark outputs, upstream docs
├── 02-notes/facts.md    # Verified facts ONLY, each tagged [file:line] or [doc:section]; contradictions listed explicitly
├── 03-outline.md        # Section plan mapped to exact facts.md IDs + open questions
├── 04-drafts/           # Section drafts citing ONLY 02-notes/facts.md
├── 05-reviews/          # Independent read-only citation audit (round1.md)
└── style-guide.md       # Target prose sample + banned AI filler patterns
```

1. **Align Outline (`00-brief.md` + `03-outline.md`)**: Lock scope and non-goals via 1 blocking question at a time.
2. **Extract Ground Truth (`02-notes/facts.md`)**: Record verified facts with `file:line` citations; zero speculation.
3. **Draft from Facts (`04-drafts/`)**: Emit `【待确认/TODO: <missing fact>】` wherever evidence is absent — never invent numbers, SLAs, or APIs.
4. **Independent Read-Only Audit (`05-reviews/`)**: Verify every claim in `04-drafts/` against `02-notes/facts.md` in a separate read-only `research` subagent without mutating the draft directly.
