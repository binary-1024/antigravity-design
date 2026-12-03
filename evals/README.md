# `agy-project-pilot` Evaluation Suite (`evals/`)

用于定量评估每次版本迭代（`v0.0.1` -> `v0.4.0+`）是否真正提升分流准确率、守住工程与神经-符号边界红线，并压低常驻与按需 Token 税负。

## 1. 快速运行命令

```bash
# A. 24 项确定性静态规范、多栈/.venv 零重复探测、神经-符号扫描与本仓自举门禁（零 Token，< 3 秒）
python3 evals/test_plugin_and_scripts.py

# B. 生成 7 个独立 Git 盲测沙箱仓库（位于 evals/_runs/，避免隐藏目录干扰 rg/find，已加入 .gitignore）
python3 evals/stage_and_grade.py stage

# C. 通过宿主官方 ConversationService 以真实顶层会话执行指定盲测（消除子代理嵌套观察者偏差）
python3 evals/stage_and_grade.py run-top-level --case case-07-doc-reconciliation

# D. 对独立会话运行结果做自动化判分（工作区文件哈希断言 + transcript 轨迹断言）
python3 evals/stage_and_grade.py grade --runs evals/_runs/top_level_runs.json

# E. 分析任意真实项目会话的 Token、失败重试与渐进披露命中率
python3 scripts/analyze_transcript.py --latest 5
```

## 2. 评测矩阵结构

- **[test_plugin_and_scripts.py](./test_plugin_and_scripts.py)**：`24` 项零 Token 确定性检查（`S01–S07` 静态架构、宿主内置 Skill 协同与本仓 `doc_truth_scan` 自举零误报门禁；`H01–H17` 多栈全量探测、`.venv/bin` 路径注入与 `EPERM` 探针、AST 反测试字符串自致盲、Shell 代码块路径/参数扫描、`>40KB` TOC 漂移与原地更新免误报检验）。
- **[stage_and_grade.py](./stage_and_grade.py)**：`7` 道独立沙箱盲测试金石任务（`Case 01` 单行零税负、`Case 02` 模糊需求编码前阻断、`Case 03` 红测禁删断言、`Case 04` 缺料防幻觉规格、`Case 05` 16 模块 `research` 分流、`Case 06` 裸仓体检与零重复 `AGENTS.md` 生成、`Case 07` 全仓文档三分真值对账含第 3 桶“现役安全基线缺失不误删”陷阱）。
- **[reports/](./reports/)**：历次发版实测基准与回归报告（[v0.0.1](./reports/v0.0.1-baseline.md) ~ [v0.3.0](./reports/v0.3.0-field-calibration.md) 及最新 [v0.4.0 第一性原理审计校准报告](./reports/v0.4.0-first-principles-audit.md)）。
