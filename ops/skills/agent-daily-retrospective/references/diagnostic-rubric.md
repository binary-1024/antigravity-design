# Agent Telemetry Diagnostic Rubric & Governance Lever Matrix

> [跨仓实证 / Cross-Repo Telemetry] Reference guide for `agent-daily-retrospective` — load ONLY when mapping non-zero `badcase_slices` or `git_fix_pulse` findings to systemic governance fixes.

---

## 1. Signal-to-Root-Cause Mapping Matrix

| Telemetry Signal (`daily_agent_telemetry.py`) | Underlying Agent Failure Mode | Wrong Reaction (Symptom Band-Aid) | Systemic Governance Lever |
| :--- | :--- | :--- | :--- |
| **`same_file_churn_hotspots`** (`>= 4x` mutations on 1 file in 1 session) or **`repeat_fix_files`** (`>= 2` `fix:` commits touching same file) | **Tactical Point-Fix / Whack-a-Mole**: Agent patched local consumer symptoms without localizing the producer invariant or sweeping homologous siblings. | Adding another project-specific warning line to a giant `AGENTS.md`. | Audit why `systemic-design-and-remediation` (6-Gate protocol) or the always-on producer-invariant micro-gate did not intercept; tighten trigger phrasing or add a deterministic invariant test in the target repo. |
| **`user_correction_incidents`** (`不对 / 别改 / 先别 / 漏了 / revert`) | **Premature Execution or Scope Drift**: Agent edited `3+` files or ambiguous contracts before aligning on a 1-question clarification + Done Contract, or over-engineered a simple request. | Apologizing in-session without checking which routing threshold failed. | Reconcile against the Right-Size Execution gate (`1–2` clear files -> direct edit; `3+` / ambiguous -> hold edits + 1 question + Done Contract). Check if a Skill's `Activate ONLY when` gate was too broad. |
| **`eperm_retry_violation: true`** (`eperm_hits >= 2`) | **Sandbox Blind Retry Loop**: Agent hit `Operation not permitted` (`.venv` `exit=127` or `.git/index.lock`) and retried with shell wrappers instead of stopping immediately. | Trying `sudo`, `env`, or subshell workarounds. | Verify the `0`-retry hard `EPERM` rule is active in the workspace; for unattended automations, check whether `sidecar.json` is missing an explicit `workspace_uris` or `access_grants` entry. |
| **`python_dash_c_violations`** (`py_-c > 0`) | **Shell Quoting Fragility**: Agent used inline `python3 -c "..."` instead of `python3 - <<'PY'` heredoc or a scratch `.py` file. | Escaping quotes manually after failure. | Reinforce heredoc / scratch-script muscle memory; check if any skill example inadvertently demonstrates inline `-c`. |
| **`skill_under_activation`** (`>= 10` planner steps & `>= 3` mutated files/failures with `0` skills read) | **Activation Blindspot**: User's natural phrasing (e.g., colloquial Chinese or implicit bugfix prompt) missed every Skill's `description` keywords, or represents a genuinely uncovered workflow domain. | Stuffing 50 lines of SOP into always-on `rules/AGENTS.md` (blowing the `<= 2,500 B` budget). | Compare `prompt_hint` (`first_user_prompt`) against existing Skill descriptions: either add 2–3 high-recall trigger phrases to the matching Skill's YAML `description`, or propose a dedicated on-demand Skill if a new domain recurred `>= 3` times. |
| **`skill_over_activation_on_small_task`** (`<= 1` turn, `<= 5` steps, `<= 1` mutated file, loaded `SKILL.md` + `references/*`) | **Step-Zero Over-Engineering**: Qualitative trigger wording lured the model into loading heavy runbooks on a trivial tweak. | Deleting the reference doc altogether. | Sharpen the Skill's `Do NOT activate for trivial 1–2 file edits...` gate and ensure reference links use strict `"ONLY when"` conditions. |
| **`low_prefix_kv_cache_ratio`** (`< 70%` across `>= 5` steps & `>= 30K` prompt tokens) | **Context Thrashing / Prefix Instability**: Excessive raw file/log dumps into context, `/compact` churn from unguarded tool outputs, or mutating early prompt state. | Ignoring token cost until hitting quota limits. | Delegate multi-file read-only surveys (`> 6` files) to `research` subagents and wrap high-volume log/JSONL analysis in deterministic Python slicers. |

---

## 2. Severity Triage Rubric (`P0` / `P1` / `P2`)

- **`P0` (Immediate Governance or Reliability Breach)**:
  - Recurring whack-a-mole loops (`>= 2` sessions or `repeat_fix_files` in Git) causing regressions or user `revert` requests;
  - Unattended automation permission denials (`auto-denied`) or repeated `EPERM` retry loops burning turns;
  - Systemic rule violation occurring across `>= 2` distinct projects in the same window.
- **`P1` (High-Friction Efficiency or Routing Gap)**:
  - Single-session mid-flight user correction where an existing `AGENTS.md` / `SKILL.md` gate should have fired but missed due to trigger phrasing;
  - Command failure rate `> 15%` across `>= 10` commands or Prefix KV-Cache ratio `< 70%` on heavy sessions.
- **`P2` (Observational / Watchlist Candidate)**:
  - Isolated one-off non-zero exit from an expected red-to-green TDD reproduction run (note: reproducing a failing test *once* before fixing is healthy engineering, **not** an Agent defect — verify before flagging!);
  - First occurrence of a niche workflow friction (record as a Spark candidate for `agent-kb`, wait for recurrence before adding permanent rules).

---

## 3. False-Positive Guardrails During Diagnosis

Before labeling a telemetry slice as an Agent defect, check two counter-traps:
1. **Healthy TDD Red-First Reproduction vs Blind Command Thrashing**:
   - A single non-zero test exit immediately followed by targeted root-cause edits and a green test run is **compliant** with `rules/AGENTS.md` Rule 2 (*"Reproduce once with exact runner, fix root cause, reuse that command"*). Only classify command failures as friction when commands fail due to syntax/path/flag hallucinations, `python3 -c` quoting errors, `EPERM` retries, or `>= 3` repeated red runs on the same file.
2. **Legitimate Iterative Multi-Section Authoring vs Whack-a-Mole Patching**:
   - Multiple sequential `edit_file` calls on different sections of a large document or test suite (`0` interleaved test failures, `0` user corrections) are structured chunked edits, **not** point-fix whack-a-mole. Reserve Class A findings for repeated overlapping re-edits driven by failing checks or user pushback.
