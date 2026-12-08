# Antigravity Design (`agy-project-pilot` + `agy-agent-guard`)

单仓双领域工程技能套件，同时提供 **Google Antigravity 原生双插件（`plugins/`）** 与 **跨 Agent 标准独立技能包（`skills/`，兼容 `~/.agents/skills/` 与 `npx skills`）** 两种产物形态：
- **领域一 · 通用软件工程底座（`plugins/agy-project-pilot`）**：含 `<= 2.5 KB` 通用开发常驻规则，以及 **建仓与研发设计（`repo-bootstrap-and-design`）**、**面向一类问题的系统性方案与根因修复设计（`systemic-design-and-remediation`）**、**项目代码与单测质量评估（`code-health-auditor`）**、**全仓文档账实核对（`doc-truth-reconciler`）** 四个按需激活的通用核心技能；
- **领域二 · Agent 垂直工程护栏（`plugins/agy-agent-guard`）**：`0` 字节常驻负担，提供 **面向 Agent 的数据契约、切片截断标注与盲测防泄题守卫（`agent-data-and-bench-guard`）**，供后续 Agent 专项能力独立演进。

---

## 1. 仓库结构

```text
antigravity-design/
├── .gitignore                               # 沙箱运行目录、虚拟环境、本地评测台账与每日遥测日报忽略规则
├── .agents/
│   └── skills.json                          # 本仓工作区级技能挂载清单（仅在本仓及绑定本仓的定时任务生效，业务仓零常驻）
├── CHANGELOG.md                             # 全版本发布记录与升级指南（v0.0.1 -> v0.7.2）
├── VERSION                                  # 当前语义化版本号（与双插件 plugin.json 严格一致）
├── docs/
│   ├── methodology-and-design-rationale.md  # 十六大工程设计点、演进动机与收敛方法论档案
│   ├── code-health-methodology.md           # 代码健康度评估职责分工与度量方法论（结构测绘 × 原生工具链 × 成对语义审计）
│   ├── theory-and-terminology-guide.md      # 全仓算法不变量、度量公式、理论底座与工程术语全解手册
│   ├── version-evolution-benchmarks.md      # 历次版本全量量化对比总账
│   ├── agentic-coding-empirical-report.md   # 194 段跨仓真实会话根因剖析与治理实证报告（历史基线）
│   └── archive/
│       └── antigravity-community-guide-notes.md # 早期外部社区实战文章读书笔记归档
├── evals/
│   ├── README.md                            # 评测套件运行指南
│   ├── test_plugin_and_scripts.py           # 39 项离线确定性测试（双插件规范、便携包同步校验、五技能对称门禁、三大扫描器、每日遥测失败关闭与本仓自检）
│   ├── cross_repo_regression.py             # 跨真仓（本仓 + 外部业务大仓）+ 全机遥测五大历史维度常态化只读回归套件
│   ├── stage_and_grade.py                   # 10 道中性盲测目录（ws_01..ws_10）顶层会话运行器与判分器
│   ├── baselines/
│   │   └── cross_repo_regression_reference.json # 跨真仓多维度回归提交锚定基线快照
│   └── reports/                             # 历次发版实测基准与回归报告归档
│       ├── README.md                        # 版本评测报告归档导航索引（v0.0.1 -> v0.7.2）
│       ├── v0.7.2-multi-dimension-regression-and-evolution-analysis.md # v0.7.2 全维度评测跑分与早期基线提升幅度深度对比分析报告
│       ├── v0.7.1-systemic-remediation-and-daily-telemetry.md # v0.7.1 五插件技能 + 每日遥测 10 题（46/46）同批次全盲评测报告
│       └── v0.6.0-dual-plugin-and-code-health.md # v0.6.0 双插件与代码健康度 9 题全盲真机评测报告
├── ops/
│   └── skills/
│       └── agent-daily-retrospective/       # 【治理仓专属工作区技能】每日/按需跨项目 Agent 增量遥测聚合、坏味道切片与自进化诊断（daily_agent_telemetry.py）
├── plugins/                                 # 【产物 1 · 唯一维护主源】Antigravity 原生双插件（sync-global.sh 仅部署此处）
│   ├── agy-project-pilot/                   # 领域一：通用软件工程底座插件
│   │   ├── plugin.json                      # 插件清单（精选 3 条高频入口推荐提示词，适配宿主 UI 展示上限）
│   │   ├── README.md
│   │   ├── assets/logo.svg
│   │   ├── rules/AGENTS.md                  # 极简常驻核心规则（<= 2.5KB，含反单点修补源头微门禁且去除具体子技能点名耦合）
│   │   └── skills/
│   │       ├── repo-bootstrap-and-design/   # 建仓与设计向导：环境探针、精简 AGENTS.md 生成、五阶段设计、UI、Swarm 与长方案
│   │       ├── systemic-design-and-remediation/ # 系统性方法论/1->N方案/根因修复设计：6 道硬关卡、同源对称清扫与反打地鼠手册
│   │       ├── code-health-auditor/         # 代码健康评估：<=600 行拓扑与演化热点测绘仪 + 原生工具链 + 成对语义深读（code_health_scan.py）
│   │       └── doc-truth-reconciler/        # 文档账实核对：AST/Git 5 层文档扫描、三分裁决与 >40KB 目录同步（doc_truth_scan.py）
│   └── agy-agent-guard/                     # 领域二：Agent 垂直工程套件插件（0 常驻规则，按需触发）
│       ├── plugin.json
│       ├── README.md
│       ├── assets/logo.svg
│       └── skills/
│           └── agent-data-and-bench-guard/  # 数据与盲测守卫：JSONL/YAML 契约、切片行号同步、盲测防泄题与软链保护（agent_data_bench_scan.py）
├── skills/                                  # 【产物 2 · 自动构建导出】跨 Agent 通用便携技能包（兼容 ~/.agents/skills/，本机不主动部署）
│   ├── README.md                            # 外部 Agent（Claude Code / Codex / Cursor / Gemini CLI）按需安装说明
│   ├── repo-bootstrap-and-design/
│   ├── systemic-design-and-remediation/
│   ├── code-health-auditor/
│   ├── doc-truth-reconciler/
│   └── agent-data-and-bench-guard/
├── scripts/
│   ├── build-portable-skills.py             # 从 plugins/* 自动生成并校验顶层便携 skills/*（杜绝双份手工维护）
│   ├── setup-hooks.sh                       # 启用 .githooks 并立即同步双插件到本机 Antigravity 全局目录
│   ├── sync-global.sh                       # 从 Git HEAD 快照原子同步双插件至 ~/.gemini/config/plugins/
│   ├── release.sh                           # 一键重算便携包、跑全量确定性门禁测试、同步双插件版本号、提交打 Tag 并更新全局
│   └── analyze_transcript.py                # 会话 transcript(_full).jsonl 五技能与 EPERM 遥测分析器
└── .githooks/
    ├── post-commit                          # git commit 后自动同步最新已提交快照到 ~/.gemini/config/plugins/
    ├── post-checkout                        # git checkout 切换分支/历史版本 Tag 时自动同步
    └── post-merge                           # git pull / merge 后自动同步
```

