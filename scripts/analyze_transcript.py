#!/usr/bin/env python3
"""Antigravity Conversation Trajectory Analyzer (`transcript.jsonl`).

Parses Antigravity `.system_generated/logs/transcript.jsonl` files to produce
objective telemetry for evaluating Skills & Rules (`agy-project-pilot`):
  - Step & turn counts, tool call distribution
  - Token usage (`input_tokens`, `output_tokens`, `cache_read_tokens`, cache ratio)
  - Command failure / retry friction (proxy for Orchestrator bounce risk)
  - Progressive disclosure audit (`SKILL.md`, `references/*`, helper scripts)
  - Subagent (`research`, `browser`, `self`) & `swarm` delegation audit
  - User mid-flight correction / re-steering signals

Usage:
  python3 scripts/analyze_transcript.py --latest 5
  python3 scripts/analyze_transcript.py --conv <conversation-id-or-jsonl-path>
  python3 scripts/analyze_transcript.py --conv <id> --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

DEFAULT_BRAIN_DIR = Path.home() / ".gemini" / "antigravity" / "brain"

CORRECTION_PATTERNS = re.compile(
    r"(不对|错了|别改|先别|不要直接|停一下|重来|漏了|没按|不是让你|stop|don't edit|wrong file|revert)",
    re.IGNORECASE,
)


def parse_arg_val(raw: Any) -> Any:
    if not isinstance(raw, str):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return raw


def resolve_transcript(target: str, brain_dir: Path) -> Path:
    p = Path(target).expanduser()
    if p.is_file():
        full_sibling = p.with_name("transcript_full.jsonl")
        return full_sibling if full_sibling.is_file() else p
    if p.is_dir():
        for fname in ("transcript_full.jsonl", "transcript.jsonl"):
            candidate = p / ".system_generated" / "logs" / fname
            if candidate.is_file():
                return candidate
    for fname in ("transcript_full.jsonl", "transcript.jsonl"):
        candidate = brain_dir / target / ".system_generated" / "logs" / fname
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Could not locate transcript.jsonl for: {target}")


def analyze_transcript_file(jsonl_path: Path) -> dict[str, Any]:
    conv_id = jsonl_path.parents[2].name if len(jsonl_path.parents) >= 3 else jsonl_path.stem
    lines = jsonl_path.read_text(encoding="utf-8", errors="replace").splitlines()

    user_turns = 0
    user_corrections: list[dict[str, Any]] = []
    planner_steps = 0
    input_tokens = 0
    output_tokens = 0
    cache_read_tokens = 0

    tool_counts: Counter[str] = Counter()
    subagent_types: Counter[str] = Counter()
    swarm_actions: Counter[str] = Counter()

    files_read: list[str] = []
    files_written_or_edited: list[str] = []
    commands_run: list[str] = []
    failed_commands = 0

    skill_reads: list[str] = []
    reference_reads: list[str] = []
    helper_script_runs: list[str] = []
    final_model_texts: list[str] = []

    last_tool_calls_at_step: dict[int, list[dict[str, Any]]] = {}

    for raw_line in lines:
        if not raw_line.strip():
            continue
        try:
            step = json.loads(raw_line)
        except Exception:
            continue

        stype = step.get("type", "")
        sidx = step.get("step_index", -1)
        content = step.get("content") or ""

        if stype == "USER_INPUT":
            user_turns += 1
            if user_turns > 1 and CORRECTION_PATTERNS.search(content):
                user_corrections.append({"step_index": sidx, "snippet": content[:120]})

        elif stype == "PLANNER_RESPONSE":
            planner_steps += 1
            input_tokens += int(step.get("input_tokens") or 0)
            output_tokens += int(step.get("output_tokens") or 0)
            cache_read_tokens += int(step.get("cache_read_tokens") or 0)

            if content:
                final_model_texts.append(content)

            tcs = step.get("tool_calls") or []
            parsed_tcs = []
            for tc in tcs:
                name = tc.get("name", "unknown")
                raw_args = tc.get("args") or {}
                args = {k: parse_arg_val(v) for k, v in raw_args.items()}
                tool_counts[name] += 1
                parsed_tcs.append({"name": name, "args": args})

                if name == "read_file":
                    fpath = str(args.get("Path", ""))
                    files_read.append(fpath)
                    if fpath.endswith("/SKILL.md") or fpath.endswith("SKILL.md"):
                        skill_reads.append(fpath)
                    if "/references/" in fpath:
                        reference_reads.append(Path(fpath).name)

                elif name in ("write_file", "edit_file"):
                    fpath = str(args.get("Path", ""))
                    files_written_or_edited.append(fpath)

                elif name == "run_command":
                    cmd = str(args.get("CommandLine", ""))
                    commands_run.append(cmd)
                    for helper in ("preflight_check.py", "init_agy_project.py", "doc_truth_scan.py"):
                        if helper in cmd:
                            helper_script_runs.append(helper)

                elif name == "invoke_subagent":
                    satype = str(args.get("TypeName", "unknown"))
                    subagent_types[satype] += 1

                elif name == "swarm":
                    sact = str(args.get("action", "unknown"))
                    swarm_actions[sact] += 1

                elif name == "send_message":
                    msg = str(args.get("Message", ""))
                    if msg:
                        final_model_texts.append(msg)

                elif name == "ask_question":
                    qs = args.get("questions")
                    if qs:
                        final_model_texts.append(json.dumps(qs, ensure_ascii=False))

            if parsed_tcs:
                last_tool_calls_at_step[sidx] = parsed_tcs

        elif stype == "GENERIC":
            if re.search(r"Command exited with code [1-9]\d*", content):
                failed_commands += 1

    total_prompt_footprint = input_tokens + cache_read_tokens
    cache_hit_ratio = (
        round(cache_read_tokens / total_prompt_footprint, 4)
        if total_prompt_footprint > 0
        else 0.0
    )

    return {
        "conversation_id": conv_id,
        "transcript_path": str(jsonl_path),
        "total_events": len(lines),
        "user_turns": user_turns,
        "planner_steps": planner_steps,
        "total_tool_calls": sum(tool_counts.values()),
        "workspace_tool_calls": sum(
            v
            for k, v in tool_counts.items()
            if k not in {"send_message", "update_focus", "update_steps", "ask_question"}
        ),
        "tool_counts": dict(tool_counts),
        "tokens": {
            "fresh_input": input_tokens,
            "cache_read": cache_read_tokens,
            "output": output_tokens,
            "cache_hit_ratio": cache_hit_ratio,
        },
        "command_execution": {
            "total_commands": len(commands_run),
            "failed_commands": failed_commands,
            "failure_rate": round(failed_commands / len(commands_run), 4) if commands_run else 0.0,
            "commands": commands_run,
        },
        "pilot_telemetry": {
            "agy_pilot_skill_activated": any(Path(p).parent.name == "agy-project-pilot" for p in skill_reads),
            "doc_reconciler_skill_activated": any(Path(p).parent.name == "doc-truth-reconciler" for p in skill_reads),
            "all_skills_read": [Path(p).parent.name for p in skill_reads],
            "references_read": reference_reads,
            "helper_scripts_run": helper_script_runs,
            "subagents_spawned": dict(subagent_types),
            "swarm_actions": dict(swarm_actions),
        },
        "files_read": files_read,
        "files_mutated": files_written_or_edited,
        "user_corrections": user_corrections,
        "last_response": "\n".join(final_model_texts),
    }


def format_human_report(metrics: dict[str, Any]) -> str:
    t = metrics["tokens"]
    ce = metrics["command_execution"]
    pt = metrics["pilot_telemetry"]
    lines = [
        f"=== Trajectory Report: {metrics['conversation_id']} ===",
        f"Turns: {metrics['user_turns']} user | {metrics['planner_steps']} planner steps | {metrics['total_tool_calls']} tool calls",
        f"Tokens: fresh_in={t['fresh_input']:,} | cache_read={t['cache_read']:,} ({t['cache_hit_ratio']*100:.1f}% cached) | out={t['output']:,}",
        f"Tools:  {json.dumps(metrics['tool_counts'], ensure_ascii=False)}",
        f"Cmds:   {ce['total_commands']} run, {ce['failed_commands']} non-zero exit ({ce['failure_rate']*100:.1f}% fail rate)",
        f"Pilot:  activated={pt['agy_pilot_skill_activated']} | skills_read={pt['all_skills_read']} | refs_read={pt['references_read']} | scripts={pt['helper_scripts_run']}",
        f"Agents: subagents={pt['subagents_spawned']} | swarm={pt['swarm_actions']}",
        f"Steer:  {len(metrics['user_corrections'])} user correction signal(s)",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze Antigravity transcript.jsonl trajectories")
    parser.add_argument("--conv", action="append", help="Conversation ID or path to transcript.jsonl (repeatable)")
    parser.add_argument("--latest", type=int, default=0, help="Analyze the N most recently modified transcripts")
    parser.add_argument("--brain-dir", default=str(DEFAULT_BRAIN_DIR), help="Antigravity brain root directory")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    brain_dir = Path(args.brain_dir).expanduser()
    targets: list[Path] = []

    if args.conv:
        for c in args.conv:
            targets.append(resolve_transcript(c, brain_dir))
    elif args.latest > 0:
        candidates = sorted(
            brain_dir.glob("*/.system_generated/logs/transcript.jsonl"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        targets.extend(candidates[: args.latest])
    else:
        parser.error("Specify --conv <id-or-path> or --latest <N>")

    results = [analyze_transcript_file(p) for p in targets]
    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], ensure_ascii=False, indent=2))
    else:
        print("\n\n".join(format_human_report(r) for r in results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
