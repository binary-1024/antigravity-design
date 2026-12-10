---
name: agent-daily-retrospective
description: >-
  Generates daily or on-demand Agent usage statistics, cross-project friction
  diagnostics, and rule/skill self-evolution prescriptions from local Antigravity
  conversation trajectories (`transcript.jsonl`) into `<cwd>/reports/daily/YYYY-MM-DD.md`
  (每日或按需生成 Agent 使用遥测统计、坏味道切片诊断与规则/技能自进化改进日报).
  Activate ONLY when running the scheduled 02:00 daily retrospective or when the user
  explicitly asks to generate/review recent Agent usage telemetry, token/KV-cache
  efficiency, or multi-session `transcript.jsonl` friction reports (`reports/daily/`).
  Do NOT activate for 1-to-N methodology or problem-class bug remediation design (use
  `systemic-design-and-remediation`), 0-to-1 repo bootstrapping (use
  `repo-bootstrap-and-design`), codebase health audits (use `code-health-auditor`),
  documentation GC (use `doc-truth-reconciler`), dataset/benchmark contract checks
  (use `agent-data-and-bench-guard`), or single-lesson archival (use `agent-kb`).
---

# Agent Daily Telemetry & Problem-Class Retrospective

Produces an evidence-backed Agent operational report in **`<cwd>/reports/daily/<YYYY-MM-DD>.md`** (dynamically anchored to whichever project workspace runs the retrospective) by combining deterministic trajectory aggregation with systemic problem-class diagnosis.

## Execution Protocol

### Step 1: Run Deterministic Incremental Telemetry & Badcase Slicer (Mandatory First Action)

**NEVER** bulk-read raw `transcript.jsonl` / `transcript_full.jsonl` files manually to count turns or tokens. Run [daily_agent_telemetry.py](./scripts/daily_agent_telemetry.py) once from the active project root (`<cwd>`):

- **Scheduled 02:00 Run or Incremental Catch-Up (reuses a fresh `< 60m` host `launchd` pre-staged digest inside `reports/daily/` when present so sandboxed runs never touch `~/.gemini`, otherwise runs live incremental aggregation)**:
  ```bash
  python3 ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py --output-dir reports/daily --since-last-run --reuse-fresh-digest-minutes 60 --embed-badcase-context --write-digest --update-watermark
  ```
- **Host Pre-Stage Cron / `launchd` Run (`01:55` outside terminal sandbox)**:
  ```bash
  /usr/bin/python3 /Volumes/ds_harness/gemini-space/antigravity-design/ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py --output-dir /Volumes/ds_harness/gemini-space/antigravity-design/reports/daily --since-last-run --embed-badcase-context --write-digest --update-watermark
  ```
- **On-Demand Rolling Window (e.g., last 24h or 168h without advancing the scheduled watermark)**:
  ```bash
  python3 ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py --output-dir reports/daily --since-hours 24 --write-digest
  ```
- **Single-Project Scoped Run (when invoked inside a specific project `<cwd>` to inspect ONLY that project)**:
  ```bash
  python3 /Volumes/ds_harness/gemini-space/antigravity-design/ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py --output-dir reports/daily --since-hours 24 --project-filter . --write-digest
  ```

### Step 2: Targeted Evidence Verification (Bounded Context Budget)

1. Read the stdout Markdown digest (including `## 4. Embedded Spot-Check Excerpts` when pre-staged with `--embed-badcase-context`, and `<cwd>/reports/daily/.telemetry_digest_<YYYY-MM-DD>.json` ONLY if deeper per-session fields are needed).
2. **Bounded Spot-Check (`<= 3` slices max)**: If `badcase_slices` surfaces high-severity incidents not yet answered by `embedded_spot_checks` (user mid-flight corrections, `>= 4x` same-file churn loops, `EPERM` retry violations, or complex unguided sessions), inspect **at most 2–3 targeted line ranges** (`<= 80` lines each) in `~/.gemini/antigravity/brain/<conv-id>/.system_generated/logs/transcript.jsonl` around the emitted `line=L<jsonl_line>` (and `step_index`) via `read_file` to confirm *why* the Agent erred.
3. **Fail-Closed Sandbox Guard (`exit=3`)**: If `daily_agent_telemetry.py` exits with code **`3`** (`PermissionError` reading brain transcripts), **NEVER** write a fake "Zero-Activity Heartbeat" report and **NEVER** retry in a loop (`0` retries on hard sandbox `EPERM`) — write a concise `## 遥测权限阻断告警（Telemetry Sandbox Blocked）` diagnostic report quoting the exact `stderr` error so permission failures never masquerade as idle days. Only when `daily_agent_telemetry.py` exits `0` AND `top_level_conversations == 0` in the window, write a concise zero-activity heartbeat report (`< 25` lines) noting the clean window and delta status, and stop immediately without inventing synthetic issues.