- **核心文档导航**：[版本发布日志 (CHANGELOG)](./CHANGELOG.md) · [设计方法论全景档案](./docs/methodology-and-design-rationale.md) · [代码评估度量方法论](./docs/code-health-methodology.md) · [算法公式与术语全解手册](./docs/theory-and-terminology-guide.md) · [版本演进量化总账](./docs/version-evolution-benchmarks.md) · [评测套件指南](./evals/README.md) · [跨 Agent 便携技能包说明](./skills/README.md)

---

## 2. 双领域分层与双产物隔离机制

1. **本机严格生态隔离（Antigravity 原生部署，零重复挂载）**
   - [sync-global.sh](./scripts/sync-global.sh) 仅将 `plugins/agy-project-pilot` 与 `plugins/agy-agent-guard` 从已提交的 `git archive HEAD` 快照写入 `~/.gemini/config/plugins/`；
   - **绝不触碰**本机的 `~/.agents/skills/`、`~/.claude`、`~/.cursor` 或 `~/.codex`；顶层 `skills/` 目录（不带前导点）也不会被 Antigravity 工作区扫描重复挂载。
2. **外部跨 Agent 自由取用（唯一事实源自动导出）**
   - 日常只在 `plugins/` 下维护唯一一份源码；运行 `python3 scripts/build-portable-skills.py` 自动导出顶层 [skills/](./skills/README.md) 并将脚本调用路径改写为通用的 `~/.agents/skills/<skill>/scripts/...`；
   - 其他 Agent 用户可直接通过 `npx skills add binary-1024/antigravity-design -g`（全套）或 `npx skills add binary-1024/antigravity-design@code-health-auditor -g`（单技能），以及手动复制到 `~/.agents/skills/` 按需启用。
