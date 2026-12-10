---
name: systemic-design-and-remediation
description: >-
  Guides first-principles methodology design, 1-to-N architecture and mechanism
  solution design, and problem-class root-cause remediation plans that eliminate
  entire failure classes rather than tactical symptom band-aids (面向一类问题的系统性方法论设计、
  1到N架构与机制方案设计、防打地鼠式根因修复方案设计). Activate ONLY when asked to
  design a methodology, algorithm, scoring/gating mechanism, or 1-to-N technical
  solution, or to design a systemic root-cause remediation plan for recurring
  regressions, multi-module bug classes, whack-a-mole patches, or benchmark /
  field-trial badcases. Do NOT activate for trivial 1–2 file local edits or
  isolated single-file unit-test fixes, initial requirement ambiguity clarification,
  single-file factual spec extraction, 0-to-1 repository `AGENTS.md` bootstrapping
  (use `repo-bootstrap-and-design`), full-repo code quality scoring (use
  `code-health-auditor`), living doc drift GC (use `doc-truth-reconciler`), or
  Agent dataset/blind-benchmark file hygiene (use `agent-data-and-bench-guard`).
---

# Systemic Methodology, Solution & Root-Cause Remediation Design (`systemic-design-and-remediation`)

Core routing, pre-commit side-effect checks, sandbox boundaries, and living-doc hygiene are already active in global `rules/AGENTS.md`. This skill provides **only the incremental 6-Gate Systemic Design & Root-Cause Remediation Protocol** that should never sit in always-on context.

---

## Core Axiom: Fixing the Problem Class != Speculative Over-Engineering

Agents naturally default to **local gradient descent**: patching the exact line that threw an exception, hardcoding an observed badcase string, or modifying 1 of `N` sibling callers. Conversely, blindly demanding "total refactoring" causes the opposite failure mode: bloating a 2-line isolated typo into a 12-file framework rewrite.

Enforce the exact boundary between all three regimes:

| Dimension | Tactical Point-Fix (Forbidden Band-Aid) | Systemic Problem-Class Solution (Target) | Speculative Over-Engineering (Forbidden Bloat) |
| :--- | :--- | :--- | :--- |
| **Target Scope** | Single triggering input, stack frame, or benchmark item | Complete equivalence class of inputs, states, & homologous paths | Hypothetical future requirements with zero current callers |
| **Fix Layer** | Consumer symptom site (`if` special case, typo alias, silent `except`) | Lowest common producer, schema, closure, or state-machine invariant | Extra indirection layers / factories wrapping a single implementation |
| **Branching Entropy** | **Increases** (`+1` special case, duplicate table, or mode fork) | **Decreases or stays flat** (subsumes special cases under 1 invariant) | **Explodes** (unused config knobs, dead extension hooks) |
| **Sibling Parity** | Fixes 1 adapter/entrypoint; leaves `N-1` siblings inconsistent | Mechanically sweeps & closes 100% of homologous & inverse paths | Rewrites unrelated stable modules outside the contract boundary |

---

## The 6-Gate Systemic Design & Remediation Protocol

Execute all 6 gates in order before finalizing any methodology design, `1 -> N` solution proposal, or problem remediation plan:

### Gate 1: Proportionality Triage & Equivalence-Class Lift (`x_0 -> E`)
1. **Isolated Slip Fast-Exit**: First verify whether the issue is a purely local mechanical slip (`0` homologous callers/adapters, `0` contract/schema ambiguity, isolated leaf off-by-one or typo). If verified isolated, apply the minimal surgical fix directly — **do not** invent abstractions.
2. **Equivalence-Class Formulation**: For any mechanism design, recurring bug, multi-branch defect, or benchmark/field-trial badcase, explicitly lift the single triggering observation `x_0` into its **formal equivalence class `E`**:
   - *Bad formulation*: "Handle `grantrs_permission` field name" or "Support `v`-prefix when resolving GitHub tag `1.5.1`".
   - *Class formulation*: "Bounded structured-output self-repair across all LLM executor backends on any schema validation failure" or "Bidirectional VCS tag canonicalization (`v`-prefixed, bare semver, `{repo}-{ver}`, and URL-hinted refs)".

### Gate 2: Source-Invariant Layer Localization (Ban Consumer Band-Aids)
Trace the causal pipeline end-to-end (`Producer / External Input -> Transport / Schema -> Core State Machine -> Consumer / Exporter / UI`) and anchor the design at the **lowest common invariant boundary** where invalid states become unrepresentable:
- **Closure / Wrapper Capture Over N-Branch Copy-Paste**: If every exit path of an operation must carry provenance, metrics, or cleanup state, bind it **once** in an enclosing closure, context manager, or base executor wrapper — never paste keyword arguments across `10` `return` branches.
- **Data-Driven Projection Over Parallel Hardcoded Maps**: UI and inspection layers must render from persisted runtime schemas/DAG manifests rather than maintaining duplicate stage/pass dictionaries in backend and frontend code.
- **Zero Corpus / Benchmark Leakage**: Never hardcode benchmark package namespaces, demo component substrings, PURLs, or evaluation item names into production code or global System Prompts. Use synthetic, non-corpus canonical examples when prompts require illustrations.
- **No Symptom Swallowing**: Never mask broken upstream contracts via `except Exception: return`, optimistic `else -> 'running'` UI status defaults, silent unknown-role fallbacks, or unconditional `repair_json()` that hides token-limit truncation.

