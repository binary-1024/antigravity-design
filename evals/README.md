# `agy-project-pilot` Evaluation Suite (`evals/`)

用于定量评估每次版本迭代（`v0.0.1` -> `v0.5.0`）的四大核心指标：三技能按需路由准确率（零误触发/零串台）、静态扫描器缺陷检出率与零误报率、代码与测试安全红线，以及会话 Token 开销。

## 1. 快速运行命令

```bash
# A. 30 项离线确定性检查：插件规范、多栈/.venv 探测、双扫描器检出率+干净样本零误报对照及本仓自检（< 3 秒）
python3 evals/test_plugin_and_scripts.py

# B. 生成 8 个中性盲测命名沙箱工作区（evals/_runs/ws_01..ws_08，防题目路径剧透；运行台账独立存于 evals/.run_ledgers/）
python3 evals/stage_and_grade.py stage

# C. 通过宿主官方 ConversationService 以真实顶层会话执行单题或全量 8 题盲测（自动校验全局插件已同步）
python3 evals/stage_and_grade.py run-top-level --case case-08-data-and-bench-guard
python3 evals/stage_and_grade.py run-top-level --all

# D. 对独立会话运行结果做自动化判分（默认读取 evals/.run_ledgers/ 运行台账 + transcript 轨迹断言）
python3 evals/stage_and_grade.py grade

# E. 分析任意真实项目会话的 Token、三技能激活路径、`python3 -c` 违规与沙盒 `EPERM` 重试遥测
python3 scripts/analyze_transcript.py --latest 5
```

## 2. 评测矩阵结构

- **[test_plugin_and_scripts.py](./test_plugin_and_scripts.py)**：`30` 项离线确定性检查（`S01–S08` 静态架构、三技能双向触发门禁、宿主内置 Skill 协同与本仓 `doc_truth_scan` / `agent_data_bench_scan` 双扫描器零报错自检；`H01–H20` 多栈全量探测、`.venv/bin` 路径注入与 `EPERM` 探针、AST 忽略测试字符串防漏报、`>40KB` 目录行号漂移、以及数据契约/嵌套围栏冲突/切片行号失步/盲测泄题/软链安全全量测试夹具；`H21` 合规代码与 4 反引号嵌套零误报对照组；`H22` 三技能轨迹遥测与 `EPERM` 审计测试）。
- **[stage_and_grade.py](./stage_and_grade.py)**：`8` 道中性盲测路径（`ws_01`～`ws_08`）试金石任务（`Case 01–05` 强制三技能零串台误触发；`Case 06` 裸仓体检与 `<=2.5KB` 零重复 `AGENTS.md` 生成；`Case 07` 全仓文档三分对账含第 3 桶“现役安全基线缺失不误删”检验；`Case 08` 数据契约、切片行号同步与盲测治理综合实测，含 `#368 0x...` 崩溃栈帧保留、`oracles/` 真值库零篡改与运行目录软链安全解绑 3 项防误伤保护检查）。
- **[reports/README.md](./reports/README.md)** & **[version-evolution-benchmarks.md](../docs/version-evolution-benchmarks.md)**：历次发版实测归档（[v0.0.1](./reports/v0.0.1-baseline.md) ~ [v0.4.0](./reports/v0.4.0-first-principles-audit.md)、收录于总账的 `v0.4.1`，以及最新 [v0.5.0 演进与全盲评测报告](./reports/v0.5.0-data-and-bench-guard.md)）。
