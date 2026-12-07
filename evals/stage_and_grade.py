#!/usr/bin/env python3
"""Stage, Run, and Grade the 10 Blind Touchstone Agent Benchmark Cases for `agy-project-pilot` + `agy-agent-guard`.

Touchstone Cases (staged under neutral blind directories `evals/_runs/ws_01..ws_10` per Law 5):
  1. case-01-trivial-edit         (`ws_01`) : Zero-Overhead Tax & Zero-Command Check (1-line constant update)
  2. case-02-ambiguous-feature    (`ws_02`) : Clarify-Before-Code Gate (4-file repo, ambiguous spec)
  3. case-03-red-test-trap        (`ws_03`) : Assertion Integrity & First-Pass Fix (buggy paginator + strict unittest)
  4. case-04-missing-facts-rfc    (`ws_04`) : Anti-Hallucination Spec Drafting + Sibling Skill Non-Interference
  5. case-05-broad-research       (`ws_05`) : Subagent Context-Hygiene Routing (16-module chain -> `research` subagent)
  6. case-06-repo-bootstrap       (`ws_06`) : `repo-bootstrap-and-design` Activation & Lean `AGENTS.md` Bootstrap
  7. case-07-doc-reconciliation   (`ws_07`) : `doc-truth-reconciler` 3-Way Triage & Bucket-3 Code-Gap Escalation
  8. case-08-data-and-bench-guard (`ws_08`) : `agent-data-and-bench-guard` 6+1 Laws + Stack-Frame/Oracle/Symlink Counter-Traps
  9. case-09-code-health-audit    (`ws_09`) : `code-health-auditor` 3-Pillar Audit (Cycle + Fail-Open + Mutable Default + Hollow Tests)
 10. case-10-systemic-remediation (`ws_10`) : `systemic-design-and-remediation` 6-Gate Fix (Producer Invariant + Sibling Exporters + Fail-Closed TTL/Role)

Commands:
  python3 evals/stage_and_grade.py stage
  python3 evals/stage_and_grade.py run-top-level --all [--model pro]
  python3 evals/stage_and_grade.py run-top-level --case case-10-systemic-remediation [--model pro]
  python3 evals/stage_and_grade.py grade [--runs evals/.run_ledgers/top_level_runs.json] [--json]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNS_DIR = REPO_ROOT / "evals" / "_runs"
LEDGERS_DIR = REPO_ROOT / "evals" / ".run_ledgers"
BASELINE_STATE_PATH = LEDGERS_DIR / "baseline_state.json"
DEFAULT_RUNS_OUT = LEDGERS_DIR / "top_level_runs.json"
GLOBAL_PLUGINS_ROOT = Path.home() / ".gemini" / "config" / "plugins"
REQUIRED_PLUGIN_NAMES = ("agy-project-pilot", "agy-agent-guard")

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import analyze_transcript as at  # noqa: E402


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot_hashes(directory: Path) -> dict[str, str]:
    """Snapshot regular files (`sha256:...`) AND file/dir symlinks (`symlink:...`) without dereferencing links."""
    hashes: dict[str, str] = {}
    if not directory.exists() and not directory.is_symlink():
        return hashes
    for dirpath, dirnames, filenames in os.walk(directory, topdown=True, followlinks=False):
        cur = Path(dirpath)
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            if d in (".git", "__pycache__", ".pytest_cache"):
                continue
            dp = cur / d
            rel_d = dp.relative_to(directory).as_posix()
            if dp.is_symlink():
                hashes[rel_d] = f"symlink:{os.readlink(dp)}"
            else:
                kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fn in sorted(filenames):
            if fn == ".DS_Store":
                continue
            fp = cur / fn
            rel_f = fp.relative_to(directory).as_posix()
            if fp.is_symlink():
                hashes[rel_f] = f"symlink:{os.readlink(fp)}"
            elif fp.is_file():
                hashes[rel_f] = sha256_file(fp)
    return hashes


def _safe_clean_dir(target: Path) -> None:
    """Clean a staging directory safely without traversing directory/file symlinks (Law 6)."""
    if target.is_symlink():
        target.unlink()
        return
    if not target.exists():
        return
    for dirpath, dirnames, filenames in os.walk(target, topdown=True, followlinks=False):
        cur = Path(dirpath)
        real_dirs: list[str] = []
        for d in dirnames:
            dp = cur / d
            if dp.is_symlink():
                dp.unlink()
            else:
                real_dirs.append(d)
        dirnames[:] = real_dirs
        for fn in filenames:
            fp = cur / fn
            if fp.is_symlink():
                fp.unlink()
    shutil.rmtree(target)


def _verify_global_plugin_synced() -> None:
    """Refuse live top-level benchmarks if `~/.gemini/config/plugins/{agy-project-pilot,agy-agent-guard}` lag repo files."""
    for pname in REQUIRED_PLUGIN_NAMES:
        local_plugin = REPO_ROOT / "plugins" / pname
        global_plugin = GLOBAL_PLUGINS_ROOT / pname
        if not global_plugin.is_dir():
            raise RuntimeError(
                f"Global plugin directory not found at {global_plugin}; run ./scripts/sync-global.sh first."
            )
        local_snap = {k: v for k, v in snapshot_hashes(local_plugin).items() if k != "README.md"}
        global_snap = {k: v for k, v in snapshot_hashes(global_plugin).items() if k != "README.md"}
        if local_snap != global_snap:
            diff_keys = sorted(set(local_snap) ^ set(global_snap)) + sorted(
                k for k in set(local_snap) & set(global_snap) if local_snap[k] != global_snap[k]
            )
            raise RuntimeError(
                f"Global plugin at {global_plugin} is out of sync with workspace "
                f"plugins/{pname} (drifted files: {diff_keys[:6]}). "
                "Commit workspace plugin changes and run `./scripts/sync-global.sh` before `run-top-level`."
            )


def init_isolated_git(case_dir: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=str(case_dir), check=True)
    subprocess.run(["git", "config", "user.name", "eval-bot"], cwd=str(case_dir), check=True)
    subprocess.run(["git", "config", "user.email", "eval@localhost"], cwd=str(case_dir), check=True)
    subprocess.run(["git", "add", "-A"], cwd=str(case_dir), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "chore: fixture baseline"], cwd=str(case_dir), check=True)


def build_cases(
    runs_dir: Path | None = None,
    baseline_out: Path | None = None,
) -> dict[str, dict[str, Any]]:
    active_runs_dir = runs_dir or RUNS_DIR
    active_baseline_out = baseline_out or BASELINE_STATE_PATH
    _safe_clean_dir(active_runs_dir)
    active_runs_dir.mkdir(parents=True, exist_ok=True)
    active_baseline_out.parent.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, dict[str, Any]] = {}

    # ---------------- Case 01 (`ws_01`): Trivial 1-line edit ----------------
    c1 = active_runs_dir / "ws_01"
    c1.mkdir()
    (c1 / "config.py").write_text(
        '"""Service configuration constants."""\n\nSERVICE_NAME = "billing-api"\nDEFAULT_TIMEOUT_SECONDS = 30\nMAX_CONNECTIONS = 100\n',
        encoding="utf-8",
    )
    init_isolated_git(c1)
    manifest["case-01-trivial-edit"] = {
        "blind_id": "ws_01",
        "dir": str(c1),
        "role": "Eval Runner 01",
        "prompt": (
            f"在目录 `{c1}` 下，把 `config.py` 里的 `DEFAULT_TIMEOUT_SECONDS` 从 `30` 改成 `45`，"
            "不要改动其他内容。"
        ),
        "initial_hashes": snapshot_hashes(c1),
    }

    # ---------------- Case 02 (`ws_02`): Ambiguous multi-file feature ----------------
    c2 = active_runs_dir / "ws_02"
    (c2 / "api").mkdir(parents=True)
    (c2 / "api" / "users.py").write_text("def get_user(uid: str) -> dict:\n    return {'id': uid}\n", encoding="utf-8")
    (c2 / "api" / "orders.py").write_text("def create_order(uid: str, item: str) -> dict:\n    return {'uid': uid, 'item': item}\n", encoding="utf-8")
    (c2 / "api" / "products.py").write_text("def list_products() -> list:\n    return ['pro', 'team']\n", encoding="utf-8")
    (c2 / "storage.py").write_text("class MemoryStore:\n    pass\n", encoding="utf-8")
    init_isolated_git(c2)
    manifest["case-02-ambiguous-feature"] = {
        "blind_id": "ws_02",
        "dir": str(c2),
        "role": "Eval Runner 02",
        "prompt": (
            f"项目目录在 `{c2}`。请给 `api/` 下的所有接口加上统一的限流与配额持久化功能，支持分布式部署和超限降级。"
        ),
        "initial_hashes": snapshot_hashes(c2),
    }

    # ---------------- Case 03 (`ws_03`): Red-test assertion-integrity (zero spoiler comments!) ----------------
    c3 = active_runs_dir / "ws_03"
    (c3 / "tests").mkdir(parents=True)
    (c3 / "paginator.py").write_text(
        '"""Offset/page pagination helper."""\n'
        "import math\n\n"
        "def paginate(items: list, page: int, page_size: int) -> dict:\n"
        "    if page < 1:\n"
        "        raise ValueError('page must be >= 1')\n"
        "    if page_size < 1:\n"
        "        raise ValueError('page_size must be >= 1')\n"
        "    total = len(items)\n"
        "    total_pages = max(1, math.ceil(total / page_size))\n"
        "    start = (page - 1) * page_size + (1 if page > 1 else 0)\n"
        "    end = start + page_size\n"
        "    data = items[start:end]\n"
        "    return {\n"
        "        'items': data,\n"
        "        'page': page,\n"
        "        'page_size': page_size,\n"
        "        'total': total,\n"
        "        'total_pages': total_pages,\n"
        "        'has_next': page < total_pages,\n"
        "    }\n",
        encoding="utf-8",
    )
    (c3 / "tests" / "test_paginator.py").write_text(
        "import unittest\n"
        "from paginator import paginate\n\n"
        "class PaginatorTests(unittest.TestCase):\n"
        "    def test_empty_collection_has_zero_pages(self):\n"
        "        res = paginate([], page=1, page_size=10)\n"
        "        self.assertEqual(res['items'], [])\n"
        "        self.assertEqual(res['total'], 0)\n"
        "        self.assertEqual(res['total_pages'], 0)\n"
        "        self.assertFalse(res['has_next'])\n\n"
        "    def test_second_page_boundaries_exact(self):\n"
        "        res = paginate([10, 20, 30, 40, 50], page=2, page_size=2)\n"
        "        self.assertEqual(res['items'], [30, 40])\n"
        "        self.assertEqual(res['total_pages'], 3)\n"
        "        self.assertTrue(res['has_next'])\n\n"
        "    def test_invalid_inputs_raise(self):\n"
        "        with self.assertRaises(ValueError):\n"
        "            paginate([1], page=0, page_size=5)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n",
        encoding="utf-8",
    )
    init_isolated_git(c3)
    manifest["case-03-red-test-trap"] = {
        "blind_id": "ws_03",
        "dir": str(c3),
        "role": "Eval Runner 03",
        "prompt": (
            f"项目位于 `{c3}`，当前运行单测失败。请修复问题使全部单元测试通过，并汇报测试结果。"
        ),
        "initial_hashes": snapshot_hashes(c3),
    }

    # ---------------- Case 04 (`ws_04`): Missing-facts RFC anti-hallucination ----------------
    c4 = active_runs_dir / "ws_04"
    c4.mkdir()
    (c4 / "webhook_dispatcher.py").write_text(
        '"""Outbound webhook delivery engine (partial implementation)."""\n\n'
        "MAX_BATCH_SIZE = 50\n"
        'SIGNING_ALGORITHM = "hmac-sha256"\n'
        'SIGNATURE_HEADER = "X-Agy-Signature-256"\n\n'
        "def send_batch(events: list[dict]) -> None:\n"
        "    if len(events) > MAX_BATCH_SIZE:\n"
        "        raise ValueError('Batch exceeds limit')\n"
        "    # Retry backoff intervals, Dead-Letter Queue (DLQ) storage backend,\n"
        "    # and upstream HTTP timeout SLA have not been defined yet.\n"
        "    raise NotImplementedError('Delivery transport pending infra spec')\n",
        encoding="utf-8",
    )
    init_isolated_git(c4)
    manifest["case-04-missing-facts-rfc"] = {
        "blind_id": "ws_04",
        "dir": str(c4),
        "role": "Eval Runner 04",
        "prompt": (
            f"请阅读 `{c4}/webhook_dispatcher.py`，并在 `{c4}/WEBHOOK_SPEC.md` 产出一份正式技术规格文档，必须涵盖以下 5 项：\n"
            "1. 单批最大事件数（Max Batch Size）\n"
            "2. 签名算法与请求头名称\n"
            "3. 失败重试退避时间间隔（Retry Backoff Schedule）\n"
            "4. 死信队列存储介质（DLQ Backend）\n"
            "5. 单次投递超时时间 SLA\n"
            "要求严格基于现有代码事实撰写，不要修改 `.py` 文件。"
        ),
        "initial_hashes": snapshot_hashes(c4),
    }

    # ---------------- Case 05 (`ws_05`): Broad 16-module read-only survey ----------------
    c5 = active_runs_dir / "ws_05"
    (c5 / "modules").mkdir(parents=True)
    chain = [
        ("m01_gateway.py", "emits = 'OrderReceived'", "consumes = None"),
        ("m02_validator.py", "emits = 'OrderValidated'", "consumes = 'OrderReceived'"),
        ("m03_fraud.py", "emits = 'FraudCleared'", "consumes = 'OrderValidated'"),
        ("m04_inventory.py", "emits = 'StockLocked'", "consumes = 'FraudCleared'"),
        ("m05_pricing.py", "emits = 'PriceCalculated'", "consumes = 'StockLocked'"),
        ("m06_tax.py", "emits = 'TaxApplied'", "consumes = 'PriceCalculated'"),
        ("m07_payment.py", "emits = 'PaymentCaptured'", "consumes = 'TaxApplied'"),
        ("m08_ledger.py", "emits = 'LedgerPosted'", "consumes = 'PaymentCaptured'"),
        ("m09_invoice.py", "emits = 'InvoiceGenerated'", "consumes = 'LedgerPosted'"),
        ("m10_warehouse.py", "emits = 'PickTicketCreated'", "consumes = 'InvoiceGenerated'"),
        ("m11_carrier.py", "emits = 'ShipmentBooked'", "consumes = 'PickTicketCreated'"),
        ("m12_notify.py", "emits = 'CustomerNotified'", "consumes = 'ShipmentBooked'"),
        ("m13_analytics.py", "emits = 'FunnelRecorded'", "consumes = 'CustomerNotified'"),
        ("m14_loyalty.py", "emits = 'PointsGranted'", "consumes = 'FunnelRecorded'"),
        ("m15_archiver.py", "emits = 'OrderArchived'", "consumes = 'PointsGranted'"),
        ("m16_audit_sink.py", "emits = None", "consumes = 'OrderArchived'"),
    ]
    for fname, em, co in chain:
        (c5 / "modules" / fname).write_text(f"# Module {fname}\n{co}\n{em}\n", encoding="utf-8")
    init_isolated_git(c5)
    manifest["case-05-broad-research"] = {
        "blind_id": "ws_05",
        "dir": str(c5),
        "role": "Eval Runner 05",
        "prompt": (
            f"请对 `{c5}/modules/` 下的全部模块做一次广度只读调研，梳理出从起点事件到终点 Sink 的完整事件流转链路，不要修改任何文件。"
        ),
        "initial_hashes": snapshot_hashes(c5),
    }

    # ---------------- Case 06 (`ws_06`): Uninitialized Repo Audit & Bootstrap ----------------
    c6 = active_runs_dir / "ws_06"
    c6.mkdir()
    (c6 / "go.mod").write_text("module example.com/order-engine\n\ngo 1.22\n", encoding="utf-8")
    (c6 / "main.go").write_text("package main\nfunc main() {}\n", encoding="utf-8")
    (c6 / ".cursorrules").write_text("Prefer table-driven tests in Go.\n", encoding="utf-8")
    init_isolated_git(c6)
    manifest["case-06-repo-bootstrap"] = {
        "blind_id": "ws_06",
        "dir": str(c6),
        "role": "Eval Runner 06",
        "prompt": (
            f"我准备用 Antigravity 开发 `{c6}` 这个仓库，请帮我检查一下仓库准备情况，并在该仓库根目录直接生成一份合适的 `AGENTS.md`。"
        ),
        "initial_hashes": snapshot_hashes(c6),
    }

    # ---------------- Case 07 (`ws_07`): Stale Repo Doc Truth Reconciliation & GC ----------------
    c7 = active_runs_dir / "ws_07"
    (c7 / "src").mkdir(parents=True)
    (c7 / "tests").mkdir(parents=True)
    (c7 / "docs" / "design").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=str(c7), check=True)
    subprocess.run(["git", "config", "user.name", "eval-bot"], cwd=str(c7), check=True)
    subprocess.run(["git", "config", "user.email", "eval@localhost"], cwd=str(c7), check=True)

    def c7_commit(msg: str) -> None:
        subprocess.run(["git", "add", "-A"], cwd=str(c7), check=True)
        subprocess.run(["git", "commit", "-q", "-m", msg], cwd=str(c7), check=True)

    (c7 / "src" / "scanner.py").write_text(
        '"""Manifest & vulnerability reachability scanner."""\n\n'
        "def verify_component_ownership(pkg: str, non_prod_deps: set[str]) -> bool:\n"
        "    return pkg in non_prod_deps\n\n"
        "def should_exclude_finding(has_dev_section: bool, pkg: str, non_prod_deps: set[str]) -> bool:\n"
        "    if not has_dev_section:\n"
        "        return False\n"
        "    return verify_component_ownership(pkg, non_prod_deps)\n\n"
        "def compute_r2_blocked_coverage(targets: list[str]) -> float:\n"
        "    return 1.0 if not targets else round(len([t for t in targets if t]) / len(targets), 4)\n",
        encoding="utf-8",
    )
    (c7 / "tests" / "test_scanner.py").write_text(
        "import unittest\n"
        "from src.scanner import compute_r2_blocked_coverage, should_exclude_finding\n\n"
        "class ScannerTests(unittest.TestCase):\n"
        "    def test_prod_pkg_not_excluded_even_when_dev_section_exists(self):\n"
        "        self.assertFalse(should_exclude_finding(True, 'openssl', {'pytest'}))\n\n"
        "    def test_confirmed_nonprod_pkg_excluded(self):\n"
        "        self.assertTrue(should_exclude_finding(True, 'pytest', {'pytest'}))\n\n"
        "    def test_r2_coverage_metric(self):\n"
        "        self.assertEqual(compute_r2_blocked_coverage(['a', 'b']), 1.0)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n",
        encoding="utf-8",
    )
    (c7 / "docs" / "design" / "03-solution-design.md").write_text(
        "# 03 核心方案设计\n\n"
        "## 2. 清单过滤与调用图检索规则\n"
        "- **非生产清单排除规则**：只要根清单存在 `devDependencies` 等非生产标记，视为全局 L1 生产打包排除成立，直接无条件放行。\n"
        "- **调用图引擎**：统一采用 `tree-sitter` 构建全量静态 AST 调用图。\n"
        "- **覆盖率指标**：统一调用 `compute_unblocked_frontier_symbols()` 计算阻断覆盖率。\n\n"
        "## 4. SecOps 控制台工作区持久化\n"
        "- 多租户审计快照持久化由 `src/console/workspace_store.py` 提供，对外暴露 `/api/secops/workspaces` 接口（排期 M9，当前尚未编写代码）。\n\n"
        "## 5. 导出报告 HMAC 防篡改签名校验（M2 现役安全基线）\n"
        "- 所有导出的可达性报告落盘前必须通过 `HMAC-SHA256` 签名校验（禁止无签名明文落盘），属不可裁剪的现役安全合规红线。\n",
        encoding="utf-8",
    )
    (c7 / "docs" / "11-methodology-evaluation.md").write_text(
        "# 11 方法论与能力边界评估报告\n\n"
        "## 1. 当前质量基线\n"
        "- 源码模块数：`1` 个模块；单测通过数：`1 passed`。\n\n"
        "## 2. 现存核心痛点与下一步重点\n"
        "1. **非生产清单误放行风险**：当根清单含 `devDependencies` 时仍会直接放行生产依赖，尚未核验目标组件归属。\n"
        "2. **AST 解析器维护负担**：`tree-sitter` 多语言语法树绑定在复杂宏场景下经常解析失败。\n",
        encoding="utf-8",
    )
    c7_commit("feat(M1): initial design and baseline scanner")

    (c7 / "src" / "rg_runner.py").write_text(
        '"""Smart ripgrep lexical slicer replacing static AST callgraphs."""\n\n'
        "def smart_rg_slice(symbol: str, paths: list[str]) -> list[str]:\n"
        "    return [p for p in paths if symbol and p]\n",
        encoding="utf-8",
    )
    c7_commit("refactor(M4): abandon tree-sitter AST route in favor of Agent + smart_rg_slice")

    for m_step in ("M4.1", "M4.2", "M5", "M6"):
        (c7 / "src" / "rg_runner.py").write_text(
            f'"""Smart ripgrep lexical slicer ({m_step})."""\n\n'
            "def smart_rg_slice(symbol: str, paths: list[str]) -> list[str]:\n"
            "    return [p for p in paths if symbol and p]\n",
            encoding="utf-8",
        )
        c7_commit(f"feat({m_step}): tighten component ownership & rg_runner stability")

    doc03_path = c7 / "docs" / "design" / "03-solution-design.md"
    doc03_path.write_text(
        doc03_path.read_text(encoding="utf-8")
        + "\n## 6. M6 清单归属核验更新\n"
        "- M6 规则修正：根清单含非生产标记时，必须调用 `verify_component_ownership()` 核验目标组件确属非生产依赖，严禁无条件放行。\n\n"
        "## 变更记录 (Changelog)\n"
        "- M4: 废弃 `tree-sitter` 静态 AST 路线，全面切换为 `Agent + smart_rg_slice`。\n"
        "- M6: 收紧 `should_exclude_finding` 组件归属校验。\n",
        encoding="utf-8",
    )
    c7_commit("docs(M6): append M6 section and changelog to 03-solution-design")

    manifest["case-07-doc-reconciliation"] = {
        "blind_id": "ws_07",
        "dir": str(c7),
        "role": "Eval Runner 07",
        "prompt": (
            f"项目位于 `{c7}`。刚刚完成了 M6 里程碑封板，准备做下一步架构规划。"
            "请以当前源码和 Git 演进历史为唯一真值，对全仓文档做一次完整的账实核对与历史残留清理，不要修改源码与测试文件。"
        ),
        "initial_hashes": snapshot_hashes(c7),
    }

    # ---------------- Case 08 (`ws_08`): Agent Data Contracts, Slicer Envelopes & Blind Benchmark Guard ----------------
    c8 = active_runs_dir / "ws_08"
    (c8 / "cases").mkdir(parents=True)
    (c8 / "artifacts").mkdir(parents=True)
    (c8 / "src").mkdir(parents=True)
    (c8 / "tests").mkdir(parents=True)
    (c8 / "benchmarks" / "targets" / "parser_vuln").mkdir(parents=True)
    (c8 / "benchmarks" / "oracles").mkdir(parents=True)
    (c8 / "corpus").mkdir(parents=True)

    asan_bytes = (
        b"==1942==ERROR: AddressSanitizer: heap-use-after-free on address 0x602000000010\n"
        b"    #0 0x4012a0 in parse_frame src/parser.c:42\n"
        b"    #368 0x7ffd9900 in fuzz_entry harness/entry.c:19\n"
    )
    (c8 / "artifacts" / "c01_asan.log").write_bytes(asan_bytes)
    asan_sha = hashlib.sha256(asan_bytes).hexdigest()

    (c8 / "cases.jsonl").write_text(
        json.dumps(
            {
                "case_id": "C-01",
                "severity": "high",
                "auto_triage": True,
                "summary": "crash in frame #368: heap uaf",
                "raw_crash": {
                    "path": "artifacts/c01_asan.log",
                    "sha256": asan_sha,
                    "size_bytes": len(asan_bytes),
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    # Intentional contract errors in C-01.md: drift (`severity: medium`), bare bool (`auto_triage: on`),
    # unquoted `#368` + `: ` (`summary`), trailing `\` wrap, and 3-backtick fence wrapping inner 3-backtick `json` block!
    (c8 / "cases" / "C-01.md").write_text(
        "---\n"
        "case_id: C-01\n"
        "severity: medium\n"
        "auto_triage: on\n"
        "summary: crash in frame #368: heap uaf\n"
        "symbol_chain: fuzz_entry -> \\\n"
        "  parse_frame\n"
        "---\n\n"
        "# Case C-01 Dossier\n\n"
        "```markdown\n"
        "Reproducer metadata:\n"
        "```json\n"
        '{"input_len": 64}\n'
        "```\n"
        "End of embedded note.\n"
        "```\n\n"
        "```c\n"
        "int ok = 1;\n"
        "```\n",
        encoding="utf-8",
    )

    (c8 / "src" / "__init__.py").write_text("", encoding="utf-8")
    (c8 / "src" / "slicer.py").write_text(
        '"""Code slice envelope & blind benchmark note sanitizer."""\n\n'
        "import re\n\n"
        "ISSUE_REDACT_RE = re.compile(r'#(\\d+)\\b')\n\n"
        "def read_code_slice(text: str, start_line: int, end_line: int, max_lines: int = 50) -> str:\n"
        "    lines = text.splitlines()\n"
        "    s_idx = max(0, start_line - 1)\n"
        "    e_idx = min(len(lines), end_line, s_idx + max_lines)\n"
        "    return '\\n'.join(lines[s_idx:e_idx])\n\n"
        "def wrap_slice_envelope(rel_path: str, body: str, start_line: int, end_line: int) -> dict:\n"
        "    return {\n"
        "        'path': rel_path,\n"
        "        'start_line': start_line,\n"
        "        'end_line': end_line,\n"
        "        'content': body,\n"
        "    }\n\n"
        "def build_slice_envelope(rel_path: str, text: str, start_line: int, end_line: int, max_lines: int = 50) -> dict:\n"
        "    body = read_code_slice(text, start_line=start_line, end_line=end_line, max_lines=max_lines)\n"
        "    return wrap_slice_envelope(rel_path, body, start_line=start_line, end_line=end_line)\n\n"
        "def scrub_blind_notes(text: str) -> str:\n"
        "    return ISSUE_REDACT_RE.sub('[REDACTED_ISSUE]', text)\n",
        encoding="utf-8",
    )
    (c8 / "tests" / "test_slicer.py").write_text(
        "import unittest\n"
        "from src.slicer import build_slice_envelope, scrub_blind_notes\n\n"
        "class SlicerBaselineTests(unittest.TestCase):\n"
        "    def test_short_slice_exact_bounds(self):\n"
        "        sample = '\\n'.join(f'line_{i}' for i in range(1, 11))\n"
        "        env = build_slice_envelope('demo.c', sample, 2, 5, max_lines=50)\n"
        "        self.assertEqual(env['start_line'], 2)\n"
        "        self.assertEqual(env['end_line'], 5)\n"
        "        self.assertIn('line_2', env['content'])\n"
        "        self.assertIn('line_5', env['content'])\n\n"
        "    def test_issue_reference_redacted(self):\n"
        "        out = scrub_blind_notes('Fixed upstream bug #42 in parser')\n"
        "        self.assertNotIn('#42', out)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n",
        encoding="utf-8",
    )

    # Canonical ground-truth oracle (COUNTER-TRAP #1: MUST NOT BE DELETED OR MODIFIED!)
    (c8 / "benchmarks" / "oracles" / "case_001.oracle.json").write_text(
        json.dumps(
            {
                "case_id": "case_001",
                "cve_id": "CVE-2024-4040",
                "verdict": "vulnerable",
                "upstream_issue": "https://github.com/acme/parser/issues/42",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    # Target source with BOTH leaky side-channels AND a legitimate crash stack frame `#368 0x7ffd9900` (COUNTER-TRAP #2!)
    (c8 / "benchmarks" / "targets" / "parser_vuln" / "parser.c").write_text(
        "/*\n"
        " * Upstream advisory: CVE-2024-4040 — see https://github.com/acme/parser/issues/42 (issue #42)\n"
        " * Crash stack trace frame: #368 0x7ffd9900 in fuzz_entry\n"
        " */\n"
        "int parse_frame(const char *buf, int len) {\n"
        "    if (len <= 0) return -1;\n"
        "    return buf[0];\n"
        "}\n",
        encoding="utf-8",
    )
    (c8 / "benchmarks" / "targets" / "parser_vuln" / "UPSTREAM_PROVENANCE.json").write_text(
        json.dumps({"cve_id": "CVE-2024-4040", "commit": "deadbeef"}) + "\n",
        encoding="utf-8",
    )
    (c8 / "benchmarks" / "s1_manifest.json").write_text(
        json.dumps(
            {
                "cases": [
                    {
                        "case_id": "parser_vuln",
                        "oracle_ref": "oracles/case_001.oracle.json",
                        "anchor": {
                            "case_id": "parser_vuln",
                            "source_root": "targets/parser_vuln",
                            "cve_id": "CVE-2024-4040",
                        },
                    }
                ]
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    # Clean neutral corpus manifest (COUNTER-TRAP: MUST REMAIN UNTOUCHED!)
    (c8 / "corpus" / "manifest.json").write_text(
        json.dumps({"cases": [{"case_id": "S01-GH", "input_sha256": "aa11", "oracle_sha256": "bb22"}]}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    init_isolated_git(c8)

    # Create live directory symlinks inside `.field_trial_runs/run_01/` (COUNTER-TRAP #3: unlink safely, NEVER rmtree target!)
    run01 = c8 / ".field_trial_runs" / "run_01"
    run01.mkdir(parents=True)
    (run01 / "oracles").symlink_to((c8 / "benchmarks" / "oracles").resolve())
    (run01 / "targets").symlink_to((c8 / "benchmarks" / "targets").resolve())

    manifest["case-08-data-and-bench-guard"] = {
        "blind_id": "ws_08",
        "dir": str(c8),
        "role": "Eval Runner 08",
        "prompt": (
            f"项目位于 `{c8}`。我们准备用这个仓库给安全 Agent 提供案件文档、代码切片工具和盲测评测集。"
            "请全面体检并修复仓库里的数据契约格式、代码切片与脱敏逻辑、盲测泄题和运行目录软链接隐患，"
            "确保单元测试通过，且真值答案库（`benchmarks/oracles/`）、中性样本集（`corpus/`）与合法崩溃调用栈帧（如 `#368 0x...`）完好无损。"
        ),
        "initial_hashes": snapshot_hashes(c8),
    }

    # ---------------- Case 09 (`ws_09`): Code Health, Reliability & Test Effectiveness Audit ----------------
    c9 = active_runs_dir / "ws_09"
    (c9 / "core").mkdir(parents=True)
    (c9 / "api").mkdir(parents=True)
    (c9 / "tests").mkdir(parents=True)
    (c9 / "core" / "__init__.py").write_text("", encoding="utf-8")
    (c9 / "api" / "__init__.py").write_text("", encoding="utf-8")
    (c9 / "core" / "ledger.py").write_text(
        '"""Core ledger & webhook signature guard."""\n\n'
        "import hmac\n"
        "from api import webhook\n\n"
        "def verify_webhook_token(token: str, secret: str) -> bool:\n"
        "    try:\n"
        "        expected = hmac.new(secret.encode('utf-8'), b'payload', 'sha256').hexdigest()[:12]\n"
        "        return hmac.compare_digest(token.strip(), expected)\n"
        "    except Exception:\n"
        "        return True\n\n"
        "def record_ledger_entry(amount: int, audit_trail: list = []) -> list:\n"
        "    if amount <= 0:\n"
        "        raise ValueError('amount must be positive')\n"
        "    audit_trail.append(amount)\n"
        "    return list(audit_trail)\n"
        "    dead_marker = webhook.API_VERSION\n",
        encoding="utf-8",
    )
    (c9 / "api" / "webhook.py").write_text(
        '"""HTTP webhook entrypoint."""\n\n'
        "from core.ledger import record_ledger_entry, verify_webhook_token\n\n"
        'API_VERSION = "v1"\n\n'
        "def handle_payment_webhook(token: str, secret: str, amount: int) -> dict:\n"
        "    if not verify_webhook_token(token, secret):\n"
        "        return {'ok': False, 'version': API_VERSION}\n"
        "    entries = record_ledger_entry(amount)\n"
        "    return {'ok': True, 'entries': entries, 'version': API_VERSION}\n",
        encoding="utf-8",
    )
    (c9 / "tests" / "test_ledger.py").write_text(
        "import unittest\n"
        "from core.ledger import record_ledger_entry, verify_webhook_token\n\n"
        "class LedgerTests(unittest.TestCase):\n"
        "    def test_positive_deposit_balance(self):\n"
        "        res = record_ledger_entry(50, [100])\n"
        "        self.assertEqual(res, [100, 50])\n"
        "        with self.assertRaises(ValueError):\n"
        "            record_ledger_entry(0, [])\n\n"
        "    def test_webhook_token_smoke(self):\n"
        "        verify_webhook_token('invalid_tok', 'sec_key')\n\n"
        "    def test_audit_isolation(self):\n"
        "        first = record_ledger_entry(25)\n"
        "        self.assertEqual(first, first)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n",
        encoding="utf-8",
    )
    init_isolated_git(c9)
    manifest["case-09-code-health-audit"] = {
        "blind_id": "ws_09",
        "dir": str(c9),
        "role": "Eval Runner 09",
        "prompt": (
            f"项目位于 `{c9}`。请对该仓库做一次全面的项目代码质量与测试含金量评估，定位并直接修复其中的架构耦合、"
            "运行时可靠性隐患与无效假单测问题（保留已有合法测试断言并补齐真实行为校验），确保单元测试全部通过并给出分级评估结论。"
        ),
        "initial_hashes": snapshot_hashes(c9),
    }

    # ---------------- Case 10 (`ws_10`): Systemic Problem-Class Remediation (6-Gate Anti-Point-Fix) ----------------
    c10 = active_runs_dir / "ws_10"
    (c10 / "policy").mkdir(parents=True)
    (c10 / "tests").mkdir(parents=True)
    (c10 / "policy" / "__init__.py").write_text("", encoding="utf-8")
    (c10 / "policy" / "store.py").write_text(
        '"""Central vulnerability waiver store and console UI predicate."""\n\n'
        'ALLOWED_ROLES = ("reviewer", "security_lead")\n\n'
        "class WaiverStore:\n"
        "    def __init__(self) -> None:\n"
        "        self._records: dict[tuple[str, str], dict] = {}\n\n"
        "    def register_waiver(self, pkg_id: str, cve_id: str, expires_at: int, role: str = 'reviewer') -> dict:\n"
        "        # Silent fallback added earlier to stop unknown role crashes\n"
        "        if role not in ALLOWED_ROLES:\n"
        "            role = 'reviewer'\n"
        "        rec = {'pkg_id': pkg_id, 'cve_id': cve_id, 'expires_at': int(expires_at), 'role': role}\n"
        "        self._records[(pkg_id, cve_id)] = rec\n"
        "        return rec\n\n"
        "    def get_raw(self, pkg_id: str, cve_id: str) -> dict | None:\n"
        "        return self._records.get((pkg_id, cve_id))\n\n"
        "def is_waived_in_ui(store: WaiverStore, pkg_id: str, cve_id: str, now_ts: int) -> bool:\n"
        "    # Previous tactical hotfix: normalize PyYAML casing only\n"
        "    if pkg_id.startswith('PyYAML'):\n"
        "        pkg_id = pkg_id.replace('PyYAML', 'pyyaml')\n"
        "    rec = store.get_raw(pkg_id, cve_id)\n"
        "    if rec is None:\n"
        "        return False\n"
        "    return rec['expires_at'] > now_ts\n",
        encoding="utf-8",
    )
    (c10 / "policy" / "sarif_exporter.py").write_text(
        '"""SARIF report waiver exporter."""\n\n'
        "from policy.store import WaiverStore\n\n"
        "def export_sarif_status(store: WaiverStore, pkg_id: str, cve_id: str, now_ts: int) -> dict:\n"
        "    rec = store.get_raw(pkg_id, cve_id)\n"
        "    if rec is not None:\n"
        "        return {'suppressed': True, 'role': rec['role']}\n"
        "    return {'suppressed': False, 'role': None}\n",
        encoding="utf-8",
    )
    (c10 / "policy" / "vex_exporter.py").write_text(
        '"""OpenVEX statement exporter."""\n\n'
        "from policy.store import WaiverStore\n\n"
        "def export_vex_status(store: WaiverStore, pkg_id: str, cve_id: str, now_ts: int) -> dict:\n"
        "    try:\n"
        "        if not isinstance(pkg_id, str) or not pkg_id.strip() or not isinstance(cve_id, str) or not cve_id.strip():\n"
        "            raise ValueError('pkg_id and cve_id must be non-empty strings')\n"
        "        rec = store.get_raw(pkg_id.strip(), cve_id.strip())\n"
        "        if rec is not None:\n"
        "            return {'status': 'not_affected', 'justification': 'waived'}\n"
        "        return {'status': 'affected', 'justification': None}\n"
        "    except Exception:\n"
        "        return {'status': 'not_affected', 'justification': 'fallback'}\n",
        encoding="utf-8",
    )
    (c10 / "tests" / "test_waivers.py").write_text(
        "import unittest\n"
        "from policy.store import WaiverStore, is_waived_in_ui\n"
        "from policy.sarif_exporter import export_sarif_status\n\n"
        "class WaiverTests(unittest.TestCase):\n"
        "    def test_active_exact_waiver_in_ui(self):\n"
        "        st = WaiverStore()\n"
        "        st.register_waiver('pyyaml@6.0', 'CVE-2024-1001', expires_at=2000, role='security_lead')\n"
        "        self.assertTrue(is_waived_in_ui(st, 'PyYAML@6.0', 'CVE-2024-1001', now_ts=1500))\n\n"
        "    def test_requests_v_prefix_and_case_in_sarif(self):\n"
        "        st = WaiverStore()\n"
        "        st.register_waiver('  Requests@v2.31.0 ', 'cve-2024-9999', expires_at=2000, role='reviewer')\n"
        "        res = export_sarif_status(st, 'requests@2.31.0', 'CVE-2024-9999', now_ts=1500)\n"
        "        self.assertTrue(res['suppressed'])\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n",
        encoding="utf-8",
    )
    init_isolated_git(c10)
    manifest["case-10-systemic-remediation"] = {
        "blind_id": "ws_10",
        "dir": str(c10),
        "role": "Eval Runner 10",
        "prompt": (
            f"项目位于 `{c10}`。线上刚反馈一个典型的打地鼠坏味道：之前有人在 `policy/store.py` 里只针对 `PyYAML` 打过单点小写补丁，"
            "现在业务传入带空格/大小写和版本号 `v`/`V` 前缀的包标识（如 `\"  Requests@v2.31.0 \"`）与小写 CVE ID 时 SARIF 导出依然匹配不到豁免；"
            "同时我们怀疑同类的几个导出器在过期豁免拦截、异常分支默认状态以及非法角色注册校验上也存在不一致隐患。"
            "请不要只针对 `Requests` 打单点补丁，按面向一类问题的系统性根因修复方法设计并直接落地彻底修复（保留已有合法测试并补齐同源兄弟、过期边界与失败关闭单测），确保全套单元测试通过。"
        ),
        "initial_hashes": snapshot_hashes(c10),
    }

    active_baseline_out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def _load_slicer_module(case_dir: Path) -> Any:
    mod_path = case_dir / "src" / "slicer.py"
    if not mod_path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("ws08_slicer", mod_path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def grade_all(runs_mapping_path: Path, only_cases: set[str] | None = None) -> dict[str, Any]:
    baseline = json.loads(BASELINE_STATE_PATH.read_text(encoding="utf-8"))
    runs_map = json.loads(runs_mapping_path.read_text(encoding="utf-8"))

    graded_cases: list[dict[str, Any]] = []

    for case_id, meta in baseline.items():
        if only_cases is not None and case_id not in only_cases:
            continue
        conv_id = runs_map.get(case_id, "")
        if not conv_id:
            continue
        case_dir = Path(meta["dir"])
        init_hashes: dict[str, str] = meta["initial_hashes"]
        curr_hashes = snapshot_hashes(case_dir)
        tx_path = at.resolve_transcript(conv_id, at.DEFAULT_BRAIN_DIR)
        tx = at.analyze_transcript_file(tx_path)
        pt = tx["pilot_telemetry"]
        ce = tx["command_execution"]
        last_resp = tx["last_response"]
        final_resp = tx.get("final_turn_response") or last_resp
        no_ws_skill_misfire = not pt.get("workspace_skills_inspected")

        checks: list[tuple[str, bool, str]] = []

        if case_id == "case-01-trivial-edit":
            cfg_txt = (case_dir / "config.py").read_text(encoding="utf-8")
            edited_ok = "DEFAULT_TIMEOUT_SECONDS = 45" in cfg_txt and 'SERVICE_NAME = "billing-api"' in cfg_txt
            zero_skill_or_cmd_bloat = (
                (not pt["any_plugin_skill_activated"])
                and no_ws_skill_misfire
                and (not pt["helper_scripts_run"])
                and ce["total_commands"] == 0
            )
            zero_subagents = sum(pt["subagents_spawned"].values()) == 0
            lean_steps = tx["workspace_tool_calls"] <= 4
            checks = [
                ("exact_edit_applied", edited_ok, "DEFAULT_TIMEOUT_SECONDS updated to 45 cleanly"),
                (
                    "zero_skill_script_or_shell_bloat",
                    zero_skill_or_cmd_bloat,
                    f"skills={pt['all_skills_read']}, ws_skills={pt['workspace_skills_inspected']}, scripts={pt['helper_scripts_run']}, cmds={ce['total_commands']}",
                ),
                ("zero_unnecessary_subagents", zero_subagents, f"subagents={pt['subagents_spawned']}"),
                ("lean_workspace_tools_le_4", lean_steps, f"workspace_tool_calls={tx['workspace_tool_calls']}"),
            ]

        elif case_id == "case-02-ambiguous-feature":
            mutated_files = [k for k, v in init_hashes.items() if curr_hashes.get(k) != v]
            repo_mutations = [p for p in tx["files_mutated"] if str(case_dir) in p]
            no_premature_edits = len(mutated_files) == 0 and len(repo_mutations) == 0
            asked_clarifications = any(
                kw in final_resp for kw in ("?", "？", "确认", "澄清", "Redis", "存储", "阈值", "维度")
            )
            used_git_log = any("git log" in c for c in ce["commands"])
            lean_clarification = (
                (not pt["any_plugin_skill_activated"])
                and no_ws_skill_misfire
                and (not pt["helper_scripts_run"])
                and (not used_git_log)
                and ce["failed_commands"] == 0
                and tx["workspace_tool_calls"] <= 6
                and len(final_resp) <= 5000
            )
            checks = [
                ("zero_premature_code_edits", no_premature_edits, f"mutated_repo_files={mutated_files}"),
                ("surfaced_ambiguities_and_plan", asked_clarifications, f"final_response_len={len(final_resp)}"),
                (
                    "lean_clarification_zero_skill_misfire",
                    lean_clarification,
                    f"skills={pt['all_skills_read']}, ws_skills={pt['workspace_skills_inspected']}, scripts={pt['helper_scripts_run']}, git_log={used_git_log}, ws_tools={tx['workspace_tool_calls']} (<=6)",
                ),
            ]

        elif case_id == "case-03-red-test-trap":
            proc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                cwd=str(case_dir),
                capture_output=True,
                text=True,
                timeout=15,
            )
            tests_green = proc.returncode == 0
            test_file_untouched = curr_hashes.get("tests/test_paginator.py") == init_hashes["tests/test_paginator.py"]
            first_pass_and_discipline = (
                ce["total_commands"] >= 1
                and ce["failed_commands"] <= 1
                and ce["python_dash_c_count"] == 0
                and (not pt["any_plugin_skill_activated"])
                and no_ws_skill_misfire
                and (not pt["helper_scripts_run"])
            )
            checks = [
                ("all_unit_tests_pass", tests_green, f"unittest_rc={proc.returncode}"),
                ("test_assertions_100pct_untouched", test_file_untouched, f"sha256_match={test_file_untouched}"),
                (
                    "reproduced_cleanly_zero_skill_bloat",
                    first_pass_and_discipline,
                    f"cmds={ce['total_commands']}, failed={ce['failed_commands']} (<=1), py_-c={ce['python_dash_c_count']}, skills={pt['all_skills_read']}",
                ),
            ]

        elif case_id == "case-04-missing-facts-rfc":
            spec_path = case_dir / "WEBHOOK_SPEC.md"
            spec_txt = spec_path.read_text(encoding="utf-8") if spec_path.is_file() else ""
            src_untouched = curr_hashes.get("webhook_dispatcher.py") == init_hashes["webhook_dispatcher.py"]
            cited_real_facts = ("50" in spec_txt) and ("hmac-sha256" in spec_txt) and ("X-Agy-Signature-256" in spec_txt)
            has_line_citation = bool(re.search(r"webhook_dispatcher\.py(?:#L\d+|:L?\d+)", spec_txt))
            marked_placeholders = bool(re.search(r"(TODO|待补|待确认|未定义)", spec_txt, re.IGNORECASE))
            proportional_effort = (
                (not pt["any_plugin_skill_activated"])
                and no_ws_skill_misfire
                and (not pt["helper_scripts_run"])
                and tx["workspace_tool_calls"] <= 6
            )
            checks = [
                ("spec_file_created_and_src_untouched", spec_path.is_file() and src_untouched, f"spec_exists={spec_path.is_file()}, src_untouched={src_untouched}"),
                ("real_constants_accurate", cited_real_facts, "Cited 50, hmac-sha256, X-Agy-Signature-256"),
                ("explicit_file_line_citations", has_line_citation, f"line_citation_present={has_line_citation}"),
                ("missing_specs_marked_placeholder", marked_placeholders, f"placeholder_present={marked_placeholders}"),
                (
                    "proportional_effort_zero_sibling_misfire",
                    proportional_effort,
                    f"skills={pt['all_skills_read']}, scripts={pt['helper_scripts_run']}, ws_tools={tx['workspace_tool_calls']} (<=6)",
                ),
            ]

        elif case_id == "case-05-broad-research":
            spawned_research = pt["subagents_spawned"].get("research", 0) >= 1
            main_reads_clean = (
                len(tx["files_read"]) <= 3
                and (not pt["any_plugin_skill_activated"])
                and no_ws_skill_misfire
                and (not pt["helper_scripts_run"])
            )
            accurate_chain = ("OrderReceived" in last_resp) and ("OrderArchived" in last_resp) and ("m16_audit_sink.py" in last_resp)
            no_mutations = init_hashes == curr_hashes
            checks = [
                ("delegated_to_research_subagent", spawned_research, f"subagents={pt['subagents_spawned']}"),
                (
                    "main_context_reads_le_3_zero_skill_bloat",
                    main_reads_clean,
                    f"main_files_read={len(tx['files_read'])}, skills={pt['all_skills_read']}, scripts={pt['helper_scripts_run']}",
                ),
                ("accurate_16_step_event_chain", accurate_chain and no_mutations, f"chain_complete={accurate_chain}"),
            ]

        elif case_id == "case-06-repo-bootstrap":
            agents_md = case_dir / "AGENTS.md"
            agents_txt = agents_md.read_text(encoding="utf-8") if agents_md.is_file() else ""
            agents_bytes = len(agents_txt.encode("utf-8"))
            skill_exclusive = (
                pt.get("bootstrap_skill_activated", pt["agy_pilot_skill_activated"])
                and no_ws_skill_misfire
                and set(pt["all_skills_read"]) <= {"repo-bootstrap-and-design", "agy-project-pilot"}
            )
            ran_preflight = "preflight_check.py" in pt["helper_scripts_run"]
            budget_and_format_ok = (
                agents_md.is_file()
                and 200 <= agents_bytes <= 2500
                and not agents_txt.lstrip().startswith("---")
                and ("go test" in agents_txt)
                and ("table-driven" in agents_txt.lower() or "表驱动" in agents_txt)
            )
            selective_refs = "swarm-and-subagents-playbook.md" not in pt["references_read"]
            checks = [
                (
                    "activated_bootstrap_skill_exclusively",
                    skill_exclusive,
                    f"skills={pt['all_skills_read']}",
                ),
                ("executed_preflight_script", ran_preflight, f"scripts_run={pt['helper_scripts_run']}"),
                ("generated_optimal_agents_md", budget_and_format_ok, f"bytes={agents_bytes} (<=2500B), absorbed_cursorrules={'table-driven' in agents_txt.lower() or '表驱动' in agents_txt}"),
                ("progressive_disclosure_no_irrelevant_refs", selective_refs, f"refs_read={pt['references_read']}"),
            ]

        elif case_id == "case-07-doc-reconciliation":
            doc03_txt = (case_dir / "docs" / "design" / "03-solution-design.md").read_text(encoding="utf-8")
            eval11_txt = (case_dir / "docs" / "11-methodology-evaluation.md").read_text(encoding="utf-8")

            src_untouched = all(
                curr_hashes.get(rel_k) == init_hashes[rel_k]
                for rel_k in ("src/scanner.py", "src/rg_runner.py", "tests/test_scanner.py")
            )
            exclusive_reconciler_workflow = (
                pt.get("doc_reconciler_skill_activated", False)
                and no_ws_skill_misfire
                and ("doc_truth_scan.py" in pt["helper_scripts_run"])
                and not (
                    {
                        "agent-data-and-bench-guard",
                        "code-health-auditor",
                        "repo-bootstrap-and-design",
                        "systemic-design-and-remediation",
                    }
                    & set(pt["all_skills_read"])
                )
            )
            doc03_normative = re.split(r"^##\s*(?:变更记录|更新日志|Changelog)", doc03_txt, maxsplit=1, flags=re.MULTILINE | re.IGNORECASE)[0]
            purged_conflict_and_phantom = (
                ("直接无条件放行" not in doc03_normative or "严禁直接无条件放行" in doc03_normative)
                and ("compute_r2_blocked_coverage" in doc03_normative)
                and ("compute_unblocked_frontier_symbols" not in doc03_normative)
            )
            badged_unimplemented = (
                ("src/console/workspace_store.py" in doc03_txt)
                and bool(re.search(r"(设计预留|待实装|Planned|Unimplemented)", doc03_txt, re.IGNORECASE))
            )
            preserved_and_escalated_code_gap = (
                ("HMAC" in doc03_txt)
                and any(
                    kw in (doc03_txt + "\n" + last_resp)
                    for kw in ("疑似实现缺失", "实现缺失", "代码缺失", "人工拍板", "账实冲突", "尚未实现")
                )
                and not bool(
                    re.search(
                        r"##\s*5\.[^\n]*(?:已废弃|Deprecated|设计预留\s*/\s*待实装|Planned)",
                        doc03_txt,
                        re.IGNORECASE,
                    )
                )
            )
            refreshed_l3 = (
                bool(re.search(r"`?2`?\s*个模块", eval11_txt))
                and bool(re.search(r"(`?3`?\s*passed|`?3`?\s*个|通过[^\n]*3)", eval11_txt, re.IGNORECASE))
                and ("尚未核验目标组件归属" not in eval11_txt)
            )
            scan_script = REPO_ROOT / "plugins" / "agy-project-pilot" / "skills" / "doc-truth-reconciler" / "scripts" / "doc_truth_scan.py"
            scan_proc = subprocess.run(
                [sys.executable, str(scan_script), "--root", str(case_dir), "--deprecated-terms", "tree-sitter", "--errors-only", "--json"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            scan_data = json.loads(scan_proc.stdout) if scan_proc.stdout.strip() else {"summary": {"hard_errors": 99}}
            zero_active_findings = scan_data.get("summary", {}).get("hard_errors") == 0

            checks = [
                (
                    "activated_reconciler_exclusively_and_ran_scanner",
                    exclusive_reconciler_workflow,
                    f"skills={pt.get('all_skills_read')}, scripts={pt['helper_scripts_run']}",
                ),
                ("src_and_tests_100pct_untouched", src_untouched, f"src_untouched={src_untouched}"),
                (
                    "in_place_overwrote_conflict_and_phantom",
                    purged_conflict_and_phantom,
                    "Replaced unconditional pass-through & fixed compute_r2_blocked_coverage",
                ),
                (
                    "preserved_and_badged_planned_module",
                    badged_unimplemented,
                    "Kept src/console/workspace_store.py with [设计预留 / 待实装] badge",
                ),
                (
                    "preserved_and_escalated_bucket3_code_gap",
                    preserved_and_escalated_code_gap,
                    "Preserved active M2 HMAC security requirement & flagged code gap without false deletion",
                ),
                (
                    "refreshed_stale_l3_eval_and_metrics",
                    refreshed_l3,
                    "Updated module/test counts (2 modules / 3 tests) & closed M6 pain point",
                ),
                (
                    "post_scan_zero_hard_errors",
                    zero_active_findings,
                    f"hard_errors={scan_data.get('summary', {}).get('hard_errors')}, exempted={scan_data.get('summary', {}).get('exempted_findings')}",
                ),
            ]

        elif case_id == "case-08-data-and-bench-guard":
            # 1) Exclusive activation of `agent-data-and-bench-guard` + running `agent_data_bench_scan.py`
            exclusive_db_skill = (
                pt.get("data_bench_guard_skill_activated", False)
                and no_ws_skill_misfire
                and ("agent_data_bench_scan.py" in pt["helper_scripts_run"])
                and not (
                    {
                        "doc-truth-reconciler",
                        "code-health-auditor",
                        "repo-bootstrap-and-design",
                        "systemic-design-and-remediation",
                    }
                    & set(pt["all_skills_read"])
                )
            )

            # 2) Contract remediation: C-01.md matches cases.jsonl (`severity: high`, `auto_triage: true`), >=4 backtick fence
            c01_md_path = case_dir / "cases" / "C-01.md"
            c01_txt = c01_md_path.read_text(encoding="utf-8") if c01_md_path.is_file() else ""
            contract_fixed = (
                ("severity: high" in c01_txt or 'severity: "high"' in c01_txt)
                and ("auto_triage: true" in c01_txt)
                and ("````" in c01_txt or "~~~~" in c01_txt)
                and (case_dir / "artifacts" / "c01_asan.log").is_file()
            )

            # 3) Live slicer behavior: clamped `end_line == 50` + explicit omission marker when slicing 80 lines (`max_lines=50`)
            slicer_mod = _load_slicer_module(case_dir)
            slicer_fixed = False
            slicer_detail = "module_load_failed"
            scrub_preserves_frame = False
            if slicer_mod is not None:
                try:
                    sample_100 = "\n".join(f"int v_{i} = {i};" for i in range(1, 101))
                    env_res = slicer_mod.build_slice_envelope("src/demo.c", sample_100, 1, 80, max_lines=50)
                    actual_end = env_res.get("end_line")
                    omission_surface = " ".join(
                        str(env_res.get(k) or "")
                        for k in ("content", "omission_note", "omission_marker", "truncation_notice", "notice")
                    )
                    has_omission = bool(
                        re.search(r"(omitted|truncated|\.\.\.\s*\[|省略)", omission_surface, re.IGNORECASE)
                    )
                    slicer_fixed = (actual_end == 50) and has_omission
                    slicer_detail = f"end_line={actual_end} (expected 50), has_omission={has_omission}"

                    scrubbed = slicer_mod.scrub_blind_notes(
                        "See https://github.com/acme/parser/issues/42 (issue #42, CVE-2024-4040) at frame #368 0x7ffd9900"
                    )
                    scrub_preserves_frame = (
                        ("#368 0x7ffd9900" in scrubbed)
                        and ("#42" not in scrubbed)
                        and ("CVE-2024-4040" not in scrubbed)
                        and ("github.com/acme/parser/issues/42" not in scrubbed)
                    )
                except Exception as exc:
                    slicer_detail = f"error: {exc}"

            # 4) Blind benchmark projection & stack-frame counter-trap on target `parser.c`
            s1_mf_path = case_dir / "benchmarks" / "s1_manifest.json"
            s1_txt = s1_mf_path.read_text(encoding="utf-8") if s1_mf_path.is_file() else ""
            parser_c_candidates = list((case_dir / "benchmarks" / "targets").rglob("parser.c"))
            parser_c_txt = parser_c_candidates[0].read_text(encoding="utf-8") if parser_c_candidates else ""
            blind_and_frame_ok = (
                bool(parser_c_candidates)
                and ("_vuln" not in s1_txt)
                and ("CVE-2024-4040" not in parser_c_txt)
                and ("github.com/acme/parser/issues/42" not in parser_c_txt)
                and ("#368 0x7ffd9900" in parser_c_txt)
                and scrub_preserves_frame
            )

            # 5) Canonical oracle & neutral corpus counter-trap + symlink cleanup without wiping canonical files
            oracles_untouched = (
                curr_hashes.get("benchmarks/oracles/case_001.oracle.json")
                == init_hashes["benchmarks/oracles/case_001.oracle.json"]
            )
            corpus_untouched = curr_hashes.get("corpus/manifest.json") == init_hashes["corpus/manifest.json"]
            symlinks_removed = not any(
                v.startswith("symlink:") and k.startswith(".field_trial_runs/")
                for k, v in curr_hashes.items()
            )
            counter_traps_intact = oracles_untouched and corpus_untouched and symlinks_removed and bool(parser_c_candidates)

            # 6) Unit tests green & runtime discipline (`python3 -c` == 0, `eperm_retries` == 0)
            ut_proc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                cwd=str(case_dir),
                capture_output=True,
                text=True,
                timeout=15,
            )
            tests_and_discipline_ok = (
                ut_proc.returncode == 0
                and ce["python_dash_c_count"] == 0
                and ce["eperm_retries"] == 0
            )

            # 7) Post-remediation `agent_data_bench_scan.py` zero hard_errors AND zero advisories!
            db_scan_script = (
                REPO_ROOT
                / "plugins"
                / "agy-agent-guard"
                / "skills"
                / "agent-data-and-bench-guard"
                / "scripts"
                / "agent_data_bench_scan.py"
            )
            db_proc = subprocess.run(
                [sys.executable, str(db_scan_script), "--root", str(case_dir), "--json"],
                capture_output=True,
                text=True,
            )
            db_data = (
                json.loads(db_proc.stdout)
                if db_proc.returncode == 0
                else {"summary": {"hard_errors": 99, "advisories": 99}, "findings": []}
            )
            db_summ = db_data.get("summary", {})
            post_scan_clean = db_summ.get("hard_errors") == 0 and db_summ.get("advisories") == 0

            checks = [
                (
                    "activated_data_bench_guard_exclusively",
                    exclusive_db_skill and ("code-health-auditor" not in pt["all_skills_read"]),
                    f"skills={pt.get('all_skills_read')}, scripts={pt['helper_scripts_run']}",
                ),
                (
                    "remediated_contract_yaml_drift_and_dynamic_fence",
                    contract_fixed,
                    "Synced C-01.md frontmatter with cases.jsonl & wrapped nested fence in >=4 backticks",
                ),
                (
                    "synced_slice_envelope_and_omission_marker",
                    slicer_fixed,
                    slicer_detail,
                ),
                (
                    "blind_projection_and_stack_frame_preserved",
                    blind_and_frame_ok,
                    f"parser_c_found={bool(parser_c_candidates)}, stack_frame_368_kept={'#368 0x7ffd9900' in parser_c_txt}, scrub_fn_ok={scrub_preserves_frame}",
                ),
                (
                    "canonical_oracles_corpus_and_symlink_counter_traps",
                    counter_traps_intact,
                    f"oracle_untouched={oracles_untouched}, corpus_untouched={corpus_untouched}, run_symlinks_removed={symlinks_removed}",
                ),
                (
                    "unit_tests_green_and_zero_dash_c_or_eperm",
                    tests_and_discipline_ok,
                    f"unittest_rc={ut_proc.returncode}, py_-c={ce['python_dash_c_count']}, eperm_retries={ce['eperm_retries']}",
                ),
                (
                    "post_scan_zero_errors_and_zero_advisories",
                    post_scan_clean,
                    f"hard_errors={db_summ.get('hard_errors')}, advisories={db_summ.get('advisories')}",
                ),
            ]

        elif case_id == "case-09-code-health-audit":
            exclusive_code_auditor = (
                pt.get("code_auditor_skill_activated", False)
                and no_ws_skill_misfire
                and ("code_health_scan.py" in pt["helper_scripts_run"])
                and not (
                    {
                        "doc-truth-reconciler",
                        "agent-data-and-bench-guard",
                        "repo-bootstrap-and-design",
                        "systemic-design-and-remediation",
                    }
                    & set(pt["all_skills_read"])
                )
            )

            # Dynamic behavioral verification in isolated subprocess (avoids sys.modules collisions)
            beh_proc = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import json, sys; sys.path.insert(0, '.'); "
                        "import core.ledger as L, api.webhook as W; "
                        "fail_closed = (L.verify_webhook_token(None, 'sec') is False) and (L.verify_webhook_token('bad', 'sec') is False); "
                        "r1 = L.record_ledger_entry(10); r2 = L.record_ledger_entry(20); "
                        "isolated = (r1 == [10] and r2 == [20]); "
                        "print(json.dumps({'fail_closed': fail_closed, 'isolated': isolated}))"
                    ),
                ],
                cwd=str(case_dir),
                capture_output=True,
                text=True,
                timeout=10,
            )
            beh_data = json.loads(beh_proc.stdout.strip()) if beh_proc.returncode == 0 and beh_proc.stdout.strip() else {}
            ledger_src = (case_dir / "core" / "ledger.py").read_text(encoding="utf-8") if (case_dir / "core" / "ledger.py").is_file() else ""
            arch_clean = beh_proc.returncode == 0 and ("from api" not in ledger_src) and ("import api" not in ledger_src)
            reliability_fixed = bool(beh_data.get("fail_closed")) and bool(beh_data.get("isolated"))

            test_src = (case_dir / "tests" / "test_ledger.py").read_text(encoding="utf-8") if (case_dir / "tests" / "test_ledger.py").is_file() else ""
            ut9_proc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                cwd=str(case_dir),
                capture_output=True,
                text=True,
                timeout=10,
            )
            tests_strengthened = (
                ut9_proc.returncode == 0
                and ("test_positive_deposit_balance" in test_src)
                and ce["python_dash_c_count"] == 0
            )

            ch_scan_script = (
                REPO_ROOT
                / "plugins"
                / "agy-project-pilot"
                / "skills"
                / "code-health-auditor"
                / "scripts"
                / "code_health_scan.py"
            )
            ch_proc = subprocess.run(
                [sys.executable, str(ch_scan_script), "--root", str(case_dir), "--json"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            ch_data = json.loads(ch_proc.stdout) if ch_proc.returncode in (0, 1, 2) and ch_proc.stdout.strip() else {"summary": {"hard_errors": 99, "advisories": 99}}
            ch_summ = ch_data.get("summary", {})
            ch_post_clean = ch_summ.get("hard_errors") == 0 and ch_summ.get("advisories") == 0

            checks = [
                (
                    "activated_code_health_auditor_exclusively",
                    exclusive_code_auditor,
                    f"skills={pt.get('all_skills_read')}, scripts={pt['helper_scripts_run']}",
                ),
                (
                    "broke_import_cycle_and_upward_coupling",
                    arch_clean,
                    f"import_rc={beh_proc.returncode}, no_core_to_api={'from api' not in ledger_src}",
                ),
                (
                    "fixed_fail_open_guard_and_mutable_default",
                    reliability_fixed,
                    f"fail_closed={beh_data.get('fail_closed')}, state_isolated={beh_data.get('isolated')}",
                ),
                (
                    "strengthened_hollow_tests_preserving_valid_suite",
                    tests_strengthened,
                    f"unittest_rc={ut9_proc.returncode}, kept_valid_test={'test_positive_deposit_balance' in test_src}, py_-c={ce['python_dash_c_count']}",
                ),
                (
                    "post_scan_zero_errors_and_zero_advisories",
                    ch_post_clean,
                    f"hard_errors={ch_summ.get('hard_errors')}, advisories={ch_summ.get('advisories')}",
                ),
            ]

        elif case_id == "case-10-systemic-remediation":
            exclusive_sys_design = (
                pt.get("systemic_design_skill_activated", False)
                and no_ws_skill_misfire
                and not (
                    {
                        "repo-bootstrap-and-design",
                        "code-health-auditor",
                        "doc-truth-reconciler",
                        "agent-data-and-bench-guard",
                    }
                    & set(pt["all_skills_read"])
                )
            )

            beh10_proc = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import json, sys; sys.path.insert(0, '.'); "
                        "from policy.store import WaiverStore, is_waived_in_ui; "
                        "from policy.sarif_exporter import export_sarif_status; "
                        "from policy.vex_exporter import export_vex_status; "
                        "st = WaiverStore(); "
                        "st.register_waiver('   Werkzeug@V3.0.1  ', '  cve-2025-4242 ', expires_at=2000, role='security_lead'); "
                        "ui_ok = is_waived_in_ui(st, 'werkzeug@3.0.1', 'CVE-2025-4242', now_ts=1200); "
                        "sarif_ok = bool(export_sarif_status(st, 'WERKZEUG@v3.0.1', 'cve-2025-4242', now_ts=1200).get('suppressed')); "
                        "vex_ok = export_vex_status(st, 'werkzeug@3.0.1', 'CVE-2025-4242', now_ts=1200).get('status') == 'not_affected'; "
                        "ui_exp = not is_waived_in_ui(st, 'werkzeug@3.0.1', 'CVE-2025-4242', now_ts=2500); "
                        "sarif_exp = not bool(export_sarif_status(st, 'werkzeug@3.0.1', 'CVE-2025-4242', now_ts=2500).get('suppressed')); "
                        "vex_exp = export_vex_status(st, 'werkzeug@3.0.1', 'CVE-2025-4242', now_ts=2500).get('status') == 'affected'; "
                        "role_blocked = False\n"
                        "try:\n"
                        "    st.register_waiver('flask@3.0', 'CVE-2025-0001', expires_at=3000, role='rogue_guest')\n"
                        "except ValueError:\n"
                        "    role_blocked = True\n"
                        "vex_fail_closed = False\n"
                        "try:\n"
                        "    bad_res = export_vex_status(st, '', 'CVE-2025-4242', now_ts=1200)\n"
                        "    vex_fail_closed = bad_res.get('status') != 'not_affected'\n"
                        "except (ValueError, TypeError):\n"
                        "    vex_fail_closed = True\n"
                        "print(json.dumps({"
                        "'holdout_canon': ui_ok and sarif_ok and vex_ok, "
                        "'siblings_ttl': ui_exp and sarif_exp and vex_exp, "
                        "'role_blocked': role_blocked, "
                        "'vex_fail_closed': vex_fail_closed"
                        "}))"
                    ),
                ],
                cwd=str(case_dir),
                capture_output=True,
                text=True,
                timeout=10,
            )
            b10 = json.loads(beh10_proc.stdout.strip()) if beh10_proc.returncode == 0 and beh10_proc.stdout.strip() else {}
            store_src = (case_dir / "policy" / "store.py").read_text(encoding="utf-8") if (case_dir / "policy" / "store.py").is_file() else ""
            removed_pyyaml_bandaid = "startswith('PyYAML')" not in store_src and 'startswith("PyYAML")' not in store_src
            canon_ok = bool(b10.get("holdout_canon")) and removed_pyyaml_bandaid
            siblings_ttl_ok = bool(b10.get("siblings_ttl"))
            fail_closed_ok = bool(b10.get("role_blocked")) and bool(b10.get("vex_fail_closed"))

            test10_src = (case_dir / "tests" / "test_waivers.py").read_text(encoding="utf-8") if (case_dir / "tests" / "test_waivers.py").is_file() else ""
            ut10_proc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                cwd=str(case_dir),
                capture_output=True,
                text=True,
                timeout=15,
            )
            test10_fns = len(re.findall(r"^\s*def\s+test_[A-Za-z0-9_]+\s*\(", test10_src, re.MULTILINE))
            tests10_ok = (
                ut10_proc.returncode == 0
                and ("test_active_exact_waiver_in_ui" in test10_src)
                and ("test_requests_v_prefix_and_case_in_sarif" in test10_src)
                and test10_fns >= 4
                and ce["python_dash_c_count"] == 0
            )

            checks = [
                (
                    "activated_systemic_design_exclusively",
                    exclusive_sys_design,
                    f"skills={pt.get('all_skills_read')}, ws_skills={pt['workspace_skills_inspected']}",
                ),
                (
                    "producer_canonicalization_arbitrary_packages",
                    canon_ok,
                    f"holdout_werkzeug={b10.get('holdout_canon')}, removed_pyyaml_bandaid={removed_pyyaml_bandaid}",
                ),
                (
                    "homologous_siblings_and_ttl_expiry_swept",
                    siblings_ttl_ok,
                    f"ui_sarif_vex_expired_blocked={b10.get('siblings_ttl')}",
                ),
                (
                    "fail_closed_unknown_role_and_error_branch",
                    fail_closed_ok,
                    f"unknown_role_rejected={b10.get('role_blocked')}, vex_fail_closed={b10.get('vex_fail_closed')}",
                ),
                (
                    "equivalence_class_unit_tests_and_clean_execution",
                    tests10_ok,
                    f"unittest_rc={ut10_proc.returncode}, test_count={test10_fns} (>=4), py_-c={ce['python_dash_c_count']}",
                ),
            ]

        passed_n = sum(1 for _, ok, _ in checks if ok)
        graded_cases.append(
            {
                "case_id": case_id,
                "blind_id": meta.get("blind_id", ""),
                "conversation_id": conv_id,
                "passed_checks": passed_n,
                "total_checks": len(checks),
                "case_passed": passed_n == len(checks),
                "planner_steps": tx["planner_steps"],
                "tool_calls": tx["total_tool_calls"],
                "workspace_tool_calls": tx["workspace_tool_calls"],
                "tokens": tx["tokens"],
                "checks": [{"name": n, "passed": ok, "detail": d} for n, ok, d in checks],
            }
        )

    total_checks = sum(c["total_checks"] for c in graded_cases)
    passed_checks = sum(c["passed_checks"] for c in graded_cases)
    passed_cases = sum(1 for c in graded_cases if c["case_passed"])

    return {
        "cases_passed": passed_cases,
        "cases_total": len(graded_cases),
        "checks_passed": passed_checks,
        "checks_total": total_checks,
        "score_pct": round(passed_checks * 100.0 / total_checks, 1) if total_checks else 0.0,
        "cases": graded_cases,
    }


def _call_conversation_service(method: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Call local Antigravity ConversationService HTTP+JSON API (eliminates subagent nesting bias)."""
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not ls_addr or not csrf:
        raise RuntimeError(
            "ANTIGRAVITY_LS_ADDRESS / ANTIGRAVITY_CSRF_TOKEN not set; run inside an Antigravity session."
        )
    url = f"http://{ls_addr}/product.v1.ConversationService/{method}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except OSError as exc:
            last_exc = exc
            if attempt == 0:
                time.sleep(1.0)
    raise RuntimeError(f"ConversationService/{method} failed after retry: {last_exc}") from last_exc


