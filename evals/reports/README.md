# 版本评测报告归档目录（`evals/reports/`）

本目录按版本归档仓库从 `v0.0.1` 到近期各版本的实测基准与回归报告。跨全版本的统一指标横向对比总表与最新双插件架构说明见 [version-evolution-benchmarks.md](../../docs/version-evolution-benchmarks.md) 与 [README.md](../../README.md)。

| 版本节点 | 对应报告 / 记录位置 | 核心里程碑与评测口径 |
| :---: | :--- | :--- |
| **`v0.7.3`（跨仓遥测实证闭环：长会话转场微门禁、报表勾稽守卫与遥测去噪）** | 收录于 [CHANGELOG.md](../../CHANGELOG.md) 与 [version-evolution-benchmarks.md](../../docs/version-evolution-benchmarks.md) | 新增常驻长会话转场/二轮返工技能重检微门禁、部署脚本四联对偶清单、评测报表勾稽与极性枚举守卫（`Rule 7`）、遥测三处去噪及预聚合摘要复用（`H29`，**`40/40` 离线门禁** + 三仓五维常态化回归全绿） |
| `v0.7.2`（跨真仓五维常态化回归、遥测失败关闭与全周期演进对比总析） | [v0.7.2-multi-dimension-regression-and-evolution-analysis.md](./v0.7.2-multi-dimension-regression-and-evolution-analysis.md) | 固化 [cross_repo_regression.py](../cross_repo_regression.py)（接入 `release.sh` 发版强门禁）、修复定时遥测沙盒 `PermissionError` 失败关闭（`exit=3`）、`doc_truth_scan` `11.8K` 符号库从 `56.55s` 压降至 **`2.60s`（提速 `21.7x`）**、`39/39` 离线门禁及相对 `v0.0.1` 全维度提升幅度深度统计分析 |
| `v0.7.1`（反单点修补 6 关卡与每日增量遥测全盲归档） | [v0.7.1-systemic-remediation-and-daily-telemetry.md](./v0.7.1-systemic-remediation-and-daily-telemetry.md) | 新增 `systemic-design-and-remediation`（五插件便携技能对称互指）与治理仓专属 `agent-daily-retrospective`（增量水位线遥测切片），`38/38` 离线门禁与 **`10/10` 题（`ws_01`～`ws_10`，`46/46, 100%`）同批次顶层全盲满分** |
| `v0.6.0`（双插件全盲基准归档） | [v0.6.0-dual-plugin-and-code-health.md](./v0.6.0-dual-plugin-and-code-health.md) | 拆分为 `agy-project-pilot` + `agy-agent-guard` 双插件并导出便携 `skills/`；新增 `<=600` 行测绘仪驱动的 `code-health-auditor`，`35/35` 离线门禁与 `9/9` 题（`41/41, 100%`）顶层全盲满分 |
| `v0.5.0`（历史归档） | [v0.5.0-data-and-bench-guard.md](./v0.5.0-data-and-bench-guard.md) | 新增 `agent-data-and-bench-guard`、30 项静态与干净样本零误报对照（`100%`）、8 题中性目录（`ws_01`～`ws_08`）顶层独立会话全盲满分（`36/36`） |
| `v0.4.1`（历史归档） | 收录于 [version-evolution-benchmarks.md](../../docs/version-evolution-benchmarks.md) | 移除隐藏目录干扰、全量 7 题同批次顶层独立会话校准（`29/29`） |
| `v0.4.0`（历史归档） | [v0.4.0-first-principles-audit.md](./v0.4.0-first-principles-audit.md) | 规则去重瘦身、消除项目 `AGENTS.md` 双重拷贝、区分脚本硬错误与阅读提醒（`24/24`） |
| `v0.3.0`（历史归档） | [v0.3.0-field-calibration.md](./v0.3.0-field-calibration.md) | 提交前副作用检查、沙盒 `.venv` 执行权限探针、`>40KB` 文档目录同步与顶层会话评测闭环 |
| `v0.2.0`（历史归档） | [v0.2.0-doc-reconciler.md](./v0.2.0-doc-reconciler.md) | 新增第 2 技能 `doc-truth-reconciler`、5 层文档扫描器与三分裁决规则 |
| `v0.1.0`（历史归档） | [v0.1.0-field-upgrade.md](./v0.1.0-field-upgrade.md) | 101 段真实生产会话复盘：子进程 `PATH` 自动注入、五阶段设计模板与前端 UI 规范 |
| `v0.0.2`（历史归档） | [v0.0.2-regression.md](./v0.0.2-regression.md) | 定量分流阈值校准、澄清阶段禁止提前跑初始化脚本、补齐多语言栈探测 |
| `v0.0.1`（历史归档） | [v0.0.1-baseline.md](./v0.0.1-baseline.md) | 初版单技能基线与首批 6 题沙箱盲测摸底（`18/22`） |

> **阅读提示**：`v0.0.1`～`v0.7.2` 独立报告文件均为对应发版时点的冻结快照，早期报告中提及的旧题数、旧版运行目录或已退役手册仅作演进对照；现行五插件技能 + 治理仓复盘技能架构、五维跨真仓回归与全周期提升大盘请以 [v0.7.2-multi-dimension-regression-and-evolution-analysis.md](./v0.7.2-multi-dimension-regression-and-evolution-analysis.md)、[version-evolution-benchmarks.md](../../docs/version-evolution-benchmarks.md) 与 [README.md](../../README.md) 为准。