3. **常驻底线 + 五大插件技能与治理仓复盘技能按需激活**
   - **常驻底线（`<= 2.5 KB`）**：[rules/AGENTS.md](./plugins/agy-project-pilot/rules/AGENTS.md) 仅保留日常高频纪律（小改动免多余命令、模糊需求先确认、反单点修补源头契约微门禁与同源对称清扫、严禁删改断言、提交前副作用三查、沙盒 `EPERM` 零盲目重试、文档原位更新与按需加载总原则）；
   - **通用软件工程四技能（`agy-project-pilot`）**：
     - [repo-bootstrap-and-design](./plugins/agy-project-pilot/skills/repo-bootstrap-and-design/SKILL.md)：多栈环境探针、精简项目 `AGENTS.md` 生成、五阶段设计、前端 UI、Swarm 分工与长方案防编造；
     - [systemic-design-and-remediation](./plugins/agy-project-pilot/skills/systemic-design-and-remediation/SKILL.md)：面向方法论设计、`1 -> N` 方案设计与 Bug/评测 Badcase 根因修复的 **6 道硬关卡**（改动定级与等价类升维防过度工程、源头不变量归位禁消费端补丁、同源兄弟与对称逆路径必查台账、二元确定性与反魔法阈值悬崖、分支熵减与二阶副作用核查、三维等价类验证矩阵）及六大伪装单点补丁反模式红队自检；
     - [code-health-auditor](./plugins/agy-project-pilot/skills/code-health-auditor/SKILL.md)：由 `<= 600` 行轻量风险测绘仪 `code_health_scan.py` 秒级测绘**依赖拓扑与爆炸半径**（模块被依赖数 `Ca` / 依赖数 `Ce`、Tarjan 最短依赖环、跨层反向引用）、**演化复杂度热点**（`90 天 Git 修改频次 × 嵌套认知复杂度` 折叠榜单与隐式共改文件对）、**运行时可靠性红线**（可变默认参数/类共享状态、异常吞没、鉴权守卫异常返回 `True` 默认放行、异步循环同步阻塞）与**测试结对含金量**（`Prod ↔ Test` 直接结对卡、零断言空壳单测、恒真假断言、过度 Mock），联动宿主原生工具链并强制精读双通道高危必读队列；
     - [doc-truth-reconciler](./plugins/agy-project-pilot/skills/doc-truth-reconciler/SKILL.md)：由 `doc_truth_scan.py` 基于 AST 与 Git 历史核对全仓文档死路径、幽灵符号与过期条款，按三分规则安全更新；
   - **Agent 垂直工程护栏（`agy-agent-guard`）**：
     - [agent-data-and-bench-guard](./plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md)：由 `agent_data_bench_scan.py` 守护双层案件数据契约、切片行号与省略标记同步、动态反引号围栏、盲测防泄题与软链接安全；
   - **治理仓工作区专属复盘技能（`.agents/skills.json` -> `ops/skills/`，业务仓 `0` 常驻负担）**：
     - [agent-daily-retrospective](./ops/skills/agent-daily-retrospective/SKILL.md)：配合北京时间 `02:00` 定时任务或手动触发，由 `daily_agent_telemetry.py` 基于增量水位线扫描跨项目 `transcript(_full).jsonl` 轨迹（父子 Subagent 归树、`/compact` 摘要去噪、四类高摩擦坏味道切片与当日 Git `fix:` 脉搏），在当前运行工作区的 `reports/daily/<YYYY-MM-DD>.md` 输出诊断与规则自进化处方。

---

## 3. 日常迭代与发版工作流

```bash
# 1. 修改 plugins/ 后同步刷新跨 Agent 便携包并运行全量 39 项确定性门禁 + 跨真仓五维回归测试
python3 scripts/build-portable-skills.py
python3 evals/test_plugin_and_scripts.py
python3 evals/cross_repo_regression.py

# 2. 一键发版（自动更新双插件版本、重算便携 skills/、跑满离线门禁与跨仓回归测试、原子提交打 Tag 并同步本机全局双插件）
./scripts/release.sh 0.7.2 "固化跨真仓五维常态化回归套件、遥测沙盒权限失败关闭守卫与万级符号扫描 21x 提速"

# 3. 普通提交后手动或通过 .githooks 自动同步本机全局双插件
./scripts/sync-global.sh
```
