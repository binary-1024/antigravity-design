# Product-Grade UI, Visualization & Figma Craft Guide

Load this runbook **ONLY** when designing frontend interfaces, interactive visualizations, HTML/Canvas prototypes, or Figma screens/diagrams.

---

## 1. Pre-Design State & Scale Matrix (Mandatory Before Drawing)

Most UI rewrites fail because they only design for a single toy example. Before generating layouts in Figma or code, explicitly account for **4 real-world states**:

1. **Empty / Onboarding / Pending State**: How a brand-new task or empty queue guides the user cleanly.
2. **Single-Item Happy Path & Negative Verdict**: Both positive results (e.g. reachable path found) AND convincing negative proof (e.g. *why* a target is unreachable/blocked, shown with clear visual evidence at a glance).
3. **High-Cardinality / Multi-Task Production State**: Full inventory views (e.g. entire SBOM / 100+ items), concurrent/historical multi-task queues, filtering, and triage batching.
4. **Deep-Hierarchy / Extreme-Topology State**: What happens when a call graph, trace, or tree has **15–30+ hops** instead of 4? (Use semantic stage grouping, minimap/breadcrumb anchoring, or collapsible intermediate pass-through nodes rather than overflowing horizontal boxes.)

---

## 2. Anti-"AI Template" Visual Craft Rules

Eliminate generic "industrial SaaS boilerplate" and "AI-generated dashboard" aesthetics:

- **No KPI Stat-Card Stacking**: Do not top-load pages with rows of generic bordered metric rectangles. Lead with **visual hierarchy and narrative flow** — let the primary user question ("What is the conclusion, why, and where in the code?") drive spatial weight.
- **Zero Click-Maze for Core Insights**: Never hide the core reasoning path or causal chain inside tiny horizontal filmstrips or accordions requiring 5+ clicks just to understand what happened. Surface the end-to-end spine immediately; use progressive disclosure only for raw logs/payload details.
- **Cut Meaningless Decorative Widgets**: Every chart, ruler, or badge must answer an intuitive user question in < 3 seconds. If a custom visual metaphor requires a paragraph of legend to decode, replace it with a cleaner direct representation.
- **Refined Color, Contrast & Typography**:
  - Avoid harsh pure `#000000` blocks or pure `#000000` body text on stark white; use calibrated neutral slates (e.g. `#0F172A` / `#334155` text on `#F8FAFC` / `#FFFFFF` surfaces) with subtle elevation borders.
  - Reserve high-saturation accents strictly for semantic signals (entry trigger, critical sink/blocker, verified verdict) rather than decorative purple/blue gradients.

---

## 3. Divergent Exploration -> Convergent Polish Workflow

1. **Diverge Properly When Exploring Options**:
   - When the user asks for multiple design alternatives (e.g. 3–5 drafts), make them **structurally and spatially distinct archetypes** (e.g., *Split Master-Detail Spine* vs *Progressive Vertical Storyboard* vs *Interactive Canvas + Synchronized Dual Code Inspector*) — **never** generate 5–10 superficial color/card-border variations of the same layout.
2. **Preserve Proven Domain Assets Across Iterations**:
   - Before upgrading a working demo into a full product UI (or combining Draft A + Draft B), explicitly list the **high-value domain components the user already approved** (e.g. dual upstream/downstream code handoff panels, call-chain spine) and carry them forward intact instead of regressing to generic tables.
3. **Verify Visually in Live Browser**:
   - Start the local preview server (`IsDaemon: true`), confirm HTTP readiness, and inspect desktop/scroll/overflow states with the `browser` subagent (`Model: "flash"`) before presenting the result as polished.
