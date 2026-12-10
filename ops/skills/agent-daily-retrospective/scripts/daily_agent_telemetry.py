#!/usr/bin/env python3
"""Incremental Cross-Project Agent Telemetry & Badcase Slicer (`daily_agent_telemetry.py`).

Scans Antigravity `transcript(_full).jsonl` trajectories within an incremental watermark
or rolling time window, groups child subagents under their parent user conversations,
attributes sessions to active project roots, and slices five high-signal problem classes
into a compact digest (< 15 KB) for daily unattended or interactive Agent retrospectives:
  1. User mid-flight corrections & interruptions (stripping `/compact` summary headers)
  2. Same-file repeat-mutation loops (suspected tactical point-fixes / whack-a-mole)
  3. Command failures, sandbox `EPERM` retry violations, and `python3 -c` violations
  4. Skill routing anomalies (complex unguided sessions, trivial over-loads, low KV-cache)
  5. Active-project Git `fix:` commit pulse & repeat-patched files

Compatible with Python 3.9+ standard library only (zero third-party dependencies).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SHANGHAI_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")

DEFAULT_BRAIN_CANDIDATES = (
    Path.home() / ".gemini" / "antigravity" / "brain",
    Path.home() / ".gemini" / "antigravity-cli" / "brain",
    Path.home() / ".gemini" / "antigravity-ide" / "brain",
)

PROJECT_MARKERS = (".git", "pyproject.toml", "package.json", "Cargo.toml", "go.mod", "VERSION")

SYSTEM_PATH_PREFIXES = (
    str(Path.home() / ".gemini"),
    str(Path.home() / ".agents"),
    str(Path.home() / ".claude"),
    str(Path.home() / ".cursor"),
    str(Path.home() / ".codex"),
    str(Path.home() / "Library"),
    "/System/",
    "/Library/",
    "/usr/",
)
EPHEMERAL_ROOT_PREFIXES = ("/tmp/", "/private/tmp/", "/var/folders/", "/private/var/folders/")
EPHEMERAL_BUCKET_LABEL = "(ephemeral / tmp workspaces)"

HEREDOC_START_RE = re.compile(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?")

USER_REQUEST_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
STRIP_SYSTEM_BLOCKS_RE = re.compile(
    r"<(?:CONTEXT_SUMMARY|ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*?</(?:CONTEXT_SUMMARY|ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>",
    re.DOTALL,
)
SUBAGENT_CREATED_RE = re.compile(
    r"Created the following subagent:\s*(\{.*?\})\s*(?:The subagent will|$)",
    re.DOTALL,
)
EXIT_LINE_RE = re.compile(r"^Command exited with code (\d+)\b", re.MULTILINE)
READ_FILE_HEADER_RE = re.compile(
    r"\A(?:(?:Created|Completed) At:[^\n]*\n)*(?:Partial read \(lines |Showing lines \d+-\d+ of \d+)"
)
EPERM_OUTPUT_RE = re.compile(
    r"(Operation not permitted|PermissionError:\s*\[Errno 1\])",
    re.IGNORECASE,
)
PYTHON_DASH_C_RE = re.compile(r"(?:^|[;&|\s])python3?\s+-c\b")
CORRECTION_PATTERNS = re.compile(
    r"(不对|错了|别改|先别|不要直接|停一下|重来|漏了|没按|不是让你|小修小补|打地鼠|单点修|返工|"
    r"\bstop\b|don't edit|wrong file|\brevert\b)",
    re.IGNORECASE,
)
INSTALLED_SKILL_PATH_RE = re.compile(
    r"^(?:~|/Users/[^/]+|/home/[^/]+|[A-Za-z]:/Users/[^/]+)/(?:\.gemini/|\.agents/skills/|\.claude/skills/).+/SKILL\.md$"
)
WORKSPACE_SKILL_PATH_RE = re.compile(r"(?:^|/)(?:\.agents/skills|ops/skills)/([^/]+)/SKILL\.md$")
FIX_COMMIT_RE = re.compile(r"^(?:fix|bugfix|hotfix)(?:\([^)]*\))?!?:\s*|修复|修补", re.IGNORECASE)


def parse_iso_utc(raw: str) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_arg_val(raw: Any) -> Any:
    if not isinstance(raw, str):
        return raw
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError, ValueError):
        return raw


def clean_user_text(raw_content: str) -> str:
    if not raw_content:
        return ""
    req_matches = USER_REQUEST_RE.findall(raw_content)
    if req_matches:
        return "\n".join(m.strip() for m in req_matches if m.strip()).strip()
    stripped = STRIP_SYSTEM_BLOCKS_RE.sub("", raw_content).strip()
    return stripped


def compact_one_line(text: str, limit: int = 180) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 3] + "..."


def detect_skill_name(fpath: str) -> str | None:
    norm = fpath.replace("\\", "/")
    if INSTALLED_SKILL_PATH_RE.match(norm):
        return Path(norm).parent.name
    ws_m = WORKSPACE_SKILL_PATH_RE.search(norm)
    if ws_m:
        return ws_m.group(1)
    return None


def is_system_or_scratch_path(fpath: str) -> bool:
    if not fpath or not fpath.startswith("/"):
        return True
    norm = fpath.replace("\\", "/")
    return any(norm.startswith(pfx) for pfx in SYSTEM_PATH_PREFIXES)


def is_ephemeral_project_path(proj: str) -> bool:
    if not proj or not proj.startswith("/"):
        return False
    norm = proj.replace("\\", "/").rstrip("/") + "/"
    return any(norm.startswith(pfx) for pfx in EPHEMERAL_ROOT_PREFIXES)


def strip_heredoc_bodies(cmd: str) -> str:
    if "<<" not in cmd or "\n" not in cmd:
        return cmd
    kept: list[str] = []
    closing_delim: str | None = None
    for line in cmd.splitlines():
        if closing_delim is not None:
            if line.strip() == closing_delim:
                closing_delim = None
            continue
        kept.append(line)
        m = HEREDOC_START_RE.search(line)
        if m:
            closing_delim = m.group(1)
    return "\n".join(kept)


def infer_repo_root_for_path(fpath: str, cache: dict[str, str | None]) -> str | None:
    if is_system_or_scratch_path(fpath):
        return None
    try:
        p = Path(fpath).resolve()
    except OSError:
        p = Path(fpath)
    if is_system_or_scratch_path(str(p)):
        return None
    start_dir = p if p.is_dir() else p.parent
    dir_key = str(start_dir)
    if dir_key in cache:
        return cache[dir_key]

    cur = start_dir
    found: str | None = None
    visited: list[str] = []
    norm_start = start_dir.as_posix()
    is_ephemeral = any(norm_start.startswith(pfx) for pfx in EPHEMERAL_ROOT_PREFIXES)
    while str(cur) not in ("/", "") and len(cur.parts) >= 3:
        visited.append(str(cur))
        if cur.as_posix() in ("/Volumes", "/Users", "/home", "/tmp", "/private/tmp", "/var/folders", "/private/var/folders"):
            break
        if len(cur.parts) == 3 and cur.parts[1] == "Volumes":
            break
        if any((cur / marker).exists() for marker in PROJECT_MARKERS):
            found = str(cur.resolve())
            break
        cur = cur.parent

    if found is None and not is_ephemeral and start_dir.exists() and len(start_dir.parts) >= 4:
        if start_dir.parts[1] == "Volumes":
            found = str(Path(*start_dir.parts[:4]).resolve())
    for v in visited:
        cache[v] = found
    return found


def _resolve_brain_dirs(explicit_dirs: list[str] | None) -> list[Path]:
    """Resolve readable brain directories; raise PermissionError (Fail-Closed) if OS/sandbox blocks access."""
    if explicit_dirs:
        resolved: list[Path] = []
        missing: list[str] = []
        for raw in explicit_dirs:
            p = Path(raw).expanduser()
            try:
                st = os.stat(p)
            except PermissionError as exc:
                raise PermissionError(f"Permission denied accessing brain directory '{p}': {exc}") from exc
            except OSError:
                missing.append(str(p))
                continue
            if not stat.S_ISDIR(st.st_mode):
                missing.append(str(p))
                continue
            try:
                os.listdir(p)
            except PermissionError as exc:
                raise PermissionError(f"Permission denied listing brain directory '{p}': {exc}") from exc
            resolved.append(p)
        if missing:
            raise FileNotFoundError(", ".join(missing))
        return resolved

    readable: list[Path] = []
    blocked: list[tuple[Path, PermissionError]] = []
    for p in DEFAULT_BRAIN_CANDIDATES:
        try:
            st = os.stat(p)
        except PermissionError as exc:
            blocked.append((p, exc))
            continue
        except OSError:
            continue
        if not stat.S_ISDIR(st.st_mode):
            continue
        try:
            os.listdir(p)
        except PermissionError as exc:
            # Directory physically exists (stat succeeded) yet listing is blocked -> hard sandbox denial!
            raise PermissionError(f"Permission denied listing existing brain directory '{p}': {exc}") from exc
        readable.append(p)

    if blocked and not readable:
        first_p, first_exc = blocked[0]
        raise PermissionError(
            f"Permission denied accessing default brain directories ({', '.join(str(x) for x, _ in blocked)}): {first_exc}"
        ) from first_exc
    return readable


def select_transcript_file(conv_dir: Path) -> tuple[Path, float] | None:
    logs_dir = conv_dir / ".system_generated" / "logs"
    for fname in ("transcript_full.jsonl", "transcript.jsonl"):
        candidate = logs_dir / fname
        try:
            st = os.stat(candidate)
        except PermissionError as exc:
            raise PermissionError(f"Permission denied stat-ing transcript '{candidate}': {exc}") from exc
        except OSError:
            continue
        if stat.S_ISREG(st.st_mode):
            return candidate, st.st_mtime
    return None


def discover_candidate_transcripts(brain_dirs: list[Path], cutoff_epoch: float) -> list[tuple[str, Path]]:
    seen_ids: set[str] = set()
    found: list[tuple[str, Path]] = []
    for bdir in brain_dirs:
        try:
            child_names = sorted(os.listdir(bdir))
        except PermissionError as exc:
            raise PermissionError(f"Permission denied listing brain directory '{bdir}': {exc}") from exc
        except OSError:
            continue
        for cname in child_names:
            if cname in seen_ids:
                continue
            child = bdir / cname
            try:
                cst = os.stat(child)
            except PermissionError as exc:
                raise PermissionError(f"Permission denied stat-ing conversation dir '{child}': {exc}") from exc
            except OSError:
                continue
            if not stat.S_ISDIR(cst.st_mode):
                continue
            picked = select_transcript_file(child)
            if picked is None:
                continue
            tpath, mtime = picked
            if mtime < cutoff_epoch:
                continue
            seen_ids.add(cname)
            found.append((cname, tpath))
    return found


def _empty_raw_conv(conv_id: str, tpath: Path) -> dict[str, Any]:
    return {
        "conversation_id": conv_id,
        "transcript_path": str(tpath),
        "child_subagents": [],
        "workspace_uris": [],
        "project_votes": Counter(),
        "window_events": 0,
        "corrupt_lines": 0,
        "is_subagent_source": False,
        "user_turns_total": 0,
        "user_turns_window": 0,
        "first_user_prompt": "",
        "planner_steps": 0,
        "fresh_input_tokens": 0,
        "cache_read_tokens": 0,
        "output_tokens": 0,
        "tool_counts": Counter(),
        "subagent_spawns": Counter(),
        "swarm_actions": Counter(),
        "skills_activated": [],
        "references_read": [],
        "mutated_files": Counter(),
        "mutated_last_line": {},
        "commands_total": 0,
        "failed_commands": 0,
        "eperm_hits": 0,
        "eperm_retry_violation": False,
        "python_dash_c": [],
        "command_failures": [],
        "user_corrections": [],
    }


def _record_tool_call(
    tc: dict[str, Any],
    rec: dict[str, Any],
    in_window: bool,
    repo_cache: dict[str, str | None],
    pending_cmds: list[tuple[str, bool]],
    jsonl_line: int,
) -> str:
    name = str(tc.get("name") or "unknown")
    raw_args = tc.get("args") or {}
    args = {k: parse_arg_val(v) for k, v in raw_args.items()} if isinstance(raw_args, dict) else {}

    if name in ("read_file", "write_file", "edit_file"):
        fpath = str(args.get("Path") or "")
        repo = infer_repo_root_for_path(fpath, repo_cache)
        if repo:
            weight = 5 if name in ("write_file", "edit_file") else 1
            rec["project_votes"][repo] += weight
        if in_window:
            if name == "read_file":
                sk = detect_skill_name(fpath)
                if sk and sk not in rec["skills_activated"]:
                    rec["skills_activated"].append(sk)
                if "/references/" in fpath.replace("\\", "/"):
                    ref_name = f"{Path(fpath).parents[1].name}/{Path(fpath).name}" if len(Path(fpath).parents) >= 2 else Path(fpath).name
                    if ref_name not in rec["references_read"]:
                        rec["references_read"].append(ref_name)
            elif repo is not None or (
                not is_system_or_scratch_path(fpath)
                and not any(fpath.replace("\\", "/").startswith(pfx) for pfx in EPHEMERAL_ROOT_PREFIXES)
            ):
                norm_mut = str(Path(fpath).resolve()) if Path(fpath).exists() else fpath
                rec["mutated_files"][norm_mut] += 1
                rec["mutated_last_line"][norm_mut] = jsonl_line

    if not in_window:
        return name

    rec["tool_counts"][name] += 1
    if name == "run_command":
        cmd = str(args.get("CommandLine") or "")
        bypass_sb = bool(args.get("BypassSandbox"))
        rec["commands_total"] += 1
        pending_cmds.append((cmd, bypass_sb))
        if PYTHON_DASH_C_RE.search(strip_heredoc_bodies(cmd)):
            rec["python_dash_c"].append(compact_one_line(cmd, 160))
    elif name == "invoke_subagent":
        rec["subagent_spawns"][str(args.get("TypeName") or "unknown")] += 1
    elif name == "swarm":
        rec["swarm_actions"][str(args.get("action") or "unknown")] += 1
    return name


def parse_single_transcript(
    conv_id: str,
    tpath: Path,
    window_start: datetime,
    window_end: datetime,
    repo_cache: dict[str, str | None],
    incremental: bool = False,
) -> dict[str, Any]:
    rec = _empty_raw_conv(conv_id, tpath)
    try:
        lines = tpath.read_text(encoding="utf-8", errors="replace").splitlines()
    except PermissionError as exc:
        raise PermissionError(f"Permission denied reading transcript '{tpath}': {exc}") from exc
    except OSError:
        return rec

    file_mtime_dt = datetime.fromtimestamp(tpath.stat().st_mtime, tz=timezone.utc)
    last_seen_dt: datetime | None = None
    last_agent_summary = ""
    pending_cmds: list[tuple[str, bool]] = []
    sandboxed_eperm_streak = 0
    sandboxed_eperm_cmds: set[str] = set()

    for lineno, raw_line in enumerate(lines, start=1):
        if not raw_line.strip():
            continue
        try:
            step = json.loads(raw_line)
        except json.JSONDecodeError:
            rec["corrupt_lines"] += 1
            continue
        if not isinstance(step, dict):
            continue

        parsed_dt = parse_iso_utc(str(step.get("created_at") or ""))
        if parsed_dt is not None:
            last_seen_dt = parsed_dt
        step_dt = parsed_dt or last_seen_dt or file_mtime_dt
        in_window = (window_start < step_dt <= window_end) if incremental else (window_start <= step_dt <= window_end)
        stype = str(step.get("type") or "")
        content = str(step.get("content") or "")

        if stype == "GENERIC" and "Created the following subagent:" in content:
            sm = SUBAGENT_CREATED_RE.search(content)
            if sm:
                sub_info = parse_arg_val(sm.group(1))
                if isinstance(sub_info, dict):
                    cid = str(sub_info.get("conversationId") or "")
                    if cid and cid not in rec["child_subagents"]:
                        rec["child_subagents"].append(cid)
                    for uri in sub_info.get("workspaceUris") or []:
                        u_str = str(uri)
                        if u_str.startswith("file://"):
                            raw_wpath = urllib.parse.unquote(u_str[len("file://") :])
                            canon_wpath = infer_repo_root_for_path(raw_wpath, repo_cache) or str(Path(raw_wpath).resolve())
                            if canon_wpath not in rec["workspace_uris"]:
                                rec["workspace_uris"].append(canon_wpath)
                            rec["project_votes"][canon_wpath] += 4

        if in_window:
            rec["window_events"] += 1

        if stype == "USER_INPUT":
            src_tag = str(step.get("source") or "")
            if rec["user_turns_total"] == 0 and src_tag in {"AGENT", "SUBAGENT", "SYSTEM"}:
                rec["is_subagent_source"] = True
            rec["user_turns_total"] += 1
            cleaned_req = clean_user_text(content)
            if cleaned_req and not rec["first_user_prompt"]:
                rec["first_user_prompt"] = compact_one_line(cleaned_req, 180)
            if in_window:
                rec["user_turns_window"] += 1
                is_slash_only = cleaned_req.startswith("/") and len(cleaned_req.split()) == 1
                if rec["user_turns_total"] > 1 and cleaned_req and not is_slash_only and CORRECTION_PATTERNS.search(cleaned_req):
                    rec["user_corrections"].append(
                        {
                            "step_index": int(step.get("step_index") or -1),
                            "jsonl_line": lineno,
                            "timestamp": step_dt.astimezone(SHANGHAI_TZ).isoformat(timespec="seconds"),
                            "user_snippet": compact_one_line(cleaned_req, 200),
                            "preceding_agent_action": last_agent_summary or "(none recorded)",
                        }
                    )

        elif stype == "PLANNER_RESPONSE":
            tcs = step.get("tool_calls") or []
            called_names = [
                _record_tool_call(tc, rec, in_window, repo_cache, pending_cmds, lineno)
                for tc in tcs
                if isinstance(tc, dict)
            ]
            summary_bits: list[str] = []
            if called_names:
                summary_bits.append("tools=[" + ",".join(called_names[:5]) + "]")
            if content.strip():
                summary_bits.append(compact_one_line(content, 120))
            if summary_bits:
                last_agent_summary = " | ".join(summary_bits)

            if in_window:
                rec["planner_steps"] += 1
                rec["fresh_input_tokens"] += int(step.get("input_tokens") or 0)
                rec["cache_read_tokens"] += int(step.get("cache_read_tokens") or 0)
                rec["output_tokens"] += int(step.get("output_tokens") or 0)

        elif stype == "GENERIC" and in_window:
            if READ_FILE_HEADER_RE.match(content):
                continue
            header_prefix = content.split("Command output:", 1)[0]
            m_exit = EXIT_LINE_RE.search(header_prefix)
            if m_exit:
                exit_code = int(m_exit.group(1))
                last_cmd, was_bypass = pending_cmds.pop(0) if pending_cmds else ("(command unavailable)", False)
                if exit_code == 0:
                    sandboxed_eperm_streak = 0
                else:
                    rec["failed_commands"] += 1
                    cmd_out_body = content.split("Command output:", 1)[-1]
                    non_pass_body = "\n".join(
                        ln for ln in cmd_out_body.splitlines() if not ln.lstrip().startswith(("[PASS]", "PASS "))
                    )
                    is_eperm = bool(EPERM_OUTPUT_RE.search(non_pass_body))
                    if is_eperm:
                        rec["eperm_hits"] += 1
                        if was_bypass:
                            sandboxed_eperm_streak = 0
                        else:
                            sandboxed_eperm_streak += 1
                            norm_cmd = compact_one_line(last_cmd, 160)
                            if sandboxed_eperm_streak >= 2 or norm_cmd in sandboxed_eperm_cmds:
                                rec["eperm_retry_violation"] = True
                            sandboxed_eperm_cmds.add(norm_cmd)
                    elif was_bypass:
                        sandboxed_eperm_streak = 0
                    if len(rec["command_failures"]) < 5:
                        err_tail = compact_one_line(cmd_out_body, 160)
                        rec["command_failures"].append(
                            {
                                "step_index": int(step.get("step_index") or -1),
                                "jsonl_line": lineno,
                                "exit_code": exit_code,
                                "command": compact_one_line(last_cmd, 150),
                                "is_eperm": is_eperm,
                                "error_snippet": err_tail,
                            }
                        )

    return rec


def resolve_root_conversations(raw_map: dict[str, dict[str, Any]]) -> tuple[dict[str, str], set[str]]:
    parent_of: dict[str, str] = {}
    for cid, rec in raw_map.items():
        for child_id in rec["child_subagents"]:
            if child_id != cid:
                parent_of[child_id] = cid

    root_of: dict[str, str] = {}
    for cid in raw_map:
        cur = cid
        seen = {cur}
        while cur in parent_of and parent_of[cur] not in seen:
            cur = parent_of[cur]
            seen.add(cur)
        root_of[cid] = cur
    return root_of, set(parent_of.keys())


def build_tree_rollups(
    raw_map: dict[str, dict[str, Any]],
    project_filter: str | None,
) -> list[dict[str, Any]]:
    root_of, all_children = resolve_root_conversations(raw_map)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for cid, rec in raw_map.items():
        grouped[root_of[cid]].append(rec)

    filter_norm = str(Path(project_filter).resolve()) if project_filter else None
    trees: list[dict[str, Any]] = []

    for root_id, members in grouped.items():
        win_events = sum(m["window_events"] for m in members)
        if win_events == 0:
            continue

        votes: Counter[str] = Counter()
        for m in members:
            votes.update(m["project_votes"])
        primary_project = votes.most_common(1)[0][0] if votes else "(unscoped / general)"
        if filter_norm and primary_project != filter_norm:
            continue

        root_rec = raw_map.get(root_id, members[0])
        is_orphan_subagent = (
            (root_id in all_children)
            or (root_rec["user_turns_total"] == 0)
            or bool(root_rec["is_subagent_source"])
        )
        fresh_in = sum(m["fresh_input_tokens"] for m in members)
        cache_rd = sum(m["cache_read_tokens"] for m in members)
        out_tok = sum(m["output_tokens"] for m in members)
        prompt_total = fresh_in + cache_rd
        cache_ratio = round(cache_rd / prompt_total, 4) if prompt_total > 0 else 0.0

        tools: Counter[str] = Counter()
        mutated: Counter[str] = Counter()
        mutated_lines: dict[str, int] = {}
        subagents: Counter[str] = Counter()
        swarms: Counter[str] = Counter()
        skills: list[str] = []
        refs: list[str] = []
        py_c: list[str] = []
        cmd_fails: list[dict[str, Any]] = []
        corrections: list[dict[str, Any]] = []

        for m in members:
            tools.update(m["tool_counts"])
            mutated.update(m["mutated_files"])
            mutated_lines.update(m["mutated_last_line"])
            subagents.update(m["subagent_spawns"])
            swarms.update(m["swarm_actions"])
            for s in m["skills_activated"]:
                if s not in skills:
                    skills.append(s)
            for r in m["references_read"]:
                if r not in refs:
                    refs.append(r)
            py_c.extend(m["python_dash_c"])
            cmd_fails.extend(m["command_failures"])
            for corr in m["user_corrections"]:
                corrections.append({**corr, "conversation_id": m["conversation_id"]})

        trees.append(
            {
                "root_conversation_id": root_id,
                "is_orphan_subagent": is_orphan_subagent,
                "member_count": len(members),
                "subagent_transcripts_active": sum(1 for m in members if m["conversation_id"] != root_id and m["window_events"] > 0),
                "primary_project": primary_project,
                "touched_projects": [p for p, _ in votes.most_common(4)],
                "first_user_prompt": root_rec["first_user_prompt"],
                "user_turns": sum(m["user_turns_window"] for m in members if m["conversation_id"] == root_id) or sum(m["user_turns_window"] for m in members),
                "planner_steps": sum(m["planner_steps"] for m in members),
                "total_tool_calls": sum(tools.values()),
                "tool_counts": dict(tools),
                "tokens": {
                    "fresh_input": fresh_in,
                    "cache_read": cache_rd,
                    "output": out_tok,
                    "cache_hit_ratio": cache_ratio,
                },
                "commands_total": sum(m["commands_total"] for m in members),
                "failed_commands": sum(m["failed_commands"] for m in members),
                "eperm_hits": sum(m["eperm_hits"] for m in members),
                "eperm_retry_violation": any(bool(m.get("eperm_retry_violation")) for m in members),
                "corrupt_lines": sum(m["corrupt_lines"] for m in members),
                "python_dash_c": py_c[:5],
                "skills_activated": skills,
                "references_read": refs,
                "subagents_spawned": dict(subagents),
                "swarm_actions": dict(swarms),
                "mutated_files": dict(mutated),
                "mutated_last_line": mutated_lines,
                "command_failures": cmd_fails[:6],
                "user_corrections": corrections,
            }
        )

    trees.sort(key=lambda t: (-t["planner_steps"], t["root_conversation_id"]))
    return trees


def scan_git_fix_pulse(
    project_paths: list[str],
    window_start: datetime,
    skip_zero_fix_ephemeral: bool = True,
) -> list[dict[str, Any]]:
    since_iso = window_start.isoformat(timespec="seconds")
    pulses: list[dict[str, Any]] = []
    for raw_proj in sorted(set(project_paths)):
        if not raw_proj.startswith("/"):
            continue
        p = Path(raw_proj)
        if not (p / ".git").exists():
            continue
        try:
            proc = subprocess.run(
                [
                    "git",
                    "--no-optional-locks",
                    "-C",
                    str(p),
                    "log",
                    f"--since={since_iso}",
                    "--no-merges",
                    "--name-only",
                    "--pretty=format:__COMMIT__|%h|%s",
                ],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if proc.returncode != 0 or not proc.stdout.strip():
            continue

        total_commits = 0
        fix_commits: list[str] = []
        fix_file_touches: Counter[str] = Counter()
        for block in proc.stdout.split("__COMMIT__|"):
            if not block.strip():
                continue
            lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
            header = lines[0]
            sha, _, subj = header.partition("|")
            total_commits += 1
            if FIX_COMMIT_RE.search(subj):
                fix_commits.append(f"{sha}: {compact_one_line(subj, 100)}")
                for touched in set(lines[1:]):
                    fix_file_touches[touched] += 1

        if total_commits > 0:
            if skip_zero_fix_ephemeral and not fix_commits and is_ephemeral_project_path(str(p)):
                continue
            repeat_fix_files = [
                {"file": f, "fix_commits_in_window": c}
                for f, c in fix_file_touches.most_common(5)
                if c >= 2
            ]
            pulses.append(
                {
                    "project": str(p),
                    "total_commits": total_commits,
                    "fix_commit_count": len(fix_commits),
                    "fix_commits": fix_commits[:6],
                    "repeat_fix_files": repeat_fix_files,
                }
            )
    return pulses


def extract_badcase_slices(trees: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    corrections: list[dict[str, Any]] = []
    churn_hotspots: list[dict[str, Any]] = []
    cmd_friction: list[dict[str, Any]] = []
    routing_anomalies: list[dict[str, Any]] = []

    for t in trees:
        cid = t["root_conversation_id"]
        proj = t["primary_project"]

        for corr in t["user_corrections"]:
            corrections.append(
                {
                    "root_conversation_id": cid,
                    "conversation_id": corr.get("conversation_id", cid),
                    "step_index": corr.get("step_index", -1),
                    "jsonl_line": corr.get("jsonl_line", 1),
                    "project": proj,
                    "timestamp": corr["timestamp"],
                    "user_snippet": corr["user_snippet"],
                    "preceding_agent_action": corr["preceding_agent_action"],
                }
            )

        for fpath, count in sorted(t["mutated_files"].items(), key=lambda kv: (-kv[1], kv[0])):
            if count >= 4 or (count >= 3 and t["failed_commands"] >= 2):
                churn_hotspots.append(
                    {
                        "root_conversation_id": cid,
                        "project": proj,
                        "file": fpath,
                        "mutations_in_session": count,
                        "last_mutation_jsonl_line": t["mutated_last_line"].get(fpath, 1),
                        "session_failed_commands": t["failed_commands"],
                        "skills_activated": t["skills_activated"],
                        "prompt_hint": t["first_user_prompt"],
                    }
                )

        if t["eperm_hits"] >= 2 or t.get("eperm_retry_violation") or t["python_dash_c"] or t["failed_commands"] >= 2:
            cmd_friction.append(
                {
                    "root_conversation_id": cid,
                    "project": proj,
                    "commands_total": t["commands_total"],
                    "failed_commands": t["failed_commands"],
                    "eperm_hits": t["eperm_hits"],
                    "eperm_retry_violation": bool(t.get("eperm_retry_violation")),
                    "python_dash_c_violations": t["python_dash_c"],
                    "sample_failures": t["command_failures"][:3],
                }
            )

        unique_mutated = len(t["mutated_files"])
        if (
            not t["is_orphan_subagent"]
            and t["planner_steps"] >= 10
            and (unique_mutated >= 3 or t["failed_commands"] >= 3)
            and not t["skills_activated"]
        ):
            routing_anomalies.append(
                {
                    "kind": "skill_under_activation",
                    "root_conversation_id": cid,
                    "project": proj,
                    "planner_steps": t["planner_steps"],
                    "unique_mutated_files": unique_mutated,
                    "failed_commands": t["failed_commands"],
                    "prompt_hint": t["first_user_prompt"],
                }
            )
        elif t["user_turns"] <= 1 and t["planner_steps"] <= 5 and unique_mutated <= 1 and t["skills_activated"] and t["references_read"]:
            routing_anomalies.append(
                {
                    "kind": "skill_over_activation_on_small_task",
                    "root_conversation_id": cid,
                    "project": proj,
                    "planner_steps": t["planner_steps"],
                    "skills_activated": t["skills_activated"],
                    "references_read": t["references_read"],
                    "prompt_hint": t["first_user_prompt"],
                }
            )

        prompt_toks = t["tokens"]["fresh_input"] + t["tokens"]["cache_read"]
        if t["planner_steps"] >= 5 and prompt_toks >= 30_000 and t["tokens"]["cache_hit_ratio"] < 0.70:
            routing_anomalies.append(
                {
                    "kind": "low_prefix_kv_cache_ratio",
                    "root_conversation_id": cid,
                    "project": proj,
                    "planner_steps": t["planner_steps"],
                    "cache_hit_ratio": t["tokens"]["cache_hit_ratio"],
                    "fresh_input_tokens": t["tokens"]["fresh_input"],
                }
            )

    churn_hotspots.sort(key=lambda x: (-x["mutations_in_session"], -x["session_failed_commands"]))
    cmd_friction.sort(key=lambda x: (-int(x["eperm_retry_violation"]), -x["failed_commands"], -len(x["python_dash_c_violations"])))
    return {
        "user_correction_incidents": corrections[:10],
        "same_file_churn_hotspots": churn_hotspots[:10],
        "command_and_sandbox_friction": cmd_friction[:10],
        "skill_and_cache_anomalies": routing_anomalies[:10],
    }


def load_watermark(wm_path: Path) -> dict[str, Any]:
    if not wm_path.is_file():
        return {}
    try:
        data = json.loads(wm_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_watermark_atomic(wm_path: Path, payload: dict[str, Any]) -> None:
    wm_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".wm_", suffix=".json", dir=str(wm_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp_name, wm_path)
    except OSError:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def aggregate_fleet_summary(
    trees: list[dict[str, Any]],
    prior_summary: dict[str, Any] | None,
    collapse_ephemeral: bool = True,
) -> dict[str, Any]:
    top_sessions = sum(1 for t in trees if not t["is_orphan_subagent"])
    sub_sessions = sum(t["subagent_transcripts_active"] for t in trees) + sum(1 for t in trees if t["is_orphan_subagent"])
    user_turns = sum(t["user_turns"] for t in trees)
    planner_steps = sum(t["planner_steps"] for t in trees)
    tool_calls = sum(t["total_tool_calls"] for t in trees)
    fresh_in = sum(t["tokens"]["fresh_input"] for t in trees)
    cache_rd = sum(t["tokens"]["cache_read"] for t in trees)
    out_tok = sum(t["tokens"]["output"] for t in trees)
    total_prompt = fresh_in + cache_rd
    cache_ratio = round(cache_rd / total_prompt, 4) if total_prompt > 0 else 0.0

    cmds_total = sum(t["commands_total"] for t in trees)
    cmds_failed = sum(t["failed_commands"] for t in trees)
    cmd_fail_rate = round(cmds_failed / cmds_total, 4) if cmds_total > 0 else 0.0
    eperm_total = sum(t["eperm_hits"] for t in trees)
    eperm_retry_sessions = sum(1 for t in trees if t.get("eperm_retry_violation"))
    py_c_total = sum(len(t["python_dash_c"]) for t in trees)
    corrections_total = sum(len(t["user_corrections"]) for t in trees)
    correction_rate = round(corrections_total / user_turns, 4) if user_turns > 0 else 0.0

    skill_counts: Counter[str] = Counter()
    project_rollup: dict[str, dict[str, Any]] = {}
    ephemeral_dirs_seen: set[str] = set()
    for t in trees:
        for sk in t["skills_activated"]:
            skill_counts[sk] += 1
        raw_proj = t["primary_project"]
        fold_ephemeral = collapse_ephemeral and is_ephemeral_project_path(raw_proj) and not t["user_corrections"]
        if fold_ephemeral:
            ephemeral_dirs_seen.add(raw_proj)
            proj = EPHEMERAL_BUCKET_LABEL
        else:
            proj = raw_proj
        slot = project_rollup.setdefault(
            proj,
            {
                "project": proj,
                "conversations": 0,
                "user_turns": 0,
                "planner_steps": 0,
                "output_tokens": 0,
                "cache_hit_ratio_sum_rd": 0,
                "cache_hit_ratio_sum_tot": 0,
                "failed_commands": 0,
                "user_corrections": 0,
                "skills_activated": Counter(),
            },
        )
        slot["conversations"] += 1
        slot["user_turns"] += t["user_turns"]
        slot["planner_steps"] += t["planner_steps"]
        slot["output_tokens"] += t["tokens"]["output"]
        slot["cache_hit_ratio_sum_rd"] += t["tokens"]["cache_read"]
        slot["cache_hit_ratio_sum_tot"] += t["tokens"]["fresh_input"] + t["tokens"]["cache_read"]
        slot["failed_commands"] += t["failed_commands"]
        slot["user_corrections"] += len(t["user_corrections"])
        for sk in t["skills_activated"]:
            slot["skills_activated"][sk] += 1

    if EPHEMERAL_BUCKET_LABEL in project_rollup:
        project_rollup[EPHEMERAL_BUCKET_LABEL]["ephemeral_dir_count"] = len(ephemeral_dirs_seen)

    per_project_list: list[dict[str, Any]] = []
    for slot in sorted(project_rollup.values(), key=lambda s: (-s["planner_steps"], s["project"])):
        tot_p = slot.pop("cache_hit_ratio_sum_tot")
        rd_p = slot.pop("cache_hit_ratio_sum_rd")
        slot["cache_hit_ratio"] = round(rd_p / tot_p, 4) if tot_p > 0 else 0.0
        slot["skills_activated"] = dict(slot["skills_activated"])
        per_project_list.append(slot)

    current = {
        "top_level_conversations": top_sessions,
        "active_subagent_transcripts": sub_sessions,
        "user_turns": user_turns,
        "planner_steps": planner_steps,
        "total_tool_calls": tool_calls,
        "tokens": {
            "fresh_input": fresh_in,
            "cache_read": cache_rd,
            "output": out_tok,
            "cache_hit_ratio": cache_ratio,
        },
        "commands": {
            "total": cmds_total,
            "failed": cmds_failed,
            "failure_rate": cmd_fail_rate,
            "eperm_hits": eperm_total,
            "eperm_retry_violation_sessions": eperm_retry_sessions,
            "python_dash_c_violations": py_c_total,
        },
        "steering": {
            "user_corrections": corrections_total,
            "correction_rate_per_turn": correction_rate,
        },
        "skill_activation_counts": dict(skill_counts.most_common()),
        "per_project": per_project_list,
    }

    if isinstance(prior_summary, dict) and prior_summary.get("top_level_conversations") is not None:
        prev_tok = prior_summary.get("tokens") or {}
        prev_cmd = prior_summary.get("commands") or {}
        prev_str = prior_summary.get("steering") or {}
        current["delta_vs_previous_run"] = {
            "conversations_delta": top_sessions - int(prior_summary.get("top_level_conversations") or 0),
            "cache_hit_ratio_delta": round(cache_ratio - float(prev_tok.get("cache_hit_ratio") or 0.0), 4),
            "command_failure_rate_delta": round(cmd_fail_rate - float(prev_cmd.get("failure_rate") or 0.0), 4),
            "user_corrections_delta": corrections_total - int(prev_str.get("user_corrections") or 0),
        }
    return current


def render_markdown_digest(digest: dict[str, Any]) -> str:
    win = digest["window"]
    s = digest["summary"]
    tok = s["tokens"]
    cmd = s["commands"]
    st = s["steering"]
    slices = digest["badcase_slices"]

    lines = [
        f"# Agent Telemetry Digest ({win['report_date_shanghai']})",
        "",
        f"- **Window (`Asia/Shanghai`)**: `{win['start_shanghai']}` -> `{win['end_shanghai']}` (`{win['duration_hours']}h`, mode=`{win['mode']}`)",
        f"- **Fleet Volume**: `{s['top_level_conversations']}` user conversations (+ `{s['active_subagent_transcripts']}` active subagent runs) | `{s['user_turns']}` user turns | `{s['planner_steps']}` planner steps | `{s['total_tool_calls']}` tool calls",
        f"- **Token & Prefix KV-Cache**: fresh_in=`{tok['fresh_input']:,}` | cache_read=`{tok['cache_read']:,}` (**`{tok['cache_hit_ratio']*100:.1f}%`** hit) | output=`{tok['output']:,}`",
        f"- **Command & Rule Hygiene**: `{cmd['total']}` cmds, `{cmd['failed']}` failed (**`{cmd['failure_rate']*100:.1f}%`**) | `EPERM` hits=`{cmd['eperm_hits']}` (retry-violation sessions=`{cmd['eperm_retry_violation_sessions']}`) | `python3 -c` violations=`{cmd['python_dash_c_violations']}`",
        f"- **User Mid-Flight Corrections**: `{st['user_corrections']}` incident(s) (**`{st['correction_rate_per_turn']*100:.1f}%`** of user turns)",
        f"- **Skills Activated**: `{json.dumps(s['skill_activation_counts'], ensure_ascii=False)}`",
    ]
    if "delta_vs_previous_run" in s:
        d = s["delta_vs_previous_run"]
        lines.append(
            f"- **Delta vs Previous Run**: convs=`{d['conversations_delta']:+d}` | cache_hit=`{d['cache_hit_ratio_delta']*100:+.1f}pp` | cmd_fail=`{d['command_failure_rate_delta']*100:+.1f}pp` | corrections=`{d['user_corrections_delta']:+d}`"
        )

    lines.extend(["", "## 1. Per-Project Breakdown"])
    if not s["per_project"]:
        lines.append("- *(No active Agent conversations recorded in this time window.)*")
    for p in s["per_project"]:
        eph_cnt = p.get("ephemeral_dir_count")
        proj_disp = f"{p['project']} ({eph_cnt} dirs)" if eph_cnt else p["project"]
        lines.append(
            f"- **`{proj_disp}`**: `{p['conversations']}` conv(s), `{p['user_turns']}` turns, `{p['planner_steps']}` steps, cache=`{p['cache_hit_ratio']*100:.1f}%`, out_tok=`{p['output_tokens']:,}`, failed_cmds=`{p['failed_commands']}`, corrections=`{p['user_corrections']}`, skills=`{p['skills_activated']}`"
        )

    lines.extend(["", "## 2. Badcase & Friction Slices"])
    lines.append(f"### 2.1 User Corrections (`{len(slices['user_correction_incidents'])}`)")
    for item in slices["user_correction_incidents"]:
        lines.append(
            f"- [{item['root_conversation_id'][:8]}](conversation://{item['root_conversation_id']}) (`{item['project']}`, `{item['timestamp']}`, step=`{item['step_index']}`, line=`L{item['jsonl_line']}`): User=`\"{item['user_snippet']}\"` <= Prior=`{item['preceding_agent_action']}`"
        )

    lines.append(f"### 2.2 Same-File Churn / Suspected Point-Fix Loops (`{len(slices['same_file_churn_hotspots'])}`)")
    for item in slices["same_file_churn_hotspots"]:
        lines.append(
            f"- [{item['root_conversation_id'][:8]}](conversation://{item['root_conversation_id']}) (`{item['project']}`, line=`L{item['last_mutation_jsonl_line']}`): `{item['file']}` mutated **`{item['mutations_in_session']}x`** (failed_cmds=`{item['session_failed_commands']}`, skills=`{item['skills_activated']}`)"
        )

    lines.append(f"### 2.3 Command, Sandbox `EPERM` & `python3 -c` Friction (`{len(slices['command_and_sandbox_friction'])}`)")
    for item in slices["command_and_sandbox_friction"]:
        lines.append(
            f"- [{item['root_conversation_id'][:8]}](conversation://{item['root_conversation_id']}) (`{item['project']}`): failed=`{item['failed_commands']}/{item['commands_total']}`, eperm_hits=`{item['eperm_hits']}` (retry_violation=`{item['eperm_retry_violation']}`), py_-c=`{len(item['python_dash_c_violations'])}` | samples=`{json.dumps(item['sample_failures'], ensure_ascii=False)}`"
        )

    lines.append(f"### 2.4 Skill Routing & KV-Cache Anomalies (`{len(slices['skill_and_cache_anomalies'])}`)")
    for item in slices["skill_and_cache_anomalies"]:
        lines.append(f"- `{item['kind']}` in [{item['root_conversation_id'][:8]}](conversation://{item['root_conversation_id']}): `{json.dumps(item, ensure_ascii=False)}`")

    lines.extend(["", "## 3. Active-Project Git `fix:` Commit Pulse"])
    if not digest["git_fix_pulse"]:
        lines.append("- *(No Git commits detected in active project roots during this window.)*")
    for gp in digest["git_fix_pulse"]:
        lines.append(
            f"- **`{gp['project']}`**: `{gp['total_commits']}` commit(s), **`{gp['fix_commit_count']}`** `fix:` commit(s) | repeat_fix_files=`{json.dumps(gp['repeat_fix_files'], ensure_ascii=False)}`"
        )

    spot_checks = digest.get("embedded_spot_checks") or []
    if spot_checks:
        lines.extend(["", f"## 4. Embedded Spot-Check Excerpts (`{len(spot_checks)}`)"])
        for sc in spot_checks:
            lines.append(
                f"### [{sc['conversation_id'][:8]}](conversation://{sc['conversation_id']}) (`{sc['reason']}`, center=`L{sc['center_line']}`)"
            )
            for ex_ln in sc.get("excerpt") or []:
                lines.append(f"- `{ex_ln}`")

    return "\n".join(lines) + "\n"


def _summarize_transcript_step_line(lineno: int, raw_line: str) -> str:
    try:
        step = json.loads(raw_line)
    except json.JSONDecodeError:
        return f"L{lineno}: (corrupt jsonl line)"
    if not isinstance(step, dict):
        return f"L{lineno}: (non-object jsonl line)"
    stype = str(step.get("type") or "UNKNOWN")
    sidx = step.get("step_index", "?")
    if stype == "USER_INPUT":
        txt = compact_one_line(clean_user_text(str(step.get("content") or "")), 160)
        return f"L{lineno} [step={sidx} USER]: {txt}"
    if stype == "PLANNER_RESPONSE":
        tcs = [str(tc.get("name") or "?") for tc in (step.get("tool_calls") or []) if isinstance(tc, dict)]
        msg = compact_one_line(str(step.get("content") or ""), 120)
        return f"L{lineno} [step={sidx} PLANNER tools={tcs[:5]}]: {msg}"
    body = compact_one_line(str(step.get("content") or ""), 160)
    return f"L{lineno} [step={sidx} {stype}]: {body}"


def extract_embedded_spot_checks(
    badcase_slices: dict[str, list[dict[str, Any]]],
    raw_map: dict[str, dict[str, Any]],
    max_slices: int = 3,
    radius: int = 6,
) -> list[dict[str, Any]]:
    targets: list[tuple[str, int, str]] = []
    seen_cids: set[str] = set()
    for item in badcase_slices.get("user_correction_incidents") or []:
        cid = str(item.get("conversation_id") or item.get("root_conversation_id") or "")
        if cid and cid not in seen_cids:
            seen_cids.add(cid)
            targets.append((cid, int(item.get("jsonl_line") or 1), "user_correction"))
    for item in badcase_slices.get("same_file_churn_hotspots") or []:
        cid = str(item.get("root_conversation_id") or "")
        if cid and cid not in seen_cids:
            seen_cids.add(cid)
            targets.append((cid, int(item.get("last_mutation_jsonl_line") or 1), "same_file_churn"))
    for item in badcase_slices.get("command_and_sandbox_friction") or []:
        cid = str(item.get("root_conversation_id") or "")
        samples = item.get("sample_failures") or []
        line_no = int(samples[0].get("jsonl_line") or 1) if samples else 1
        if cid and cid not in seen_cids:
            seen_cids.add(cid)
            targets.append((cid, line_no, "command_or_sandbox_friction"))

    embedded: list[dict[str, Any]] = []
    for cid, center, reason in targets[:max_slices]:
        rec = raw_map.get(cid)
        if not rec:
            continue
        tpath = Path(str(rec.get("transcript_path") or ""))
        try:
            all_lines = tpath.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        lo = max(1, center - radius)
        hi = min(len(all_lines), center + radius)
        excerpt = [_summarize_transcript_step_line(idx, all_lines[idx - 1]) for idx in range(lo, hi + 1)]
        embedded.append(
            {
                "conversation_id": cid,
                "reason": reason,
                "center_line": center,
                "transcript_path": str(tpath),
                "excerpt": excerpt,
            }
        )
    return embedded


def try_load_fresh_digest(
    out_dir: Path,
    now_utc: datetime,
    max_age_minutes: float,
    project_filter: str | None,
) -> dict[str, Any] | None:
    if max_age_minutes <= 0 or not out_dir.is_dir():
        return None
    expected_filter = str(Path(project_filter).resolve()) if project_filter else None
    candidates = sorted(out_dir.glob(".telemetry_digest_*.json"), reverse=True)[:2]
    for cpath in candidates:
        try:
            data = json.loads(cpath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict) or "window" not in data or "summary" not in data or "badcase_slices" not in data:
            continue
        win = data["window"]
        end_dt = parse_iso_utc(str(win.get("end_utc") or ""))
        if end_dt is None:
            continue
        age_sec = (now_utc - end_dt).total_seconds()
        if age_sec < -60.0 or age_sec > max_age_minutes * 60.0:
            continue
        if (win.get("project_filter") or None) != expected_filter:
            continue
        return data
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Incremental Cross-Project Agent Telemetry & Badcase Slicer")
    parser.add_argument("--brain-dir", action="append", help="Explicit Antigravity brain directory (repeatable)")
    parser.add_argument("--output-dir", default="reports/daily", help="Target report directory relative to current project (default: reports/daily)")
    parser.add_argument("--since-last-run", action="store_true", help="Resume from <output-dir>/.telemetry_watermark.json if available")
    parser.add_argument("--since-hours", type=float, default=24.0, help="Fallback rolling window in hours (default: 24)")
    parser.add_argument("--max-catchup-hours", type=float, default=168.0, help="Maximum watermark catch-up span in hours (default: 168)")
    parser.add_argument("--now", help="Override current ISO-8601 timestamp (for deterministic testing)")
    parser.add_argument("--project-filter", help="Restrict report to conversations attributed to this project directory")
    parser.add_argument(
        "--reuse-fresh-digest-minutes",
        type=float,
        default=0.0,
        help="If >0 and a matching <output-dir>/.telemetry_digest_*.json is newer than N minutes, reuse it without reading brain dirs",
    )
    parser.add_argument(
        "--embed-badcase-context",
        action="store_true",
        help="Embed compact +/-6 line step excerpts for up to 3 top badcase slices inside the JSON/Markdown digest",
    )
    parser.add_argument("--write-digest", action="store_true", help="Write structured JSON digest to <output-dir>/.telemetry_digest_<date>.json")
    parser.add_argument("--update-watermark", action="store_true", help="Atomically advance <output-dir>/.telemetry_watermark.json")
    parser.add_argument("--json", action="store_true", help="Emit JSON output to stdout instead of Markdown brief")
    args = parser.parse_args()

    now_utc = parse_iso_utc(args.now) if args.now else datetime.now(timezone.utc)
    if now_utc is None:
        sys.stderr.write(f"Error: invalid --now ISO-8601 timestamp: {args.now}\n")
        return 2

    out_dir = Path(args.output_dir).expanduser().resolve()
    reused = try_load_fresh_digest(out_dir, now_utc, args.reuse_fresh_digest_minutes, args.project_filter)
    if reused is not None:
        if args.json:
            print(json.dumps(reused, ensure_ascii=False, indent=2))
        else:
            print(render_markdown_digest(reused), end="")
        return 0

    try:
        brain_dirs = _resolve_brain_dirs(args.brain_dir)
    except FileNotFoundError as exc:
        sys.stderr.write(f"Error: brain directory not found: {exc}\n")
        return 2
    except PermissionError as exc:
        sys.stderr.write(
            f"[daily_agent_telemetry] ERROR (exit=3): Sandbox/OS blocked brain directory access ({exc}). "
            "Refusing to emit false-zero digest or advance watermark.\n"
        )
        return 3

    wm_path = out_dir / ".telemetry_watermark.json"
    wm_state = load_watermark(wm_path)

    window_mode = "rolling_hours"
    window_start = now_utc - timedelta(hours=max(0.1, args.since_hours))
    if args.since_last_run:
        prev_end = parse_iso_utc(str(wm_state.get("last_window_end_utc") or ""))
        if prev_end is not None and prev_end < now_utc:
            earliest_allowed = now_utc - timedelta(hours=max(1.0, args.max_catchup_hours))
            if prev_end < earliest_allowed:
                window_start = earliest_allowed
                window_mode = "watermark_clamped_max_catchup"
            else:
                window_start = prev_end
                window_mode = "watermark_incremental"

    cutoff_epoch = window_start.timestamp() - 86400.0
    try:
        candidates = discover_candidate_transcripts(brain_dirs, cutoff_epoch)
        repo_cache: dict[str, str | None] = {}
        is_incremental = window_mode.startswith("watermark_")
        raw_map = {
            cid: parse_single_transcript(cid, tpath, window_start, now_utc, repo_cache, incremental=is_incremental)
            for cid, tpath in candidates
        }
    except PermissionError as exc:
        sys.stderr.write(
            f"[daily_agent_telemetry] ERROR (exit=3): Sandbox/OS blocked transcript read ({exc}). "
            "Refusing to emit false-zero digest or advance watermark.\n"
        )
        return 3
    trees = build_tree_rollups(raw_map, args.project_filter)
    duration_h = round((now_utc - window_start).total_seconds() / 3600.0, 2)
    allow_delta = (not args.project_filter) and (
        is_incremental or abs(duration_h - float(wm_state.get("last_duration_hours") or 24.0)) <= 6.0
    )
    collapse_eph = not bool(args.project_filter)
    summary = aggregate_fleet_summary(
        trees,
        wm_state.get("last_summary") if allow_delta else None,
        collapse_ephemeral=collapse_eph,
    )
    badcase_slices = extract_badcase_slices(trees)
    raw_active_projects = sorted({t["primary_project"] for t in trees})
    git_pulse = scan_git_fix_pulse(raw_active_projects, window_start, skip_zero_fix_ephemeral=collapse_eph)

    end_sh = now_utc.astimezone(SHANGHAI_TZ)
    start_sh = window_start.astimezone(SHANGHAI_TZ)
    report_date = end_sh.strftime("%Y-%m-%d")
    resolved_filter = str(Path(args.project_filter).resolve()) if args.project_filter else None

    digest: dict[str, Any] = {
        "window": {
            "mode": window_mode,
            "report_date_shanghai": report_date,
            "start_utc": window_start.isoformat(timespec="seconds"),
            "end_utc": now_utc.isoformat(timespec="seconds"),
            "start_shanghai": start_sh.isoformat(timespec="seconds"),
            "end_shanghai": end_sh.isoformat(timespec="seconds"),
            "duration_hours": duration_h,
            "output_dir": str(out_dir),
            "report_target_path": str(out_dir / f"{report_date}.md"),
            "project_filter": resolved_filter,
            "brain_dirs_scanned": [str(p) for p in brain_dirs],
            "candidate_transcripts_inspected": len(candidates),
        },
        "summary": summary,
        "badcase_slices": badcase_slices,
        "git_fix_pulse": git_pulse,
        "active_conversations": [
            {
                "root_conversation_id": t["root_conversation_id"],
                "primary_project": t["primary_project"],
                "user_turns": t["user_turns"],
                "planner_steps": t["planner_steps"],
                "cache_hit_ratio": t["tokens"]["cache_hit_ratio"],
                "output_tokens": t["tokens"]["output"],
                "failed_commands": t["failed_commands"],
                "user_corrections": len(t["user_corrections"]),
                "skills_activated": t["skills_activated"],
                "first_user_prompt": t["first_user_prompt"],
            }
            for t in trees[:25]
        ],
    }

    if args.embed_badcase_context:
        digest["embedded_spot_checks"] = extract_embedded_spot_checks(badcase_slices, raw_map)

    if args.write_digest:
        out_dir.mkdir(parents=True, exist_ok=True)
        digest_file = out_dir / f".telemetry_digest_{report_date}.json"
        digest_file.write_text(json.dumps(digest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        digest["window"]["digest_json_path"] = str(digest_file)

    if args.update_watermark:
        save_watermark_atomic(
            wm_path,
            {
                "last_window_end_utc": now_utc.isoformat(),
                "last_duration_hours": duration_h,
                "last_report_date_shanghai": report_date,
                "updated_at_shanghai": end_sh.isoformat(timespec="seconds"),
                "last_summary": summary,
            },
        )

    if args.json:
        print(json.dumps(digest, ensure_ascii=False, indent=2))
    else:
        print(render_markdown_digest(digest), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
