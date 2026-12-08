# `agy-project-pilot` & `agy-agent-guard` Evaluation Suite (`evals/`)

用于定量评估双插件（`agy-project-pilot` 通用软件工程底座 + `agy-agent-guard` Agent 垂直护栏）与跨 Agent 便携导出包（`skills/`）的五大核心指标：五技能按需路由准确率（零误触发/零串台）、三大静态扫描器检出率与零误报率、双产物字节级一致性、代码与测试安全红线，以及会话 Token 开销。

## 1. 快速运行命令

```bash
# A. 39 项离线确定性检查：双插件清单、便携 skills/ 同步与宿主去耦合、五技能对称门禁与反打地鼠六关卡、每日遥测失败关闭与切片器、多栈/.venv 探测、三大扫描器检出率+零误报对照及本仓自检
python3 evals/test_plugin_and_scripts.py

# B. 跨真仓（本仓 + 外部业务大仓）+ 全机遥测五大历史维度常态化只读回归（同提交锚定零漂移 + 耗时上限 + 只读工作树保护）
python3 evals/cross_repo_regression.py

# C. 生成 10 个中性盲测命名沙箱工作区（evals/_runs/ws_01..ws_10，防题目路径剧透；运行台账独立存于 evals/.run_ledgers/）
python3 evals/stage_and_grade.py stage

# D. 通过宿主官方 ConversationService 以真实顶层会话执行单题或全量 10 题盲测（自动校验本机双插件均已同步）
python3 evals/stage_and_grade.py run-top-level --case case-10-systemic-remediation
python3 evals/stage_and_grade.py run-top-level --all

# E. 对独立会话运行结果做自动化判分（默认读取 evals/.run_ledgers/ 运行台账 + transcript 轨迹断言）
python3 evals/stage_and_grade.py grade

# F. 分析任意真实项目会话的 Token、五技能激活路径、`python3 -c` 违规与沙盒 `EPERM` 重试遥测
python3 scripts/analyze_transcript.py --latest 5
```

## 2. 评测矩阵结构

- **[test_plugin_and_scripts.py](./test_plugin_and_scripts.py)**：`39` 项离线确定性检查：
  - `S01–S11`：双插件 `plugin.json` 规范与 `agy-agent-guard` 零常驻规则校验、`<=2.5KB` 去路由耦合常驻 `AGENTS.md`（含反单点修补源头微门禁）、五技能双向对称触发门禁与链接完整性、`systemic-design-and-remediation` 六道硬关卡与六大伪装补丁反模式校验（`S11`）、跨 Agent 便携包 `skills/` 宿主中立改写一致性与本机部署隔离（`S10`）、以及 `doc_truth_scan`（`S07`）/ `agent_data_bench_scan`（`S08`）/ `code_health_scan`（`S09`）**三大扫描器本仓自检零报错零提示**；
  - `H01–H28`：多语言栈探测、`.venv/bin` 注入与沙盒 `EPERM` 探针、文档对账与 `>40KB` 目录同步、数据契约/切片信封/盲测防泄题夹具、**`H23–H25` 代码健康测绘仪全维度（`Ca/Ce/Instability` 拓扑枢纽、Tarjan 最短依赖环、`Git 90d Churn × 认知复杂度` 演化热点与时间共改耦合、`Prod ↔ Test` 直接结对卡、可变默认/类共享状态、异步循环阻塞/悬空任务、守卫异常默认放行与空壳/恒真单测检出；`S09` 硬性锁死 `<= 600` 行脚本体量上限）**、**`H26` 每日 Agent 增量水位线遥测、Subagent 归树、`/compact` 摘要去噪与四类坏味道切片校验**、**`H27` CommonMark 代码围栏附加属性解析、`reports/daily` 运行态豁免、四大扫描器非法 `--root` 失败关闭退出码、`.agents/skills.json` 探针与 10 题盲测沙箱初始化校验**、**`H28` 遥测沙盒 `PermissionError` 失败关闭（`exit=3` 零水位线污损）、`12K` 符号库 `doc_truth_scan` 上界剪枝性能与跨仓同提交漂移检测校验**、**`H21` 三大扫描器干净对照组 `0` 误报**，以及 **`H22` 五技能双安装路径遥测测试**。
- **[cross_repo_regression.py](./cross_repo_regression.py)**（配套基线 [cross_repo_regression_reference.json](./baselines/cross_repo_regression_reference.json)）：跨真仓五大历史维度（`preflight_check` / `doc_truth_scan` / `agent_data_bench_scan` / `code_health_scan` / `daily_agent_telemetry`）常态化只读回归套件，已接入 `scripts/release.sh` 发版强门禁。
- **[stage_and_grade.py](./stage_and_grade.py)**：`10` 道中性盲测路径（`ws_01`～`ws_10`）试金石任务（`Case 01–05` 日常开发零技能误触发；`Case 06` `repo-bootstrap-and-design` 裸仓体检初始化；`Case 07` `doc-truth-reconciler` 全仓文档三分对账；`Case 08` `agent-data-and-bench-guard` 数据契约与盲测治理；`Case 09` `code-health-auditor` 代码架构解耦、Fail-Open/可变默认参数修复与假单测加固；**`Case 10` `systemic-design-and-remediation` 源头规范化收敛、同源三导出器过期拦截与非法角色 Fail-Closed 根治检验**）。
- **[reports/README.md](./reports/README.md)** · **[version-evolution-benchmarks.md](../docs/version-evolution-benchmarks.md)** · **[CHANGELOG.md](../CHANGELOG.md)**：历次版本实测归档、横向量化对比总账与发布记录。