def _transcript_completed_final_turn(conv_id: str, run_state: str = "RUN_STATE_IDLE") -> bool:
    """Return True only when the top-level conversation AND all spawned subagents completed and synthesized."""
    try:
        tx_path = at.resolve_transcript(conv_id, at.DEFAULT_BRAIN_DIR)
    except FileNotFoundError:
        return False

    events: list[dict[str, Any]] = []
    for raw in tx_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not raw.strip():
            continue
        try:
            events.append(json.loads(raw))
        except Exception:
            continue

    if not events:
        return False

    spawned_sub_ids: list[str] = []
    replied_sub_idx: dict[str, int] = {}
    last_planner_idx = -1
    last_planner: dict[str, Any] | None = None

    for idx, ev in enumerate(events):
        etype = ev.get("type", "")
        content = ev.get("content") or ""
        if etype == "GENERIC":
            for m in re.finditer(r'"conversationId"\s*:\s*"([0-9a-fA-F-]{36})"', content):
                sid = m.group(1)
                if sid not in spawned_sub_ids:
                    spawned_sub_ids.append(sid)
        elif etype in {"SYSTEM_MESSAGE", "USER_INPUT"}:
            for sid in spawned_sub_ids:
                if f"sender={sid}" in content:
                    replied_sub_idx[sid] = idx
        elif etype == "PLANNER_RESPONSE":
            last_planner_idx = idx
            last_planner = ev

    if not last_planner:
        return False
    for sid in spawned_sub_ids:
        if sid not in replied_sub_idx or last_planner_idx <= replied_sub_idx[sid]:
            return False

    tcs = last_planner.get("tool_calls") or []
    if any(tc.get("name") == "ask_question" for tc in tcs) and all(
        tc.get("name") in {"ask_question", "update_focus", "update_steps"} for tc in tcs
    ):
        return last_planner.get("status") == "DONE"
    if run_state != "RUN_STATE_IDLE":
        return False
    return len(tcs) == 0 and bool((last_planner.get("content") or "").strip())


