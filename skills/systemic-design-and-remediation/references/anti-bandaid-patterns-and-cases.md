# Disguised Point-Fix Archetypes & Red-Team Self-Falsification Checklist

Load this reference **ONLY** when auditing a draft methodology/solution/remediation design for disguised band-aids, untangling a repeat-fix churn hotspot, or calibrating hard invariants vs heuristic advisories in AI/Agent systems.

---

## 1. Six Empirical Disguised Point-Fix Archetypes (and Their Structural Antidotes)

Agents frequently wrap tactical band-aids inside polished architectural prose. Use these six canonical failure archetypes—distilled from cross-repository empirical audits of `100K+` LOC production systems—to unmask disguised point-fixes before writing code:

### Archetype 1: Domain-Schema / Consumer Pollution for Upstream Stochastic Noise
- **Disguised Band-Aid**: An upstream producer or LLM emits a malformed field or character transposition (e.g., `"grantrs_permission"`), or a caller passes an unregistered role name, and the fix adds a field-level typo alias to the domain schema or `else default_profile` at the consumer call site.
- **Why It Backfires**: Stochastic or multi-caller errors immediately fail on the *next* field/role, while silent role fallbacks violate explicit routing invariants and mask misconfigurations.
- **Systemic Antidote**: Keep domain schemas pure (`extra="forbid"`). Handle transient structured-output errors in a **shared transport/executor retry wrapper** that feeds structured validation error paths back for bounded self-repair, and validate role-to-profile completeness at composition preflight (`ContractError` on unknown roles).

### Archetype 2: Partial Sibling Implementation & N-Branch Provenance Copy-Paste
- **Disguised Band-Aid**:
  1. Adding a capability (`validation_retries`, `MAX_TOKENS` recovery, workspace anchor isolation, or `ttl_expires_at` checks) to **1** executor/provider/entrypoint (`OpenAI` adapter or interactive console) while leaving `N - 1` siblings (`Claude`/`OpenHands` adapters, batch CLI, or VEX/report exporters) silently ignoring the contract.
  2. Manually pasting `routed_via=proxy` across `10` `return observation(...)` error branches (inevitably missing `2` early returns), or patching `1.5.1 -> v1.5.1` without `v1.5.1 -> 1.5.1`.
- **Why It Backfires**: Switching runtime backends or invoking batch/export endpoints silently drops safety guarantees without raising any error.
- **Systemic Antidote**: Implement cross-cutting retry/provenance/isolation in the **base protocol wrapper or enclosing closure** (where omitting a branch is syntactically impossible), and extract shared domain predicates (`is_triage_valid(record, now)`) consumed identically by store, CLI, and exporters.

### Archetype 3: Magic-Threshold Cliffs & 1-Retry Zero-Evidence Escape Hatches
- **Disguised Band-Aid**: When a strict check deadlocks on noisy large inputs, bolting on an arbitrary count cutoff (`if len(unaccounted) <= 20: raise ...` else allow on 1 retry) or appending 15 more words to a stopword list, or chasing a `< 50ms` test budget across 5 consecutive commits with `sorted(items)[:64]` ASCII slicing and `depth < 5` directory cutoffs.
- **Why It Backfires**: Creates discontinuous cliffs (`20` unread files hard-block; `21` unread files pass with `0` evidence read) and silent ASCII eviction (uppercase `AppConfig` classes evict lowercase `xml_parse` sinks).
- **Systemic Antidote**: Replace arbitrary count cutoffs with **structural graph/import coupling filters** (pruning provably disjoint modules rather than slicing at `20` or `64`), prioritize candidates by structural proximity rather than ASCII order, and explicitly label any bounded budget outcome as `incomplete / truncated` rather than `verified_clean`.

### Archetype 4: Corpus / Benchmark Leakage & Prompt Band-Aid Stacking
- **Disguised Band-Aid**:
  1. Hardcoding `if "xstream" in comp:` or benchmark package namespaces / directory names (`"external"`, `"upstream"`) in production code to pass showcase cases.
  2. Stacking benchmark item names (`Lodash`, `BUSL`, `Elastic`) and 15 reactive `"IMPORTANT: DO NOT..."` clauses into the global System Prompt while updating `prompts/system.md` to `v1.2.3` and leaving sibling `SKILL.md` metadata at `v1.2.2`.
- **Why It Backfires**: Overfits evaluation benchmarks, misleads real users with synthetic remediation strings, deadlocks real repositories with `src/external_api/` folders, and feeds contradictory instructions/versions to the model.
- **Systemic Antidote**: Maintain strict **Benchmark-Production Firewall** (zero corpus identifiers in `src/` or production prompts); replace prose prompt prohibitions with structural ACI/schema enforcement (dynamic tool unloading, partial-preservation evaluators that retain valid atomic candidates when compound relation validation fails); and enforce atomic single-source version manifests across prompt bundles.

### Archetype 5: Legacy-Fixture / Replay Split-Brain Forks
- **Disguised Band-Aid**: Sprinkling `if provider.name != "replay":` across `15+` sites in live orchestration loops so newly added compaction, stagnation-recovery, and grace-turn state machines don't disturb old recorded test cassettes.
- **Why It Backfires**: Offline CI passes `100%` while exercising a phantom code path that skips the exact state transitions running in production.
- **Systemic Antidote**: Ban mode-specific business-logic forks in core state machines. Use transport-level cassette adapters or re-record/migrate versioned fixtures when state-machine transitions intentionally evolve.

### Archetype 6: Heuristic Hard-Blocking & Silent Daemon/Parser Death
- **Disguised Band-Aid**: Promoting generic filename stems (`route`, `validator`) into global security-blocker exemptions, trusting unverified LLM self-reported booleans (`is_sink_internal=True`, `constant_args_only=True`) without span/AST checks, or writing `except Exception: return` inside lockfile parsers and background lease-heartbeat threads.
- **Why It Backfires**: Local route checks falsely suppress uninspected vulnerable paths, and transient lock contention permanently kills worker heartbeats mid-job with zero logs.
- **Systemic Antidote**: Verify LLM structural claims against deterministic AST/line-span bounds whenever computable; keep `< 100%` naming heuristics strictly advisory; and require typed error reporting or logged exponential-backoff recovery in background loops and parsers.

---

## 2. Five-Question Red-Team Self-Falsification Test (Run Before Approval)

Before presenting or implementing any design/fix proposal, try to **falsify your own proposal** with these five questions. If any answer is **"Yes"**, the proposal is still a disguised point-fix and must be redesigned:

1. **The Next-Input Test**: *If an attacker, user, or LLM mutates the triggering token/field/tag by 1 character or picks the symmetric inverse (`v1.2 -> 1.2` instead of `1.2 -> v1.2`), does this fix fail?*
2. **The `N + 1` Cliff Test**: *Does this design introduce any magic integer threshold (`K = 6, 20, 64, 3000` or `T = 50ms`) where input size `K` and `K + 1` produce qualitatively opposite safety verdicts or silent omissions?*
3. **The Backend-Swap Test**: *If the operator switches the configured LLM provider, executor adapter, language plugin, or invokes the system via CLI/Exporter instead of API/UI, does the invariant silently disappear?*
4. **The Corpus-Blindfold Test**: *Does any line of production code or production System Prompt contain a substring, package name, path segment, or special case motivated solely by a known benchmark/demo case?*
5. **The Entropy Delta Test**: *Did total special-case branches (`if/elif` exceptions, mode forks, parallel lookup tables, dead v1 compatibility aliases) increase when a single invariant at an upstream boundary could have eliminated them?*
