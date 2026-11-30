# Antigravity Design (`agy-project-pilot`)

将 Google Antigravity「指挥中心模式」工程方法论封装为**全局插件包（Plugin + Always-On Rules + Progressive Skill）**，并通过 Git 版本控制实现**草稿隔离**与**提交/发版自动同步**。

---

## 1. 仓库结构

```text
antigravity-design/
├── VERSION                                  # 当前语义化版本号（与 plugin.json 同步）
├── docs/
│   └── methodology-and-design-rationale.md  # 十大核心设计点的背景、动机、目标与实测效果方法论档案
├── Google-Antigravity-高效使用实战总结.md     # @GeekCatX 实战手册结构化分析总结
├── data/                                    # 原始教程网页归档
├── plugins/
│   └── agy-project-pilot/                   # 全局插件唯一源码真源（Single Source of Truth）
│       ├── plugin.json                      # 插件清单（含名称、描述、版本号、Logo、推荐提示词）
│       ├── README.md                        # 插件说明（同步后自动附带 Git commit/tag 水印）
│       ├── assets/logo.svg                  # 插件图标
│       ├── rules/AGENTS.md                  # 精简常驻规则（~2.1KB，每个会话 100% 自动生效）
│       └── skills/agy-project-pilot/        # 按需加载深度技能包（省上下文额度）
│           ├── SKILL.md
│           ├── references/                  # 5 篇按需手册：五阶段设计与差分QA / 产品级UI设计 / Swarm / 项目记忆 / 额度与CLI
│           └── scripts/                     # preflight_check.py（含子Shell PATH探测）/ init_agy_project.py（含 --with-design-suite）
├── scripts/
│   ├── setup-hooks.sh                       # 启用 .githooks 并立即同步到全局目录
│   ├── sync-global.sh                       # 从 Git HEAD 快照原子化同步至 ~/.gemini/config/plugins/
│   └── release.sh                           # 一键升级版本号、提交、打 vX.Y.Z Tag 并更新全局插件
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
2. **双层自动生效（稳准省额度）**
   - **第一层（100% 常驻）**：`rules/AGENTS.md`（约 1.9 KB）在每个新会话自动加载，约束任务分流、先定验收契约、禁删测试断言、磁盘状态外置与证据化防幻觉。
   - **第二层（按需渐进加载）**：完整 `SKILL.md`、`references/` 深度手册与 `scripts/` 辅助脚本仅在遇到复杂任务时按需读取，日常小改动零额外上下文负担。
3. **草稿安全隔离**
   - 仓库内插件源码放在 `plugins/agy-project-pilot/`（非 `.agents/`），且 `sync-global.sh` 严格从 `git archive HEAD` 提取快照。平时在工作区修改草稿只要未 `commit`，不会污染全局正在运行的其他项目。

---

## 3. 日常迭代与版本升级工作流

### 场景 A：修改完善并发布新版本（推荐）
编辑 `plugins/agy-project-pilot/` 下的规则、手册或脚本后，直接运行一键发版脚本：

```bash
./scripts/release.sh 0.0.2 "补充前端 E2E 验收与数据库迁移规范"
```

该命令会自动完成 5 件事：
1. 更新 `VERSION` 为 `0.0.2`；
2. 更新 `plugins/agy-project-pilot/plugin.json` 中的 `"version": "0.0.2"`；
3. 生成规范提交 `chore(release): v0.0.2 - ...`；
4. 创建带注释的 Git 标签 `v0.0.2`；
5. 原子化同步至 `~/.gemini/config/plugins/agy-project-pilot`（下一轮对话即刻生效）。

### 场景 B：普通提交或版本回滚
- **普通提交**：直接执行 `git add ... && git commit -m "..."`，`post-commit` 钩子会自动将最新 `HEAD` 同步到全局。
- **回滚历史版本**：执行 `git checkout v0.0.1`，`post-checkout` 钩子会自动把全局插件回退到 `v0.0.1`；切回 `git checkout main` 即恢复最新。

### 场景 C：新机器克隆初始化
```bash
./scripts/setup-hooks.sh
```