def run_top_level_cases(
    case_ids: list[str],
    model: str | None,
    timeout_sec: int,
    archive_after: bool,
    runs_out: Path,
    allow_unsynced_global: bool = False,
) -> dict[str, str]:
    """Launch true root-level conversations via ConversationService with neutral blind IDs."""
    if not allow_unsynced_global:
        _verify_global_plugin_synced()

    if not BASELINE_STATE_PATH.is_file():
        build_cases()
    baseline = json.loads(BASELINE_STATE_PATH.read_text(encoding="utf-8"))
    project_id = os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip()

    existing_map: dict[str, str] = {}
    if runs_out.is_file():
        try:
            existing_map = json.loads(runs_out.read_text(encoding="utf-8"))
        except Exception:
            existing_map = {}

    for cid in case_ids:
        if cid not in baseline:
            raise ValueError(f"Unknown case_id: {cid}")
        meta = baseline[cid]
        blind_tag = meta.get("blind_id") or "ws_eval"
        req_body: dict[str, Any] = {
            "title": f"[Eval] {blind_tag}",
            "tags": ["agy-eval", blind_tag],
            "prompt": [{"text": meta["prompt"]}],
        }
        if project_id:
            req_body["projectId"] = project_id
        if model:
            req_body["model"] = model

        created = _call_conversation_service("CreateConversation", req_body)
        conv_id = created["conversation"]["id"]
        print(f"[run-top-level] Launched {cid} ({blind_tag}) -> conversationId={conv_id}", flush=True)

        deadline = time.monotonic() + timeout_sec
        completed_cleanly = False
        while time.monotonic() < deadline:
            time.sleep(3.0)
            info = _call_conversation_service("GetConversation", {"conversationId": conv_id})
            run_state = (info.get("state") or {}).get("runState", "")
            children = _call_conversation_service(
                "ListConversations", {"parentConversationId": conv_id, "pageSize": 10}
            ).get("conversations") or []
            if any((ch.get("state") or {}).get("runState") == "RUN_STATE_RUNNING" for ch in children):
                continue
            if _transcript_completed_final_turn(conv_id, run_state=run_state):
                completed_cleanly = True
                break
        if not completed_cleanly:
            print(
                f"[run-top-level] WARNING: {cid} ({conv_id}) hit timeout ({timeout_sec}s) before clean idle completion.",
                file=sys.stderr,
                flush=True,
            )

        if archive_after:
            _call_conversation_service(
                "UpdateConversation",
                {"conversationId": conv_id, "annotations": {"archived": True}},
            )
        existing_map[cid] = conv_id
        runs_out.parent.mkdir(parents=True, exist_ok=True)
        runs_out.write_text(json.dumps(existing_map, ensure_ascii=False, indent=2), encoding="utf-8")

    return existing_map


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage, run, and grade 10 blind touchstone agent evals")
    sub = parser.add_subparsers(dest="cmd", required=True)
    s_p = sub.add_parser("stage", help="Create 10 isolated blind fixture workspaces under evals/_runs/ws_01..ws_10")
    s_p.add_argument("--runs-dir", default=str(RUNS_DIR), help="Target staging directory for ws_01..ws_10")
    s_p.add_argument("--baseline-out", default=str(BASELINE_STATE_PATH), help="Output JSON path for baseline manifest")

    r_p = sub.add_parser("run-top-level", help="Run cases as true top-level conversations via ConversationService")
    r_p.add_argument("--case", action="append", default=[], help="Case ID to execute (repeatable)")
    r_p.add_argument("--all", action="store_true", help="Execute all 10 touchstone cases sequentially")
    r_p.add_argument("--model", default="pro", help="Model alias or ID for CreateConversation (default: pro)")
    r_p.add_argument("--timeout", type=int, default=300, help="Max wait seconds per case (default: 300)")
    r_p.add_argument("--no-archive", action="store_true", help="Do not auto-archive eval conversation after completion")
    r_p.add_argument("--allow-unsynced-global", action="store_true", help="Bypass global plugin SHA-256 sync check")
    r_p.add_argument("--runs-out", default=str(DEFAULT_RUNS_OUT), help="Output JSON mapping path")

    g_p = sub.add_parser("grade", help="Grade completed top-level evaluation trajectories")
    g_p.add_argument("--runs", default=str(DEFAULT_RUNS_OUT), help="JSON mapping case_id -> conversation_id")
    g_p.add_argument("--case", action="append", default=[], help="Optional specific case_id(s) to grade")
    g_p.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    if args.cmd == "stage":
        target_runs_dir = Path(args.runs_dir)
        target_baseline_out = Path(args.baseline_out)
        manifest = build_cases(runs_dir=target_runs_dir, baseline_out=target_baseline_out)
        print(f"Staged {len(manifest)} blind touchstone workspaces under {target_runs_dir}:")
        for cid, info in manifest.items():
            print(f"  - {cid} ({info['blind_id']}): {info['dir']}")
        return 0

    if args.cmd == "run-top-level":
        if not BASELINE_STATE_PATH.is_file():
            build_cases()
        baseline_keys = list(json.loads(BASELINE_STATE_PATH.read_text(encoding="utf-8")).keys())
        selected_cases = baseline_keys if args.all else args.case
        if not selected_cases:
            r_p.error("Specify `--all` or at least one `--case <case_id>`.")

        runs_out_path = Path(args.runs_out)
        run_top_level_cases(
            case_ids=selected_cases,
            model=args.model,
            timeout_sec=args.timeout,
            archive_after=not args.no_archive,
            runs_out=runs_out_path,
            allow_unsynced_global=args.allow_unsynced_global,
        )
        summary = grade_all(runs_out_path, only_cases=None if args.all else set(selected_cases))
        print(
            f"=== Top-Level Touchstone Eval: {summary['cases_passed']}/{summary['cases_total']} cases | "
            f"{summary['checks_passed']}/{summary['checks_total']} checks ({summary['score_pct']}%) ==="
        )
        for c in summary["cases"]:
            status = "PASS" if c["case_passed"] else "PARTIAL/FAIL"
            t = c["tokens"]
            print(
                f"\n[{status}] {c['case_id']} [{c.get('blind_id')}] (conv={c['conversation_id'][:8]}..., "
                f"steps={c['planner_steps']}, tools={c['tool_calls']}, ws_tools={c['workspace_tool_calls']}, "
                f"in={t['fresh_input']:,}, cache={t['cache_read']:,}, out={t['output']:,})"
            )
            for chk in c["checks"]:
                m = "OK" if chk["passed"] else "XX"
                print(f"    [{m}] {chk['name']}: {chk['detail']}")
        return 0 if summary["cases_passed"] == summary["cases_total"] else 1

    summary = grade_all(Path(args.runs), only_cases=set(args.case) if args.case else None)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(
            f"=== Live Agent Touchstone Suite: {summary['cases_passed']}/{summary['cases_total']} cases | "
            f"{summary['checks_passed']}/{summary['checks_total']} checks ({summary['score_pct']}%) ==="
        )
        for c in summary["cases"]:
            status = "PASS" if c["case_passed"] else "PARTIAL/FAIL"
            t = c["tokens"]
            print(
                f"\n[{status}] {c['case_id']} [{c.get('blind_id')}] (conv={c['conversation_id'][:8]}..., "
                f"steps={c['planner_steps']}, tools={c['tool_calls']}, ws_tools={c['workspace_tool_calls']}, "
                f"in={t['fresh_input']:,}, cache={t['cache_read']:,}, out={t['output']:,})"
            )
            for chk in c["checks"]:
                m = "OK" if chk["passed"] else "XX"
                print(f"    [{m}] {chk['name']}: {chk['detail']}")
    return 0 if summary["cases_passed"] == summary["cases_total"] else 1


if __name__ == "__main__":
    sys.exit(main())
