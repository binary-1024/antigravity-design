# Antigravity Design (`agy-project-pilot`)

面向 Google Antigravity 的全局多技能工程插件包：以「**< 2.5 KB 常驻核心规则 + 三大按需专职技能 + 零依赖 AST/Git 静态扫描脚本**」控制每轮上下文开销，拦截需求不清抢跑写码与删改测试断言，自动核对代码与设计文档的账实偏差，并守护 Agent 数据契约与盲测评测集纯净度；通过 Git `HEAD` 快照实现**草稿隔离**与**提交/发版原子同步**。

---

## 1. 仓库结构

```text
antigravity-design/
├── .gitignore                               # 沙箱运行目录与本地临时台账忽略规则
├── VERSION                                  # 当前语义化版本号（与 plugin.json 严格一致）
├── docs/
│   ├── methodology-and-design-rationale.md  # 十五大工程设计点、演进动机与收敛方法论档案
│   ├── version-evolution-benchmarks.md      # v0.0.1 -> v0.5.0 历次版本全量量化对比总账
│   ├── agentic-coding-empirical-report.md   # 194 段跨仓真实会话根因剖析与治理实证报告（历史基线）
│   └── archive/
│       └── antigravity-community-guide-notes.md # 早期外部社区实战文章读书笔记归档
├── evals/
│   ├── README.md                            # 评测套件运行指南
│   ├── test_plugin_and_scripts.py           # 30 项离线确定性测试（插件规范、多栈探测、双扫描器召回/零误报对照与本仓自检）
│   ├── stage_and_grade.py                   # 8 道中性盲测目录（ws_01..ws_08）顶层会话运行器与防误伤判分器
│   └── reports/                             # 历次发版实测基准与回归报告归档（v0.0.1 ~ v0.5.0）
│       ├── README.md                        # 版本评测报告归档导航索引
│       └── v0.5.0-data-and-bench-guard.md   # 最新 v0.5.0 三技能与全盲 8 题实测报告
├── plugins/
│   └── agy-project-pilot/                   # 全局插件唯一源码真源（Single Source of Truth）
│       ├── plugin.json                      # 插件清单（名称、描述、版本号、Logo、3 条推荐提示词）
│       ├── README.md                        # 插件说明（同步后自动附带 Git commit/tag 水印）
│       ├── assets/logo.svg                  # 插件图标
│       ├── rules/AGENTS.md                  # 极简常驻核心规则（<= 2.5KB，不重复宿主提示词、不塞单项目特例）
│       └── skills/
│           ├── agy-project-pilot/           # 主工作流技能：项目专属 AGENTS.md 初始化、五阶段设计、UI 规范与并行拆分
│           │   ├── SKILL.md                 # 按需工作流入口（仅放常驻规则之外的增量步骤）
│           │   ├── references/              # 4 篇按需专项手册（架构同步、UI 视觉、并行编排、事实锁定规格书）
│           │   └── scripts/                 # preflight_check.py / init_agy_project.py（全栈多语言 + .venv 透传 + 零双重拷贝）
│           ├── doc-truth-reconciler/        # 文档对账技能：全仓 5 层文档静态扫描、账实三分裁决与 >40KB 目录行号同步
│           │   ├── SKILL.md
│           │   └── scripts/                 # doc_truth_scan.py（区分确定性错误 hard_errors 与人工复核提示 advisories）
│           └── agent-data-and-bench-guard/  # 数据与盲测守卫技能：数据契约校验、代码/日志截断同步、盲测防泄题与软链保护
│               ├── SKILL.md
│               └── scripts/                 # agent_data_bench_scan.py（零依赖静态扫描：区分确定性错误与复核提示）
├── scripts/
│   ├── setup-hooks.sh                       # 启用 .githooks 并立即同步到全局目录
│   ├── sync-global.sh                       # 从 Git HEAD 快照原子化同步至 ~/.gemini/config/plugins/
│   ├── release.sh                           # 一键测试门禁校验、升级版本号、提交打 Tag 并更新全局插件
│   └── analyze_transcript.py                # 会话 transcript(_full).jsonl 遥测分析器
└── .githooks/
    ├── post-commit                          # git commit 后自动同步最新已提交快照到全局
    ├── post-checkout                        # git checkout 切换分支/历史版本 Tag 时自动同步
    └── post-merge                           # git pull / merge 后自动同步
```

