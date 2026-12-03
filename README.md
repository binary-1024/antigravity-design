# Antigravity Design (`agy-project-pilot`)

将 Google Antigravity「指挥中心模式」工程方法论封装为**全局多技能插件包（Plugin + Always-On Rules + Progressive Skills）**，并通过 Git 版本控制实现**草稿隔离**与**提交/发版自动同步**。

---

## 1. 仓库结构

```text
antigravity-design/
├── VERSION                                  # 当前语义化版本号（与 plugin.json 同步）
├── docs/
│   ├── methodology-and-design-rationale.md  # 十四大核心设计点的背景、动机、目标与实测效果方法论档案
│   └── agentic-coding-empirical-report.md   # 194 段真实会话与多仓迭代的常见问题、根因与治理成效实证报告
├── evals/
│   ├── test_plugin_and_scripts.py           # 21 项零 Token 确定性静态规范、多栈探测、沙盒 EPERM 与大文档 TOC 回归测试
│   ├── stage_and_grade.py                   # 7 道独立 Git 沙箱真机盲测（含顶层 ConversationService 运行器）与自动判分器
│   └── reports/                             # 历次发版实测基准与回归报告（v0.0.1 ~ v0.3.0）
├── Google-Antigravity-高效使用实战总结.md     # @GeekCatX 实战手册结构化分析总结
├── plugins/
│   └── agy-project-pilot/                   # 全局插件唯一源码真源（Single Source of Truth）
│       ├── plugin.json                      # 插件清单（含名称、描述、版本号、Logo、推荐提示词）
│       ├── README.md                        # 插件说明（同步后自动附带 Git commit/tag 水印）
│       ├── assets/logo.svg                  # 插件图标
│       ├── rules/AGENTS.md                  # 极简常驻规则（< 2.5KB，每个会话 100% 自动生效）
│       └── skills/
│           ├── agy-project-pilot/           # 主工作流技能：仓库初始化、五阶段设计与二阶副作用门禁、UI 反模板、Swarm 编排
│           │   ├── SKILL.md
│           │   ├── references/              # 5 篇按需手册（全部 ONLY when 严格门禁）
│           │   └── scripts/                 # preflight_check.py（含 .venv EPERM 探针）/ init_agy_project.py
│           └── doc-truth-reconciler/        # 专职姊妹技能：全仓 5 层文档真值对账、三分安全裁决与 >40KB 行号目录对齐
│               ├── SKILL.md
│               └── scripts/                 # doc_truth_scan.py（含 --sync-toc 章节行号地图自动对齐）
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

## 2. 隔离与生效机制（为什么只对 Gemini/Antigravity 项目生效？）

1. **严格生态隔离（Gemini Only）**
   - 同步脚本仅写入 `~/.gemini/config/plugins/agy-project-pilot`。
   - 对所有使用 Google Antigravity（桌面 App、独立 IDE、`agy` CLI）开发的项目**全局自动生效**；绝不写入 `~/.claude`、`~/.cursor`、`~/.codex` 或 `~/.agents`，其他 AI 工具互不干扰。
2. **双层多技能渐进加载（稳准省额度）**
   - **第一层（100% 常驻微内核）**：`rules/AGENTS.md`（`2,484 B <= 2.5 KB`）在每个新会话自动加载，约束比例化投入、禁删测试断言、五步共性根因 + 二阶副作用四问、沙盒 `EPERM` 零重试、大文档 `TOC` 切片读写与文档原地覆写。
   - **第二层（双专职 Skill 按需披露）**：
     - `agy-project-pilot`：负责裸仓初始化、五阶段架构治理、产品级 UI 设计与多 Worker Swarm 编排；
     - `doc-truth-reconciler`：负责里程碑封板、技术路线切换后、接手存量项目或规划下一步前的全仓 5 层文档账实核对与 `> 40 KB` 大文档章节行号索引维护（`--sync-toc`）。日常小改动零额外上下文负担。
3. **草稿安全隔离**
   - 仓库内插件源码放在 `plugins/agy-project-pilot/`（非 `.agents/`），且 `sync-global.sh` 严格从 `git archive HEAD` 提取快照。平时在工作区修改草稿只要未 `commit`，不会污染全局正在运行的其他项目。

---

## 3. 日常迭代与版本升级工作流

### 场景 A：修改完善并发布新版本（推荐）
编辑 `plugins/agy-project-pilot/` 下的规则、手册或脚本并通过 `python3 evals/test_plugin_and_scripts.py` 验证后，运行一键发版脚本：

```bash
./scripts/release.sh 0.3.0 "新增次生副作用必检四问、沙盒 EPERM 探针、>40KB 文档行号索引与顶层评测校准"
```

该命令会自动完成 5 件事：
1. 更新 `VERSION` 为 `0.3.0`；
2. 更新 `plugins/agy-project-pilot/plugin.json` 中的 `"version": "0.3.0"`；
3. 生成规范提交 `chore(release): v0.3.0 - ...`；
4. 创建带注释的 Git 标签 `v0.3.0`；
5. 原子化同步至 `~/.gemini/config/plugins/agy-project-pilot`（下一轮对话即刻生效）。

### 场景 B：普通提交或版本回滚
- **普通提交**：直接执行 `git add ... && git commit -m "..."`，`post-commit` 钩子会自动将最新 `HEAD` 同步到全局。
- **回滚历史版本**：执行 `git checkout v0.2.0`，`post-checkout` 钩子会自动把全局插件回退到 `v0.2.0`；切回 `git checkout main` 即恢复最新。

### 场景 C：新机器克隆初始化
```bash
./scripts/setup-hooks.sh
```
