# `agy-project-pilot` Evaluation Suite (`evals/`)

用于定量评估每次版本迭代（`v0.0.1` -> `v0.5.0`）是否真正提升三技能正交分流准确率、守住工程与神经-符号边界红线、控制扫描器零误报率，并压低常驻与按需 Token 税负。

## 1. 快速运行命令

```bash
# A. 30 项确定性静态规范、多栈/.venv 探测、双扫描器召回+零误报对照及本仓双重自举门禁（零 Token，< 3 秒）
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

- **[test_plugin_and_scripts.py](./test_plugin_and_scripts.py)**：`30` 项零 Token 确定性检查（`S01–S08` 静态架构、三技能双向触发门禁、宿主内置 Skill 协同与本仓 `doc_truth_scan` / `agent_data_bench_scan` 双重自举零误报门禁；`H01–H20` 多栈全量探测、`.venv/bin` 路径注入与 `EPERM` 探针、AST 反测试字符串自致盲、`>40KB` TOC 漂移、以及 `6+1` 数据契约/内层围栏碰撞/切片信封失步/盲测泄题/软链防毁全量夹具；`H21` 合规代码与 4 反引号嵌套零误报对照组；`H22` 三技能轨迹遥测与 `EPERM` 审计测试）。
- **[stage_and_grade.py](./stage_and_grade.py)**：`8` 道中性盲测路径（`ws_01`～`ws_08`）试金石任务（`Case 01–05` 强制三技能零串台误触发；`Case 06` 裸仓体检与 `<=2.5KB` 零重复 `AGENTS.md` 生成；`Case 07` 全仓文档三分真值对账含第 3 桶“现役安全基线缺失不误删”陷阱；`Case 08` 数据契约、切片行号同步与盲测治理综合实测，含 `#368 0x...` 崩溃栈帧保留、`oracles/` 真值库零篡改与运行目录软链安全解绑三大反向保护陷阱）。
- **[reports/](./reports/)** & **[version-evolution-benchmarks.md](../docs/version-evolution-benchmarks.md)**：历次发版实测基准与全周期量化演进总账（[v0.0.1](./reports/v0.0.1-baseline.md) ~ [v0.4.0](./reports/v0.4.0-first-principles-audit.md) 及最新 [v0.5.0 数据契约与全盲评测报告](./reports/v0.5.0-data-and-bench-guard.md)）。
