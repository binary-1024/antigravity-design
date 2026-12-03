# Product-Grade UI, Visualization & Figma Craft Guide

Load this runbook **ONLY** when designing frontend interfaces, high-cardinality/deep-graph visualizations, inline HTML widgets, or Figma screens.

---

## 1. Pre-Design 4-State Scale Matrix (Plan Before Drawing)

Avoid toy-data layouts by accounting for **4 production states** upfront:

1. **Empty / Onboarding / Pending**: Clear first-run guidance and progressive loading feedback.
2. **Positive & Negative Evidence Verdict**: Show both *matched/succeeded* paths and *rejected/blocked* reasons with direct visual proof at a glance.
3. **High-Cardinality / Multi-Queue State**: Handle `100+` items, concurrent background tasks, filtering, and batch triage without table overflow.
4. **Deep-Topology State (`15–30+` Hops)**: Collapse pass-through nodes, group stages semantically, or provide breadcrumb/minimap anchoring rather than horizontal scroll mazes.

---

## 2. Anti-"AI Template" Visual Craft & Theme Hygiene

- **No KPI Stat-Card Stacking**: Lead with the primary user question ("What happened, why, and where?") rather than rows of generic metric boxes.
- **Zero Click-Maze for Core Spine**: Surface the end-to-end causal chain immediately; reserve accordions/drawers for raw payload logs.
- **3-Second Signal Rule**: Cut decorative gauges or charts that require a paragraph of legend to decode.
- **Context-Aware Theme Tokens (Zero Hardcoded Dark-Mode Breakage)**:
  - **Host-Embedded HTML Widgets / Artifacts (`generative_ui`) & Multi-Theme Apps**: **NEVER** hardcode light/dark background or text hex values; bind strictly to semantic CSS variables (`var(--background)`, `var(--card)`, `var(--foreground)`, `var(--muted-foreground)`, `var(--border)`) so light and dark themes adapt automatically.
  - **Standalone Light-Only Web Prototypes / Figma Mockups**: Avoid stark `#000000` blocks; pair calibrated neutral slates (`#0F172A` / `#334155` on `#F8FAFC` / `#FFFFFF`) with high-saturation accents reserved strictly for semantic states.

---

## 3. Divergent Exploration -> Live Visual Verification

1. **Structurally Distinct Drafts**: When exploring multiple options, vary spatial topology (*Split Master-Detail* vs *Vertical Storyboard* vs *Canvas + Synchronized Inspector*) — never mere color swaps.
2. **Preserve Approved Domain Widgets**: Carry proven custom views forward intact during productization instead of regressing to generic tables.
3. **Live Browser Check**: Start the preview server (`IsDaemon: true`), verify HTTP 200 readiness, then delegate visual/overflow inspection to `browser`.