### Step 3: Systemic Problem-Class Diagnosis (No Superficial Bean-Counting)

Read [references/diagnostic-rubric.md](./references/diagnostic-rubric.md) **ONLY when** `badcase_slices` or `git_fix_pulse` contains non-zero findings that must be mapped to root-cause failure classes and governance levers (`rules/AGENTS.md` micro-gate vs `SKILL.md` trigger boundary vs deterministic helper script vs `sidecar.json` permission grant).

Apply three hard diagnostic invariants:
1. **Elevate Incidents to Problem Classes**: Never stop at "Session X failed command Y". Group incidents by underlying mechanism:
   - **Class A · Tactical Point-Fix / Whack-a-Mole Loops**: Same file mutated `>= 4x` in one session, or touched by `>= 2` separate `fix:` commits in the window without sweeping homologous siblings;
   - **Class B · Premature Action / Spec Misalignment**: User mid-flight corrections (`不对 / 别改 / 先别 / 漏了 / revert`) caused by skipping ambiguity clarification or violating Done Contracts;
   - **Class C · Sandbox / Runtime / ACI Friction**: `EPERM` retry loops (violating the `0`-retry rule), `python3 -c` quoting failures, or missing unattended permission grants;
   - **Class D · Skill Routing & Context Efficiency Drift**: Complex multi-file/bugfix sessions (`>= 10` planner steps) with `0` specialist skills loaded, trivial 1-file tasks over-loading heavy references, or multi-step sessions with `< 70%` Prefix KV-Cache hit ratio.
2. **Concrete Governance Prescriptions**: When running inside `antigravity-design`, inspect the relevant clause in `plugins/agy-project-pilot/rules/AGENTS.md` or `plugins/*/skills/*/SKILL.md` and propose exact, budget-aware wording or gate adjustments (keeping `rules/AGENTS.md <= 2,500 B`). Do **NOT** auto-edit production rules/skills during an unattended scheduled run — stage actionable diff proposals in the report so the user can approve in one reply.
3. **Clickable Evidence Links**: Format all conversation references as `[<8-char-id>](conversation://<full-id>)` and concrete file citations as clickable `[basename](file:///absolute/path/to/file#L1-L20)` links (write directory paths in backticks `` `/abs/dir` `` rather than `file://` directory links).

### Step 4: Write `<cwd>/reports/daily/<YYYY-MM-DD>.md`

Write (or overwrite if re-running the same date) **`<cwd>/reports/daily/<YYYY-MM-DD>.md`** beginning with the cross-repo telemetry marker header so repository doc scanners treat external project paths as cross-repo telemetry:

```markdown
# Agent 每日使用统计与问题诊断报告（YYYY-MM-DD）

> [跨仓实证 / Cross-Repo Telemetry] 统计窗口：`...` -> `...`（`Asia/Shanghai`） | 落盘工作区：`<cwd>`
```

Include five concise sections:
1. **今日核心大盘与环比（Executive Metrics & Delta）**: Sessions (user vs subagent), turns, planner steps, token & Prefix KV-Cache hit ratio, command failure rate, `EPERM` / `python3 -c` hygiene, user correction rate, and delta vs prior run.
2. **分项目活跃度与摩擦分布（Per-Project Breakdown）**: Table across all active projects in the window (or deep-dive on `<cwd>` when `--project-filter` is used).
3. **当前 Agent 暴露的核心问题归类（Top Problem Classes & Root-Cause Evidence）**: Ranked `P0 / P1 / P2` problem classes backed by clickable `conversation://` and `file://` evidence slices (explicitly distinguishing systemic gaps from isolated one-off environment hiccups).
4. **可执行改进处方（Actionable Rule / Skill / Script Prescriptions）**: Ready-to-apply proposals for `AGENTS.md`, `SKILL.md`, deterministic scripts, or `agent-kb` slow-thinking archival candidates.
5. **明日观察指标（Next-Window Watchlist）**: 1–3 concrete metrics to verify whether the identified friction drops after remediation.
