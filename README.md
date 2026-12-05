# Antigravity Design (`agy-project-pilot`)

基于大模型与 Agent **第一性原理**（注意力零和预算、自回归前向阻断、反 RLHF 劣根性对冲、POMDP 信念防投毒、神经-符号正交分工与宿主单一注入源）打造的 Google Antigravity 全局多技能插件包，通过 Git `HEAD` 快照实现**草稿隔离**与**提交/发版原子同步**。

---

## 1. 仓库结构

```text
antigravity-design/
├── VERSION                                  # 当前语义化版本号（与 plugin.json 同步）
├── docs/
│   ├── methodology-and-design-rationale.md  # 十五大设计点与第一性原理收敛方法论全景档案
│   ├── version-evolution-benchmarks.md      # v0.0.1 -> v0.5.0 历次迭代前后效果全量量化对比总账
│   └── agentic-coding-empirical-report.md   # 194 段跨仓真实会话根因剖析与治理实证报告
├── evals/
│   ├── README.md                            # 评测套件运行指南
│   ├── test_plugin_and_scripts.py           # 30 项零 Token 确定性静态、多栈、零误报对照、数据/盲测守卫与本仓自举回归测试
│   ├── stage_and_grade.py                   # 8 道盲测命名（ws_01..ws_08）真机沙箱评测（含顶层运行器与双向反陷阱判分）
│   └── reports/                             # 历次发版实测基准与回归报告（v0.0.1 ~ v0.5.0）
├── Google-Antigravity-高效使用实战总结.md     # @GeekCatX 实战手册结构化分析总结
├── plugins/
│   └── agy-project-pilot/                   # 全局插件唯一源码真源（Single Source of Truth）
│       ├── plugin.json                      # 插件清单（名称、描述、版本号、Logo、推荐提示词）
│       ├── README.md                        # 插件说明（同步后自动附带 Git commit/tag 水印）
│       ├── assets/logo.svg                  # 插件图标
│       ├── rules/AGENTS.md                  # 极简常驻微内核（< 2.5KB，去宿主冗余与单项目伤疤过拟合）
│       └── skills/
│           ├── agy-project-pilot/           # 主工作流技能：零重复项目初始化、五阶段设计与反事实门禁、UI 语义主题、并行切分
│           │   ├── SKILL.md                 # 纯增量 SOP 入口（不复述常驻规则）
│           │   ├── references/              # 4 篇高信噪比按需手册（剔除零触发静态百科与宿主内置 Skill 冲突项）
│           │   └── scripts/                 # preflight_check.py / init_agy_project.py（全栈多语言 + .venv 透传 + 零双重注入）
│           ├── doc-truth-reconciler/        # 专职姊妹技能：全仓 5 层文档神经-符号对账、三分真值裁决与 >40KB 行号索引对齐
│           │   ├── SKILL.md
│           │   └── scripts/                 # doc_truth_scan.py（区分确定性 hard_errors 与语义 advisories，AST 反测试自致盲）
│           └── agent-data-and-bench-guard/  # 专职姊妹技能：Agent 案件/证据契约、切片防致幻信封、盲测防泄题与软链防毁守卫
│               ├── SKILL.md
│               └── scripts/                 # agent_data_bench_scan.py（零依赖 6+1 定律扫描：hard_errors vs advisories）
├── scripts/
│   ├── setup-hooks.sh                       # 启用 .githooks 并立即同步到全局目录
│   ├── sync-global.sh                       # 从 Git HEAD 快照原子化同步至 ~/.gemini/config/plugins/
│   ├── release.sh                           # 一键升级版本号、提交、打 vX.Y.Z Tag 并更新全局插件
│   └── analyze_transcript.py                # 会话 transcript.jsonl 客观遥测分析器
└── .githooks/
    ├── post-commit                          # git commit 后自动同步最新已提交快照到全局
    ├── post-checkout                        # git checkout 切换分支/历史版本 Tag 时自动同步
    └── post-merge                           # git pull / merge 后自动同步
```

---

## 2. 隔离与生效机制

1. **严格生态隔离（Gemini Only）**
   - 同步脚本仅写入 `~/.gemini/config/plugins/agy-project-pilot`。
   - 对所有使用 Google Antigravity（桌面 App、IDE、`agy` CLI）开发的项目**全局自动生效**；绝不写入 `~/.claude`、`~/.cursor`、`~/.codex` 或 `~/.agents`。
2. **第一性原理分层与单一注入源（稳准省额度）**
   - **第一层（100% 常驻微内核）**：`rules/AGENTS.md`（`2,454 B <= 2.5 KB`，零 frontmatter）仅保留对冲模型固有偏置的高频门禁（微改零多余编译折腾、模糊需求编码前阻断、禁删测试断言、编码前反事实三轴自检、沙盒 `EPERM` 零重试、大文档 `L1-L50` 行号切片与正文原地覆写），绝不复读宿主系统提示词。
   - **第二层（三专职 Skill 纯增量披露）**：
     - `agy-project-pilot`：生成**仅含项目专属物理事实**的根 `AGENTS.md`（消除全局规则双重注入），并按需挂载五阶段架构治理、兼容内置 `generative_ui` 深浅色语义变量的 UI 手册、并行分片准则与长文档 `facts.md` 锁源流水线；
     - `doc-truth-reconciler`：由 `doc_truth_scan.py` 基于 AST 与代码块分析输出确定性 `hard_errors` 与阅读导航 `advisories`（不逼模型乱改稳定章节刷 `git blame`），再由模型执行「已废弃原地覆写 / 待实装打标 / 疑似代码缺失提请拍板」三分裁决；
     - `agent-data-and-bench-guard`：面向 Agent 观测面、案件契约文档与盲测基准集，由 `agent_data_bench_scan.py` 零依赖拦截 Frontmatter 超预算与 YAML 布尔陷阱、JSONL↔Frontmatter 失步、代码/日志静默截断与信封行号失步、反引号围栏逃逸、盲测答案后缀/溯源文件泄题及跨盘软链误删风险。
3. **草稿安全隔离**
   - `sync-global.sh` 严格从 `git archive HEAD` 提取快照；未提交草稿不会污染本机正在运行的其他项目。

---

## 3. 日常迭代与版本升级工作流

### 场景 A：修改完善并发布新版本（推荐）
编辑仓库文件后直接运行一键发版脚本（自动执行 `evals/test_plugin_and_scripts.py` 全量门禁、原子提交全仓变更、打 Tag 并同步全局插件）：

```bash
./scripts/release.sh 0.5.0 "新增面向 Agent 的数据契约与盲测防泄题技能、零误报对照测试与 8 题全盲真机评测"
```

### 场景 B：普通提交或版本回滚
- **普通提交**：直接执行 `git add ... && git commit -m "..."`，`post-commit` 钩子自动将最新 `HEAD` 同步到全局。
- **回滚历史版本**：执行 `git checkout v0.3.0`，`post-checkout` 钩子自动把全局插件回退到 `v0.3.0`；切回 `git checkout main` 即恢复最新。

### 场景 C：新机器克隆初始化
```bash
./scripts/setup-hooks.sh
```
