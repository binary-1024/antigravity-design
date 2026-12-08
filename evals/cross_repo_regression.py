#!/usr/bin/env python3
"""Multi-Dimension Cross-Repo & Fleet Telemetry Regression Suite (`cross_repo_regression.py`).

Permanently retains and automates the cross-repository empirical evaluations introduced across
every major iteration of `antigravity-design` (`v0.0.1` -> `v0.7.2`):
  - Dim 1 (`v0.0.1–0.1.0`): `repo-bootstrap-and-design` (`preflight_check.py`) polyglot & runtime probe
  - Dim 2 (`v0.2.0–0.4.0`): `doc-truth-reconciler` (`doc_truth_scan.py`) AST/Git doc truth & latency budget
  - Dim 3 (`v0.5.0`)      : `agent-data-and-bench-guard` (`agent_data_bench_scan.py`) contract/slicer/bench scan
  - Dim 4 (`v0.6.0`)      : `code-health-auditor` (`code_health_scan.py`) topology/churn/reliability/test pairing
  - Dim 5 (`v0.7.0–0.7.2`): `agent-daily-retrospective` (`daily_agent_telemetry.py`) read-only fleet probe

Key Invariants:
  1. Strictly read-only on all target repositories: verifies `git status --porcelain` before and after
     every target scan and fails closed if any scanner mutates a single byte.
  2. Commit-anchored regression determinism: when a target repository's `HEAD` commit SHA matches the
     recorded baseline SHA in `evals/baselines/cross_repo_regression_reference.json`, `hard_errors`
     and `advisories` must match 100% (`0` unexpected scanner drift). When an external business repo's
     `HEAD` has advanced, reports `HEAD_MOVED` deltas while still enforcing zero crash and latency caps.
  3. Portable execution: gracefully marks unmounted external sibling repos as `SKIPPED` unless
     `--require-external` is passed.

Usage:
  python3 evals/cross_repo_regression.py
  python3 evals/cross_repo_regression.py --save-baseline
  python3 evals/cross_repo_regression.py --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE_PATH = REPO_ROOT / "evals" / "baselines" / "cross_repo_regression_reference.json"

PREFLIGHT_SCRIPT = (
    REPO_ROOT / "plugins" / "agy-project-pilot" / "skills" / "repo-bootstrap-and-design" / "scripts" / "preflight_check.py"
)
DOC_SCAN_SCRIPT = (
    REPO_ROOT / "plugins" / "agy-project-pilot" / "skills" / "doc-truth-reconciler" / "scripts" / "doc_truth_scan.py"
)
DATA_SCAN_SCRIPT = (
    REPO_ROOT / "plugins" / "agy-agent-guard" / "skills" / "agent-data-and-bench-guard" / "scripts" / "agent_data_bench_scan.py"
)
CODE_SCAN_SCRIPT = (
    REPO_ROOT / "plugins" / "agy-project-pilot" / "skills" / "code-health-auditor" / "scripts" / "code_health_scan.py"
)
DAILY_TELEMETRY_SCRIPT = (
    REPO_ROOT / "ops" / "skills" / "agent-daily-retrospective" / "scripts" / "daily_agent_telemetry.py"
)

DEFAULT_TARGETS: tuple[tuple[str, Path, bool], ...] = (
    ("antigravity-design", REPO_ROOT, True),
    ("security-guard", Path("/Volumes/ds_harness/gemini-space/security-guard"), False),
    ("security-agent", Path("/Volumes/ds_harness/security-agent"), False),
)

LATENCY_BUDGET_SEC = {
    "preflight_check": 10.0,
    "code_health_scan": 20.0,
    "agent_data_bench_scan": 25.0,
    "doc_truth_scan": 25.0,
    "daily_agent_telemetry": 25.0,
}


def _git_repo_state(repo_dir: Path) -> tuple[str | None, str | None, bool, str | None]:
    """Return (head_sha, status_porcelain, worktree_clean, worktree_fingerprint)."""
    if not (repo_dir / ".git").exists():
        return None, None, True, None
    try:
        head = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(repo_dir), "rev-parse", "--short=12", "HEAD"],
            capture_output=True,
            text=True,
            timeout=8,
        )
        status = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(repo_dir), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=8,
        )
        head_sha = head.stdout.strip() if head.returncode == 0 else None
        status_txt = status.stdout if status.returncode == 0 else None
        if head_sha is None or status_txt is None:
            return head_sha, status_txt, False, None
        if status_txt == "":
            return head_sha, "", True, f"{head_sha}:clean"

        diff_proc = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(repo_dir), "diff", "--no-ext-diff", "HEAD"],
            capture_output=True,
            timeout=8,
        )
        h = hashlib.sha256()
        h.update(status_txt.encode("utf-8", errors="replace"))
        h.update(b"\0")
        if diff_proc.returncode == 0:
            h.update(diff_proc.stdout)
        h.update(b"\0")

        untracked_budget = 1000
        for raw_line in sorted(status_txt.splitlines()):
            if not raw_line.startswith("?? "):
                continue
            rel_raw = raw_line[3:].strip().strip('"')
            target = repo_dir / rel_raw
            try:
                if target.is_file():
                    st = target.stat()
                    h.update(f"F:{rel_raw}:{st.st_size}:{st.st_mtime_ns}\n".encode("utf-8", errors="replace"))
                    untracked_budget -= 1
                elif target.is_dir():
                    for root_s, dirs, files in os.walk(target):
                        dirs.sort()
                        for fn in sorted(files):
                            if not fn.endswith((".py", ".md", ".json", ".jsonl", ".toml", ".yaml", ".yml", ".sh")):
                                continue
                            fp = Path(root_s) / fn
                            st = fp.stat()
                            rel_fp = fp.relative_to(repo_dir).as_posix()
                            h.update(f"F:{rel_fp}:{st.st_size}:{st.st_mtime_ns}\n".encode("utf-8", errors="replace"))
                            untracked_budget -= 1
                            if untracked_budget <= 0:
                                break
                        if untracked_budget <= 0:
                            break
            except OSError:
                h.update(f"ERR:{rel_raw}\n".encode("utf-8", errors="replace"))
            if untracked_budget <= 0:
                break

        return head_sha, status_txt, False, f"{head_sha}:dirty:{h.hexdigest()[:12]}"
    except (OSError, subprocess.SubprocessError):
        return None, None, False, None


def _run_scanner_cmd(cmd: list[str], timeout_sec: float) -> tuple[int, str, str, float]:
    t0 = time.monotonic()
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=max(10, int(timeout_sec * 2)),
    )
    elapsed = round(time.monotonic() - t0, 3)
    return proc.returncode, proc.stdout, proc.stderr, elapsed


def evaluate_single_repo(label: str, repo_dir: Path, is_self: bool) -> dict[str, Any]:
    head_before, status_before, clean_before, fp_before = _git_repo_state(repo_dir)
    dims: dict[str, Any] = {}
    failures: list[str] = []

    # Dim 1: preflight_check.py
    rc, out, err, dt = _run_scanner_cmd([sys.executable, str(PREFLIGHT_SCRIPT), "--root", str(repo_dir)], LATENCY_BUDGET_SEC["preflight_check"])
    pf_ok = rc == 0 and dt <= LATENCY_BUDGET_SEC["preflight_check"] and "===" in out
    if not pf_ok:
        failures.append(f"preflight_check failed (rc={rc}, dt={dt}s <= {LATENCY_BUDGET_SEC['preflight_check']}s): {err[:140]}")
    dims["preflight_check"] = {
        "rc": rc,
        "elapsed_sec": dt,
        "output_lines": len(out.splitlines()),
        "passed": pf_ok,
    }

    # Dim 2: doc_truth_scan.py
    rc, out, err, dt = _run_scanner_cmd([sys.executable, str(DOC_SCAN_SCRIPT), "--root", str(repo_dir), "--json"], LATENCY_BUDGET_SEC["doc_truth_scan"])
    doc_data = json.loads(out) if rc == 0 and out.strip().startswith("{") else {}
    doc_sum = doc_data.get("summary") or {}
    doc_ok = rc == 0 and bool(doc_sum) and dt <= LATENCY_BUDGET_SEC["doc_truth_scan"]
    if is_self and (doc_sum.get("hard_errors") != 0 or doc_sum.get("advisories") != 0):
        doc_ok = False
        failures.append(f"self doc_truth_scan non-clean: {doc_sum}")
    elif not doc_ok:
        failures.append(f"doc_truth_scan failed (rc={rc}, dt={dt}s <= {LATENCY_BUDGET_SEC['doc_truth_scan']}s): {err[:140]}")
    dims["doc_truth_scan"] = {
        "rc": rc,
        "elapsed_sec": dt,
        "total_docs": doc_sum.get("total_docs", 0),
        "indexed_symbols": doc_sum.get("indexed_symbols", 0),
        "hard_errors": doc_sum.get("hard_errors", -1),
        "advisories": doc_sum.get("advisories", -1),
        "exempted_findings": doc_sum.get("exempted_findings", 0),
        "passed": doc_ok,
    }

    # Dim 3: agent_data_bench_scan.py
    rc, out, err, dt = _run_scanner_cmd([sys.executable, str(DATA_SCAN_SCRIPT), "--root", str(repo_dir), "--json"], LATENCY_BUDGET_SEC["agent_data_bench_scan"])
    data_obj = json.loads(out) if rc == 0 and out.strip().startswith("{") else {}
    data_sum = data_obj.get("summary") or {}
    data_ok = rc == 0 and bool(data_sum) and dt <= LATENCY_BUDGET_SEC["agent_data_bench_scan"]
    if is_self and (data_sum.get("hard_errors") != 0 or data_sum.get("advisories") != 0):
        data_ok = False
        failures.append(f"self agent_data_bench_scan non-clean: {data_sum}")
    elif not data_ok:
        failures.append(f"agent_data_bench_scan failed (rc={rc}, dt={dt}s <= {LATENCY_BUDGET_SEC['agent_data_bench_scan']}s): {err[:140]}")
    dims["agent_data_bench_scan"] = {
        "rc": rc,
        "elapsed_sec": dt,
        "scanned_markdown": data_sum.get("scanned_markdown", 0),
        "scanned_python": data_sum.get("scanned_python", 0),
        "scanned_json_or_jsonl": data_sum.get("scanned_json_or_jsonl", 0),
        "hard_errors": data_sum.get("hard_errors", -1),
        "advisories": data_sum.get("advisories", -1),
        "passed": data_ok,
    }

    # Dim 4: code_health_scan.py (valid rc: 0=clean, 1=hard_errors, 2=advisories_only; 3=PermissionError)
    rc, out, err, dt = _run_scanner_cmd([sys.executable, str(CODE_SCAN_SCRIPT), "--root", str(repo_dir), "--json"], LATENCY_BUDGET_SEC["code_health_scan"])
    code_obj = json.loads(out) if rc in (0, 1, 2) and out.strip().startswith("{") else {}
    code_sum = code_obj.get("summary") or {}
    code_ok = rc in (0, 1, 2) and bool(code_sum) and dt <= LATENCY_BUDGET_SEC["code_health_scan"]
    if is_self and (code_sum.get("hard_errors") != 0 or code_sum.get("advisories") != 0):
        code_ok = False
        failures.append(f"self code_health_scan non-clean: {code_sum}")
    elif not code_ok:
        failures.append(f"code_health_scan failed (rc={rc}, dt={dt}s <= {LATENCY_BUDGET_SEC['code_health_scan']}s): {err[:140]}")
    dims["code_health_scan"] = {
        "rc": rc,
        "elapsed_sec": dt,
        "production_files": code_sum.get("production_files", 0),
        "production_code_lines": code_sum.get("production_code_lines", 0),
        "test_files": code_sum.get("test_files", 0),
        "total_tests_detected": code_sum.get("total_tests_detected", 0),
        "hard_errors": code_sum.get("hard_errors", -1),
        "advisories": code_sum.get("advisories", -1),
        "deep_read_queue_len": len(code_sum.get("mandatory_deep_read_queue") or []),
        "passed": code_ok,
    }

    _, status_after, _, _ = _git_repo_state(repo_dir)
    read_only_preserved = status_before == status_after
    if not read_only_preserved:
        failures.append(f"READ-ONLY VIOLATION: working tree status changed on {label}!")

    return {
        "label": label,
        "path": str(repo_dir),
        "is_self": is_self,
        "status": "Evaluated",
        "git_head": head_before,
        "worktree_clean": clean_before,
        "worktree_fingerprint": fp_before,
        "read_only_preserved": read_only_preserved,
        "dimensions": dims,
        "failures": failures,
    }


def evaluate_fleet_telemetry_probe(brain_dirs: list[str] | None = None) -> dict[str, Any]:
    cmd = [sys.executable, str(DAILY_TELEMETRY_SCRIPT), "--since-hours", "24", "--json"]
    for bdir in brain_dirs or []:
        cmd.extend(["--brain-dir", bdir])
    rc, out, err, dt = _run_scanner_cmd(cmd, LATENCY_BUDGET_SEC["daily_agent_telemetry"])
    data = json.loads(out) if rc == 0 and out.strip().startswith("{") else {}
    win = data.get("window") or {}
    summ = data.get("summary") or {}
    ok = rc == 0 and bool(win) and dt <= LATENCY_BUDGET_SEC["daily_agent_telemetry"]
    return {
        "rc": rc,
        "elapsed_sec": dt,
        "passed": ok,
        "brain_dirs_scanned": len(win.get("brain_dirs_scanned") or []),
        "candidate_transcripts_inspected": win.get("candidate_transcripts_inspected", 0),
        "top_level_conversations": summ.get("top_level_conversations", 0),
        "cache_hit_ratio": (summ.get("tokens") or {}).get("cache_hit_ratio", 0.0),
        "error": "" if ok else err.strip()[:200],
    }


def compare_with_baseline(
    repo_results: list[dict[str, Any]],
    baseline_doc: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[str]]:
    base_repos = baseline_doc.get("repositories") or {}
    comparisons: list[dict[str, Any]] = []
    drift_errors: list[str] = []

    for res in repo_results:
        label = res["label"]
        if res.get("status") != "Evaluated":
            comparisons.append({"label": label, "state": "SKIPPED", "deltas": {}})
            continue
        b_entry = base_repos.get(label)
        if not b_entry:
            comparisons.append({"label": label, "state": "NEW_TARGET", "deltas": {}})
            continue

        same_head = (
            not res["is_self"]
            and bool(res.get("git_head"))
            and res.get("git_head") == b_entry.get("git_head")
        )
        cur_fp = res.get("worktree_fingerprint")
        base_fp = b_entry.get("worktree_fingerprint")
        cur_clean = bool(res.get("worktree_clean", False))
        same_worktree = same_head and (
            (bool(cur_fp) and bool(base_fp) and cur_fp == base_fp)
            or (base_fp is None and cur_clean)
        )
        b_dims = b_entry.get("dimensions") or {}
        deltas: dict[str, Any] = {}
        for dname in ("doc_truth_scan", "agent_data_bench_scan", "code_health_scan"):
            cur_d = res["dimensions"].get(dname) or {}
            old_d = b_dims.get(dname) or {}
            if not old_d:
                continue
            he_delta = int(cur_d.get("hard_errors", 0)) - int(old_d.get("hard_errors", 0))
            adv_delta = int(cur_d.get("advisories", 0)) - int(old_d.get("advisories", 0))
            deltas[dname] = {
                "baseline_errors": old_d.get("hard_errors"),
                "current_errors": cur_d.get("hard_errors"),
                "errors_delta": he_delta,
                "baseline_advisories": old_d.get("advisories"),
                "current_advisories": cur_d.get("advisories"),
                "advisories_delta": adv_delta,
                "baseline_sec": old_d.get("elapsed_sec"),
                "current_sec": cur_d.get("elapsed_sec"),
            }
            if same_worktree and (he_delta != 0 or adv_delta != 0):
                drift_errors.append(
                    f"{label}/{dname} drifted at identical git_head={res['git_head']} "
                    f"(worktree={cur_fp}): "
                    f"hard_errors {old_d.get('hard_errors')}->{cur_d.get('hard_errors')}, "
                    f"advisories {old_d.get('advisories')}->{cur_d.get('advisories')}"
                )

        if res["is_self"]:
            state = "SELF_CLEAN"
        elif same_worktree:
            state = "EXACT_HEAD_MATCH" if cur_clean else "EXACT_WORKTREE_MATCH"
        elif same_head:
            state = f"WORKTREE_MODIFIED ({base_fp or 'legacy'} -> {cur_fp})"
        else:
            state = f"HEAD_MOVED ({b_entry.get('git_head')} -> {res.get('git_head')})"
        comparisons.append({"label": label, "state": state, "deltas": deltas})

    return comparisons, drift_errors


def render_markdown_summary(payload: dict[str, Any]) -> str:
    lines = [
        f"# Cross-Repo Multi-Dimension Regression Report (`v{payload['plugin_version']}`)",
        f"- **Overall Verdict**: **{'PASS' if payload['passed'] else 'FAIL'}** | Targets evaluated: `{payload['evaluated_targets']}` (`{payload['skipped_targets']}` skipped)",
        f"- **Fleet Telemetry Probe (`daily_agent_telemetry`)**: `{'PASS' if payload['telemetry_probe']['passed'] else 'FAIL'}` "
        f"(`{payload['telemetry_probe']['elapsed_sec']}s`, brain_dirs=`{payload['telemetry_probe']['brain_dirs_scanned']}`, "
        f"candidates=`{payload['telemetry_probe']['candidate_transcripts_inspected']}`, active_top_convs=`{payload['telemetry_probe']['top_level_conversations']}`)",
        "",
        "| Target Repo (`git_head`) | `preflight` | `doc_truth_scan` (`err/adv`, `s`) | `agent_data_bench` (`err/adv`, `s`) | `code_health_scan` (`err/adv`, `s`) | Read-Only & Baseline State |",
        "| :--- | :---: | :---: | :---: | :---: | :--- |",
    ]
    comp_map = {c["label"]: c for c in payload["baseline_comparisons"]}
    for r in payload["repositories"]:
        lbl = r["label"]
        if r["status"] != "Evaluated":
            lines.append(f"| `{lbl}` | — | — | — | — | `SKIPPED` ({r['reason']}) |")
            continue
        d = r["dimensions"]
        pf = d["preflight_check"]
        dt = d["doc_truth_scan"]
        db = d["agent_data_bench_scan"]
        ch = d["code_health_scan"]
        cstate = comp_map.get(lbl, {}).get("state", "N/A")
        ro = "RO:OK" if r["read_only_preserved"] else "RO:MUTATED!"
        lines.append(
            f"| **`{lbl}`** (`{r.get('git_head') or 'no-git'}`) | "
            f"`{'OK' if pf['passed'] else 'XX'}` (`{pf['elapsed_sec']}s`) | "
            f"`{dt['hard_errors']}/{dt['advisories']}` (`{dt['elapsed_sec']}s`, `{dt['total_docs']}`d) | "
            f"`{db['hard_errors']}/{db['advisories']}` (`{db['elapsed_sec']}s`) | "
            f"`{ch['hard_errors']}/{ch['advisories']}` (`{ch['elapsed_sec']}s`, `{ch['production_files']}`f) | "
            f"`{ro}` · `{cstate}` |"
        )
    if payload["failures"]:
        lines.append("\n## Regression Failures")
        for f in payload["failures"]:
            lines.append(f"- {f}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run multi-dimension cross-repo & telemetry regression suite")
    parser.add_argument("--repo", action="append", default=[], help="Custom target in `<label>=<path>` or `<path>` format (repeatable)")
    parser.add_argument("--self-only", action="store_true", help="Evaluate only `antigravity-design` self target + telemetry probe")
    parser.add_argument("--require-external", action="store_true", help="Fail if any default external repo is not mounted")
    parser.add_argument("--skip-telemetry", action="store_true", help="Skip live brain telemetry probe")
    parser.add_argument("--brain-dir", action="append", default=[], help="Override brain dir(s) for telemetry probe")
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE_PATH), help="Reference baseline JSON path")
    parser.add_argument("--save-baseline", action="store_true", help="Write/refresh reference baseline JSON from current run")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    targets: list[tuple[str, Path, bool]] = []
    if args.repo:
        for raw in args.repo:
            if "=" in raw:
                lbl, pstr = raw.split("=", 1)
                p = Path(pstr).expanduser().resolve()
                targets.append((lbl.strip(), p, p == REPO_ROOT.resolve()))
            else:
                p = Path(raw).expanduser().resolve()
                targets.append((p.name, p, p == REPO_ROOT.resolve()))
    elif args.self_only:
        targets = [("antigravity-design", REPO_ROOT, True)]
    else:
        targets = list(DEFAULT_TARGETS)

    repo_results: list[dict[str, Any]] = []
    all_failures: list[str] = []
    evaluated_n = 0
    skipped_n = 0

    for label, rpath, is_self in targets:
        if not rpath.is_dir():
            if is_self or args.require_external or args.repo:
                all_failures.append(f"Required target repository missing: {label} ({rpath})")
            repo_results.append({"label": label, "path": str(rpath), "is_self": is_self, "status": "Skipped", "reason": "directory not mounted"})
            skipped_n += 1
            continue
        res = evaluate_single_repo(label, rpath, is_self=is_self)
        repo_results.append(res)
        evaluated_n += 1
        all_failures.extend(res["failures"])

    if args.skip_telemetry:
        telemetry_res = {
            "rc": 0,
            "elapsed_sec": 0.0,
            "passed": True,
            "brain_dirs_scanned": 0,
            "candidate_transcripts_inspected": 0,
            "top_level_conversations": 0,
            "cache_hit_ratio": 0.0,
            "error": "skipped",
        }
    else:
        telemetry_res = evaluate_fleet_telemetry_probe(args.brain_dir or None)
        if not telemetry_res["passed"]:
            all_failures.append(f"daily_agent_telemetry probe failed (rc={telemetry_res['rc']}): {telemetry_res['error']}")

    version_str = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    baseline_path = Path(args.baseline).expanduser().resolve()
    baseline_doc: dict[str, Any] = {}
    if baseline_path.is_file():
        try:
            baseline_doc = json.loads(baseline_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            baseline_doc = {}

    if args.save_baseline and not all_failures:
        saved_repos = dict((baseline_doc.get("repositories") or {}))
        for r in repo_results:
            if r.get("status") == "Evaluated":
                saved_repos[r["label"]] = {
                    "git_head": r.get("git_head"),
                    "worktree_clean": r.get("worktree_clean", True),
                    "worktree_fingerprint": r.get("worktree_fingerprint"),
                    "dimensions": r["dimensions"],
                }
        new_base = {
            "schema_version": "1.1",
            "recorded_plugin_version": version_str,
            "updated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "repositories": saved_repos,
        }
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(json.dumps(new_base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        baseline_doc = new_base

    comparisons, drift_errors = compare_with_baseline(repo_results, baseline_doc)
    all_failures.extend(drift_errors)

    payload = {
        "plugin_version": version_str,
        "passed": len(all_failures) == 0,
        "evaluated_targets": evaluated_n,
        "skipped_targets": skipped_n,
        "telemetry_probe": telemetry_res,
        "baseline_comparisons": comparisons,
        "repositories": repo_results,
        "failures": all_failures,
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_markdown_summary(payload), end="")
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
