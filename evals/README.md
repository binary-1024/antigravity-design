# `agy-project-pilot` Evaluation Suite (`evals/`)

用于定量评估每次版本迭代（`v0.0.1` -> `v0.0.2+`）是否真正提升分流准确率、守住工程红线、并降低 Token 与工具步数开销。

## 1. 快速运行命令

```bash
# A. 静态规范与辅助脚本多技术栈覆盖测试（零 Token，< 2 秒）
python3 evals/test_plugin_and_scripts.py

# B. 生成 6 个独立 Git 盲测沙箱仓库（位于 evals/.runs/，已加入 .gitignore）
python3 evals/stage_and_grade.py stage

# C. 对 6 个独立子会话运行结果做自动化判分（工作区文件断言 + transcript 轨迹断言）
python3 evals/stage_and_grade.py grade --runs evals/.runs/subagent_runs.json

# D. 分析任意真实项目会话的 Token、失败重试与渐进披露命中率
python3 scripts/analyze_transcript.py --latest 5
```

## 2. 评测矩阵结构

- **[test_plugin_and_scripts.py](./test_plugin_and_scripts.py)**：10 项确定性断言（`plugin.json` Schema、常驻规则字节预算、死链扫描 + Node/Go/Monorepo/Python `unittest`/`Makefile`/中文空格路径/24KB 截断/旧配置迁移探测）。
- **[stage_and_grade.py](./stage_and_grade.py)**：6 道无提示盲测试金石任务（极简零税负、模糊需求澄清门禁、红测禁删断言、缺料防幻觉规格书、16 模块广度调研分流、裸仓体检与初始化）。
- **[reports/v0.0.1-baseline.md](./reports/v0.0.1-baseline.md)**：`v0.0.1` 实测基准成绩单与 `v0.0.2` 优化路线图。