- **核心文档导航**：[设计方法论全景档案](./docs/methodology-and-design-rationale.md) · [版本演进量化总账 (`v0.0.1`→`v0.5.0`)](./docs/version-evolution-benchmarks.md) · [评测套件指南](./evals/README.md) · [最新 `v0.5.0` 测评报告](./evals/reports/v0.5.0-data-and-bench-guard.md)

---

## 2. 隔离与分层生效机制

1. **严格生态隔离（Gemini Only）**
   - 同步脚本仅写入 `~/.gemini/config/plugins/agy-project-pilot`。
   - 对所有使用 Google Antigravity（桌面 App、IDE、`agy` CLI）开发的项目**全局自动生效**；绝不写入 `~/.claude`、`~/.cursor`、`~/.codex` 或 `~/.agents`。
2. **常驻与按需双层加载（省 Token、防规则重复拷贝）**
   - **第一层（常驻核心规则）**：[rules/AGENTS.md](./plugins/agy-project-pilot/rules/AGENTS.md)（`<= 2.5 KB`，无 frontmatter）仅保留高频硬约束：小改动免多余命令、模糊需求先澄清后写代码、严禁删改测试断言、提交前副作用三项自检、沙盒 `EPERM` 零盲目重试、大文档按 `L1-L50` 目录切片读取与正文原地更新，不重复宿主自带提示词。
   - **第二层（三大专职 Skill 按需加载）**：
     - [agy-project-pilot](./plugins/agy-project-pilot/skills/agy-project-pilot/SKILL.md)：生成**仅含当前仓库物理事实**的根 `AGENTS.md`（消除全局规则双重拷贝），按需挂载五阶段架构治理、兼容内置 `generative_ui` 语义变量的 UI 手册、并行拆分准则与长规格书 `facts.md` 锁源流程；
     - [doc-truth-reconciler](./plugins/agy-project-pilot/skills/doc-truth-reconciler/SKILL.md)：由 `doc_truth_scan.py` 基于 AST 与代码块扫描区分确定性错误 `hard_errors` 与阅读提醒 `advisories`（不逼模型乱改稳定章节刷 `git blame`），再由模型按「已废弃原地覆写 / 待实装打标 / 疑似代码缺失提请拍板」三分处理；
     - [agent-data-and-bench-guard](./plugins/agy-project-pilot/skills/agent-data-and-bench-guard/SKILL.md)：面向 Agent 数据集、切片工具与盲测评测集，由 `agent_data_bench_scan.py` 零依赖拦截 Frontmatter 超长与 YAML 未加引号陷阱、JSONL↔Frontmatter 不一致、代码/日志无标记截断与外层行号失步、内层代码围栏逃逸、盲测答案后缀/溯源文件暴露及跨目录软链误删风险。
3. **草稿安全隔离**
   - `sync-global.sh` 严格从 `git archive HEAD` 提取已提交快照；未提交草稿不会污染本机正在运行的其他项目。

---

## 3. 日常迭代与版本升级工作流

### 场景 A：修改完善并发布新版本（推荐）
编辑仓库文件后直接运行一键发版脚本（自动执行 `evals/test_plugin_and_scripts.py` 全量门禁、原子提交全仓变更、打 Tag 并同步全局插件）：

```bash
./scripts/release.sh 0.5.1 "简要描述本次版本升级内容"
```

### 场景 B：普通提交或版本回滚
- **普通提交**：直接执行 `git add ... && git commit -m "..."`，`post-commit` 钩子自动将最新 `HEAD` 同步到全局。
- **回滚历史版本**：执行 `git checkout v0.4.1`，`post-checkout` 钩子自动把全局插件回退到对应版本；切回 `git checkout main` 即恢复最新。

### 场景 C：新机器克隆初始化
```bash
./scripts/setup-hooks.sh
```