### Gate 3: Mandatory Homologous & Symmetric Sweep
Before locking in the design or editing code, run `rg` / AST queries to enumerate **100% of homologous surfaces** in a written **Sweep Ledger**:
1. **Horizontal Siblings**: Every implementation of the same `Protocol`, ABC, or adapter role (all LLM providers, SDK executors, language plugins, storage backends, and `CLI` vs `API/Console` vs `Exporter` entrypoints). Never declare a field on a shared contract while implementing it in only 1 of `N` adapters.
2. **Symmetric Inverses & Lifecycle Duals**:
   - *Transform duals*: `A -> B` and `B -> A` (`1.5.1 <-> v1.5.1`, serialize `<->` deserialize);
   - *Read/Write duals*: Enforce TTL, authorization, and completeness predicates identically on both **cache/short-circuit reads** and **downstream exports/reports**;
   - *Deploy & infra script duals*: `preflight config render <-> registry/artifact auth <-> runtime proxy/env propagation <-> backup & rollback quoting`;
   - *Control-flow duals*: Happy path + timeout + cancellation + partial failure + malformed payload exits.
3. **Live-vs-Replay / Prod-vs-Test Parity**: Forbid adding `if provider != "replay"` or `if not is_test` forks in production state machines just to keep legacy fixtures green. Upgrade or version the replay/fixture harness so offline CI tests the real production transitions.

### Gate 4: Two-Tier Determinism & Anti-Cliff Law
Separate deterministic formal invariants from empirical heuristics — **never conflate the two**:
1. **`100%` Formal / Physical Truths -> Hard Code, Schema, or ACI Gates**:
   - Enforce type contracts, finite state transitions, symbol/line span containment, and feature-flag tool availability directly in code/schemas (e.g., dynamically unload disabled tools from the tool registry rather than begging `"DO NOT call tool X"` in System Prompts).
2. **`< 100%` Empirical Heuristics -> Strictly Non-Blocking Advisories or Relative Calibration**:
   - Filename stems (`route`, `validator`, `external`), keyword/stopword bags, fixed item-count cutoffs, and wall-clock millisecond thresholds are `< 100%` heuristics.
   - Surface them **only** as non-blocking diagnostics, ranking priors, or control-relative ratios (e.g., `>= 5.0x` paired benign baseline rather than fixed `50ms`).
   - **Ban Magic Cliffs & Silent Truncation**: Never build step-function cliffs where `N` items hard-fail while `N + 1` items bypass verification with zero evidence, and never slice `sorted(...)[:K]` or `max_files` lexicographically without priority ordering and an explicit `truncated=True` / omission envelope.

### Gate 5: Branching-Entropy & Second-Order Side-Effect Gate
1. **Occam's Entropy Reduction Check**: Verify that the new mechanism **deletes or subsumes** prior ad-hoc `if/elif` patches, dead v1 schemas, and split-brain version headers rather than stacking a new layer atop stale shims.
2. **Four Second-Order Invariants**:
   - **Meter & Circuit-Breaker Decoupling**: Retries, KV-cache hits, or context folding must not miscount `1:1` against quota/stagnation breakers.
   - **Terminal Halt & Fail-Closed Guards**: Terminal states (`completed`/`failed`/`cancelled`) must stop timers/streams/heartbeats cleanly; error/timeout branches in security or verification guards must return **`False`** (Fail-Closed), and daemon heartbeat loops must log & recover rather than dying silently.
   - **Bijective Keys & Batch Order Invariance**: Sanitized IDs/paths must not collide (`a:b` vs `a/b`), and shared caches/mounts must preserve order invariance (`run(A, B) == run(B, A)`).
   - **Prefix KV-Cache Immutability**: Never mutate `messages[0]` or dynamic system-prompt prefixes mid-trajectory.

### Gate 6: Three-Dimensional Equivalence-Class Verification Matrix
A single green test for the triggering bug proves nothing about the problem class. Every design and remediation deliverable must specify and verify **three orthogonal test slices**:
1. **Triggering Reproducer**: Fails before the change and passes via the new source invariant;
2. **Homologous & Symmetric Variants**: Exercises sibling adapters/entrypoints, inverse inputs, and error/timeout/export duals;
3. **Adversarial Anti-Overblocking Control**: Exercises legitimate near-boundary inputs (e.g., valid `src/external_api/` paths, benign caveats alongside formal proofs, polymorphic/macro call sites) to prove `0` false-positive deadlocks or regressions.

---

## Standard Deliverable Structure

Present methodology designs, `1 -> N` solution designs, and root-cause remediation plans using this compact 6-part blueprint (scaling depth proportionally to task complexity):

1. **Trigger & Equivalence Class (`问题与共性等价类`)**: Exact symptom (`file:line` / failure trace) -> formal equivalence class `E` & blast-radius tier.
2. **Causal Chain & Invariant Layer (`因果溯源与源头契约层`)**: Why upstream/boundary invariants permitted the failure, and why local symptom patching fails.
3. **Homologous & Symmetric Sweep Ledger (`同源与对称清扫台账`)**: Exhaustive list of sibling modules, entrypoints, inverse transforms, and legacy shims to unify/retire.
4. **Systemic Mechanism & Determinism Split (`系统性解法与二元确定性边界`)**: Exact contract/state-machine change (`100%` hard gates vs `<100%` advisories) + explicit **Non-Goals** preventing over-engineering.
5. **Second-Order Risks & Debt Retirement (`二阶副作用核查与旧补丁清理`)**: Pre-commit invariant checks + obsolete band-aids deleted.
6. **3D Verification Matrix (`等价类三维验证矩阵`)**: Concrete test cases across Triggering + Sibling/Symmetric + Adversarial Counter-Control slices.

---

## Progressive Deep-Dive Reference (Strict On-Demand Gate)

- **Read [Disguised Point-Fix Archetypes & Red-Team Checklist](./references/anti-bandaid-patterns-and-cases.md) ONLY when** stress-testing a draft design/remediation plan for disguised band-aids, untangling a multi-commit whack-a-mole hotspot, or designing AI/Agent harness gates and evaluation feedback loops.
