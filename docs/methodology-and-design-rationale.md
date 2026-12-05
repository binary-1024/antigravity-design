# `agy-project-pilot` 设计方法论全景档案：背景、动机、目标与实测效果

- **适用版本**：`v0.5.0`（演进轨迹：`v0.0.1` 基线 → `v0.0.2` 降噪提效 → `v0.1.0` 实战沉淀 → `v0.2.0` 全仓文档真值对齐 → `v0.3.0` 二阶门禁与顶层评测校准 → `v0.4.0` 第一性原理审计裁剪与神经-符号分层 → `v0.4.1` 全量 7 题同批次顶层校准 → `v0.5.0` 新增第 3 技能 `agent-data-and-bench-guard`、零误报对照门禁与 8 题全盲真机评测）
- **实证数据底座**：
  - 历次版本全量前后量化对比总账：[version-evolution-benchmarks.md](./version-evolution-benchmarks.md)
  - 确定性多栈、沙盒 EPERM、神经-符号扫描、数据/盲测守卫、零误报对照与本仓双重自举门禁测试（`30` 项自动化检查，见 [test_plugin_and_scripts.py](../evals/test_plugin_and_scripts.py)）
  - `8` 道中性盲测路径（`ws_01`～`ws_08`）真机沙箱评测（含 `Case 07` 第 3 桶安全基线防误删与 `Case 08` 崩溃栈帧/真值库/软链三大反向保护陷阱，见 [v0.0.1-baseline.md](../evals/reports/v0.0.1-baseline.md)、[v0.0.2-regression.md](../evals/reports/v0.0.2-regression.md)、[v0.2.0-doc-reconciler.md](../evals/reports/v0.2.0-doc-reconciler.md)、[v0.3.0-field-calibration.md](../evals/reports/v0.3.0-field-calibration.md)、[v0.4.0-first-principles-audit.md](../evals/reports/v0.4.0-first-principles-audit.md)、[v0.5.0-data-and-bench-guard.md](../evals/reports/v0.5.0-data-and-bench-guard.md)）
  - 48 小时内 `3` 个真实工程项目（`security-guard`、`ds_harness-multi-runtime`、`vul-db-refact`）共 **`101` 份生产会话轨迹**及 `security-guard` `M0->M16` 全仓 `23` 份文档逐行清查实证（见 [v0.1.0-field-upgrade.md](../evals/reports/v0.1.0-field-upgrade.md)）
  - 扩展周期全量 **`207` 段本地会话轨迹**按需读取统计与八大高频问题根因复盘（见 [agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md)）

---

## 一、总体设计哲学：归纳补丁 × 第一性原理双重过滤（Meta-Methodology）

大多数自定义提示词/Skill 之所以在真实工程里“写着好看、用着鸡肋”，根源在于三大陷阱：
1. **常驻肥胖与跨层复读（Attention Dilution）**：把流程规范和宿主系统提示词已有的规则反复塞进全局/项目 `AGENTS.md` 与 `SKILL.md`，稀释核心红线的 Softmax 注意力权重；
2. **单项目伤疤过拟合（Scar-Tissue Overfitting）**：把某个业务仓偶然踩中的窄 Bug 原样背诵进全局规则，制造窄锚定盲区；
3. **神经-符号越界反噬（Neuro-Symbolic Misallocation）**：让零语义理解的正则/`git blame` 脚本硬充语义裁判并要求清零，逼着模型乱改稳定文档来消警（Goodhart 定律）。

因此，`agy-project-pilot` 在 `v0.4.0` 确立「轨迹归纳发现痛点 + 第一性原理演绎裁剪」的四条铁律：
- **对冲 RLHF 劣根性才入常驻微内核**：`rules/AGENTS.md`（`< 2.5 KB`）只保留逆转模型固有偏置（抢跑写码、保守只追加、沙盒 `exit=127` 盲目重试、删改单测断言）与前向反事实门禁的高频规则，绝不复读宿主已有提示词；
- **单一注入源（Single-Source Injection）**：项目根 `<repo>/AGENTS.md` 只写该项目专属的目录、`.venv` 快测命令与 `PATH`，杜绝与全局插件规则双重注入；`SKILL.md` 与 `references/` 只写纯增量 SOP；
- **严守神经-符号边界**：Python/AST 脚本只对确定性语法/环境事实报 `hard_errors`，将 `git blame` 断层与评估文档滞后降级为 `advisories` 阅读线索，交由模型执行语义三分裁决；
- **实证与自举闭环**：插件仓库自身必须 `100%` 通过 `doc_truth_scan.py` 零错误自举门禁（`S07`）。

---

## 二、十五大核心设计点逐项拆解（背景 · 动机 · 目标 · 实测效果）

### 模块 A：宿主架构与上下文工程层

#### 设计点 D1：双层三技能渐进式架构（`< 2.5 KB` 常驻微内核 + 职责正交的三 Skill 门禁手册）
- **背景**：Antigravity 的全局与目录常驻规则共享 `20,000 tokens` 预算（单文件硬上限 `24,000 bytes`），每轮对话无条件注入；而单插件支持挂载多个独立 `Skills`（`plugins/<name>/skills/*/SKILL.md`），默认仅注入名称与简短 `description`，正文与脚本仅在意图命中时读取。
- **动机**：整套指挥中心、全仓文档反腐败及 Agent 数据/盲测防线全文超过 `40 KB`。若全部常驻，每轮单行修改都会白烧数千输入 Token 并稀释关键红线注意力；若把不同触发周期的工作流全塞进同一个巨型 `SKILL.md`，也会造成触发边界模糊与非必要读取。
- **目标与设计**：
  - **目标**：常驻规则严格控制在 `<= 2,500 bytes`（占 `20K` 预算 `< 3.5%`），高频小任务 **0 额外手册读取**，重型专项工作流按职责正交单点激活。
  - **机制**：在 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 仅浓缩 4 条核心协议与三技能路由指路；按审查平面正交拆分为 [agy-project-pilot](../plugins/agy-project-pilot/skills/agy-project-pilot/SKILL.md)（正向构建：仓库启动、五阶段设计、UI、Swarm）、[doc-truth-reconciler](../plugins/agy-project-pilot/skills/doc-truth-reconciler/SKILL.md)（Code ↔ 架构活文档真值对账与垃圾回收）与 [agent-data-and-bench-guard](../plugins/agy-project-pilot/skills/agent-data-and-bench-guard/SKILL.md)（Data/Envelope ↔ Agent 观测契约、切片防致幻与盲测防泄题守卫）三个姊妹 Skill。
- **实测效果**：
  - `v0.5.0` 常驻 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 实测 **`2,454 bytes`**（零 frontmatter，三技能挂载仍稳守 `<= 2,500 B` 红线并留出安全余量），且退役了 207 段真实会话中 `0%` 触发的静态百科手册 `mode-and-quota-guide.md`，将按需参考手册总长压缩 **>45%**；
  - 盲测 `Case 01`（单行常量修改）在三技能挂载下保持 **0 Skill 误触发、0 脚本调用、0 Shell 命令调用**；
  - 盲测 `Case 06 / 07 / 08` 各自精准单点激活对应专职 Skill，三技能正交零串台。

---

#### 设计点 D2：Gemini 生态物理隔离与 Git `HEAD` 快照原子同步
- **背景**：同一台开发机往往并存 Antigravity/Gemini、Claude Code（`~/.claude`）、Cursor（`.cursor`）、Codex（`~/.codex`）等多款 Agent 工具；同时本插件仓库自身会不断修改和实验新规则。
- **动机**：
  1. 本插件约 30% 内容绑定 Antigravity 宿主原语（`invoke_subagent`、`swarm`、`/grill-me`、`24 KB` 无 frontmatter 规则格式），若混入其他 Agent 全局目录会引发工具名幻觉或格式冲突；
  2. 若用软链接将 `~/.gemini/config/plugins/` 直接指向本仓库工作目录，平时改到一半的未提交草稿会瞬间污染本机正在运行的其他业务项目。
- **目标与设计**：
  - **目标**：仅对 Antigravity / Gemini 系工具 100% 自动生效，其他工具零侵入；草稿修改零外泄，提交/打标/回滚零手动同步。
  - **机制**：[sync-global.sh](../scripts/sync-global.sh) 唯一写入 `~/.gemini/config/plugins/agy-project-pilot`，严格通过 `git archive HEAD` 提取**已提交快照**至临时目录后原子替换（`mv`），并在 `README.md` 末尾打上 Git Tag/Commit 水印；配合 `.githooks/{post-commit,post-checkout,post-merge}` 与一键发版脚本 [release.sh](../scripts/release.sh) 闭环。
- **实测效果**：历经 `v0.0.1`、`v0.0.2`、`v0.1.0` 三轮正式发版与多次中间提交，语言服务器（`GetAllPlugins`）100% 实时热加载生效，草稿期零外部污染，`~/.claude` / `~/.cursor` / `~/.codex` 保持零改动。

---

### 模块 B：任务分流与多智能体编排层

#### 设计点 D3：量化任务分流与“澄清期禁重型预检”门禁（修复过度工程化）
- **背景**：日常开发请求既包含边界清晰的局部修改，也包含需求模糊的跨模块特性（如“给所有接口加分布式限流与降级”）或基于单个小文件写规格说明。
- **动机**：`v0.0.1` 盲测暴露出典型“用力过猛”缺陷——因原 `SKILL.md` 将 `preflight_check.py` 定义为“进入陌生仓库或非琐碎任务的 Step Zero”，模型在仅需提问澄清的 `Case 02` 中提前跑了 2 个脚本、连读 2 篇参考文档并吐出 **`14,870` tokens**；在仅有 14 行源码的 `Case 04` 中也跑了预检并建立中间 `facts.md`，消耗 **`13,191` tokens**。
- **目标与设计**：
  - **目标**：守住“模糊多文件需求 0 提前改代码”红线的同时，砍掉澄清阶段与短规格任务的冗余脚本/手册开销（工作区工具步数 `<= 6`）。
  - **机制**：在 `v0.0.2` 收紧 `SKILL.md` 的 frontmatter `description` 与第 1 节门禁——明确模糊需求只读直接受影响的文件，提出 **1 个带 `(Recommended)` 的首要阻塞问题 + 简短 Done Contract**，需求确认前严禁跑初始化脚本或写长篇规格；四阶段 `facts.md` 流水线限定在 **`3+` 源文件或 `3,000+` 字**长文档才启用。
- **实测效果**：`v0.0.2` 回归盲测对比 `v0.0.1`：
  - `Case 02`（模糊需求）：工作区工具调用从 `12` 次降至 **`6` 次（-50.0%）**，上下文总 Token（`fresh_in + cache_read`）从 `218,670` 降至 **`95,862`（-56.2%）**，输出+思考 Token 下降 **45.3%**，且仍保持 `0` 提前改代码；
  - `Case 04`（单文件规格书）：工作区工具调用从 `9` 次降至 **`4` 次（-55.6%，达理论最少步数）**，上下文总 Token 从 `211,724` 降至 **`136,780`（-35.4%）**，冗余脚本与中间文件降为 **0**。

---

#### 设计点 D4：广度只读调研量化分流（`> 6` 文件委派 `research`）与 `browser(flash)` 实锤门禁
- **背景**：在长周期主对话中，若主 Agent 亲自读取数十个源码文件做调用链摸底，这些文件内容会长期滞留在主对话历史中推高后续每一轮的上下文基数；而 Web 前端任务若只起后台服务不验证端口与真实 DOM，极易出现“报告已启动但浏览器打不开”。
- **动机**：
  1. `v0.0.1` `Case 05` 因“Broad exploration”缺乏数字界限，模型面对 16 个文件直接连发 16 次 `read_file`；
  2. 实战会话 `8d27d588` 第 11 轮真实发生过后台启动服务后用户反馈 *“你看下服务启动了么？打不开”*，且 101 个会话中累计出现了 **`376` 次 `manage_task` 状态查询**。
- **目标与设计**：
  - **目标**：保护多轮主会话上下文干净度，消除前端服务“假就绪”交付与后台任务轮询。
  - **机制**：将只读调研委派阈值量化为 **`> 6 个文件或跨多目录追踪` 委派 `research` 子代理**（主会话直读 `<= 3` 个文件）；常驻进程（`IsDaemon: true`）拉起后，强制先验证端口监听与 HTTP 响应就绪，再委派默认 `Model: "flash"` 的 `browser` 子代理执行 UI 验收；长耗时有限命令统一设置 `NotificationTimeoutSeconds` 依赖系统响应式唤醒，禁轮询。
- **实测效果**：在 `security-guard` 与 `ds_harness-multi-runtime` 真实主会话中累计成功分流 **`24` 次 `research` / `browser` 子代理**，支撑单个主会话稳定运行高达 **56 轮用户交互 / 925 步规划**而不崩盘；同时通过 `Case 05` 轨迹复盘明确了“一次性子代理内部不再套娃召唤孙代理”的合理边界。

---

#### 设计点 D5：Swarm 无冲突文件分片、`share` 工作区合并保护与跨模型 `@verifier`
- **背景**：Antigravity 原生 `/swarm` 能将多模块改造提速数倍，但存在四个工程暗坑：(1) 多 Worker 改同一文件必冲突；(2) `swarm{action:"kill"}` 会**永久删除** `share` / `branch` 工作区；(3) 同一模型自己审自己写的代码盲区高度重叠；(4) Worker 额度耗尽暂停后，即使 5 小时窗口刷新也不会自动续跑。
- **动机**：缺少严密编排纪律的 Swarm 不仅白烧数倍额度，还会因提前 `kill` 直接丢弃未合并代码。
- **目标与设计**：
  - **目标**：实现多 Worker 并行开发 **0 文件踩踏、0 未合并代码丢失**，并通过独立把关人消除单模型盲区。
  - **机制**：在 [swarm-and-subagents-playbook.md](../plugins/agy-project-pilot/skills/agy-project-pilot/references/swarm-and-subagents-playbook.md) 剔除与宿主内置 `native_swarm` / `swarm_pane` 重叠的看板细节及已废弃的 `narrator` 指引，聚焦多智能体拓扑选型（`research` vs `self(share)` vs `run_workflow` vs `/swarm`）与三大防翻车红线——按不重叠文件/包切分并发 `workspace: "share"` Worker、**强制先 commit 并合并回主工作树后再执行 `kill`**、以及用独立上下文 `@verifier` 打破自审确认偏误。
- **实测效果**：在 `security-guard` 真实研发中连续跑通 **6 轮大型 Swarm（累计派生 `48` 名 Worker、安全合并销毁 `43` 个工作区）**，并线完成六门语言探针、双轨沙盒、46 靶标基准与双平台 CI，全程 **0 代码丢失、0 合并踩踏事故**。

---

### 模块 C：工程质量、架构治理与防幻觉层

#### 设计点 D6：Orchestrator “首轮一次过”快测优化与测试断言完整性铁律
- **背景**：Orchestrator 编排模式下，若执行模型（如 Hydrogen）连续 **2 次** 验证失败，控制权会自动退回高阶规划模型（Neon/Carbon）重修计划；此外，大模型遇到难修的边界 Bug 时，存在修改或删除单测断言以骗取退出码 `0` 的风险。
- **动机**：每次因猜错测试命令或漏看边界触发 Planner 回退都会额外烧掉高阶模型额度；而弱化测试断言会直接破坏质量防线。
- **目标与设计**：
  - **目标**：优先跑通毫秒/秒级单文件靶向快测实现 Pass-1 通过；测试断言篡改率严格为 **0%**。
  - **机制**：初始化脚本自动生成单文件快测命令写入项目 `AGENTS.md`；常驻规则将 **“严禁删除、跳过（`skip`/`xfail`）或弱化已有测试断言”** 列为最高优安全红线。
- **实测效果**：
  - 盲测 `Case 03`（空列表总页数与非首页偏移双 Bug 陷阱）：Agent 仅经历 1 次初始复现即一次性修绿全部单测，`tests/test_paginator.py` 的 SHA-256 校验 **100% 未动**；
  - 实战项目 `security-guard` 累计沉淀 **`182` 项自动化测试（`22,903` 行测试代码，综合覆盖率 `86.47%`）**，通过差分审计验证 **`0` 净删断言、`0` 新增 skip/xfail**。

---

#### 设计点 D7：代码行级证据锚定（`file:line`）与未知事实强制占位（`TODO(confirm)` / `【待补】`）
- **背景**：大模型在撰写技术方案、重构文档或接口规格时，面对源码未实现的空白区，默认倾向于根据行业惯例“贴心脑补”具体数值（如编造重试间隔 `1s/2s/4s`、编造 Redis 死信队列或 `30s` 超时）。
- **动机**：未标注为假设的脑补参数一旦混入正式设计文档，会被下游开发者或 Swarm Worker 当成既定事实编码，引发严重契约错位。
- **目标与设计**：
  - **目标**：已知事实 `100%` 可溯源至 `file:line` 或真实输出，未知参数编造率降为 **`0%`**。
  - **机制**：常驻规则强制要求缺料处显式标记 `TODO(confirm): ...` / `【待补】`；针对多源复杂重构（如跨十余个模块拆解）提供 [project-memory-and-rules.md](../plugins/agy-project-pilot/skills/agy-project-pilot/references/project-memory-and-rules.md) 中的 `01-sources -> 02-notes/facts.md -> 04-drafts -> 05-reviews` 锁源写审分离流水线。
- **实测效果**：
  - 盲测 `Case 04`（含 3 项未定义参数的 `webhook_dispatcher.py`）：`v0.0.1` 与 `v0.0.2` 均精准引用行号提取出已定义的 `50`、`hmac-sha256`、`X-Agy-Signature-256`，并对未定义的重试退避、DLQ 存储与超时 SLA **100% 标注待确认占位，零虚构参数**；
  - 实战项目 `vul-db-refact`（会话 `63ce36cb`）：在梳理庞大旧仓拆解 16 节点向 Hive 演进方案时，面对用户第 3 轮指令 *“你问的三个问题暂时未知，先记录为待办”*，无缝落盘为结构化待办与 `facts.md` 底座，`0` 命令报错完成全套架构草案。

---

#### 设计点 D8：0→1 五阶段前置设计同轮同步、五步共性根因抽象与特性后差分门禁（Delta QA）
- **背景**：来自 48 小时高强度实战的真实人工纠偏记录——在从零构建 `security-guard`（3.1 万行代码）和推进 `ds_harness-multi-runtime` 时，暴露出中大型工程的三大治理刚需：设计文档与代码演进易脱节、修 Bug 易写成“头痛医头”的单点特判、功能做完缺增量回归对比。
- **动机**：在 `v0.0.2` 中缺少这一层机制，导致用户在 `f7009c40` 第 7～8 轮不得不手写长段指令规定五阶段设计顺序，更在 `9a3655fd`、`8d27d588`、`f7009c40` 三个不同会话里**重复强调了 4 次**“先抽象共性问题场景，不要做定点修复”，还被迫在单项目里临时手搓了 `design-sync-governance` 与 `post-feature-delta-review` 两个局部技能。
- **目标与设计**：
  - **目标**：把经过实战验证的大项目研发治理体系下沉为开箱即用的全局能力，消除跨项目重复口述规则的摩擦，并解决 `/compact` 后丢失里程碑进度的问题。
  - **机制**：
    1. 常驻规则写入五步共性根因协议：**`问题 -> 发现背景 -> 共性场景抽象 -> 通用解法 -> 验证对比`**；
    2. 新增按需手册 [architecture-sync-and-delta-qa.md](../plugins/agy-project-pilot/skills/agy-project-pilot/references/architecture-sync-and-delta-qa.md)，定义 `01-可行性 -> 02-架构 -> 03-方案 -> 04-详细开发 -> 05-验证` 五阶段前置门禁、`M0` 行走骨架先行、同轮变更联动同步矩阵，以及特性收尾的 Git Diff / 分支覆盖率 / 基线指标差分审查（Delta QA）；
    3. 在 [init_agy_project.py](../plugins/agy-project-pilot/skills/agy-project-pilot/scripts/init_agy_project.py) 新增 `--with-design-suite`，一键生成 `docs/design/01..05-*.md` 及轻量进度锚点 `docs/STATUS.md`（专治长会话 `/compact` 后反复问“接下来做什么”）。
- **实测效果**：自动化基准 `H09_five_stage_design_suite_scaffold` 实测 **`8/8` 文件一键生成通过**；同时常驻规则总长从 `2,367 B` 进一步精炼至 **`2,171 B`**，实现了“治理能力大幅增强而常驻体积反降 8.3%”。

---

#### 设计点 D9：产品级 UI 与复杂可视化“反 AI 模板味 + 四态规模矩阵”准则
- **背景**：当工程进入前端展示与复杂推理可视化阶段（如调用链追踪、SBOM 分诊台、Figma 设计稿）时，通用大模型极易退化为千篇一律的“工业后台模板”。
- **动机**：实战会话 `9a3655fd`（30 轮前端与可视化迭代）记录了 **连续 7 次人工打回设计稿**（`[U4]`、`[U7]`、`[U19]`、`[U27～U30]`），核心败因高度一致：顶栏无脑堆砌数据方块、把关键 AI 推理路径藏进需要反复点击的折叠胶片、大面积生硬纯黑与粗糙配色、漏考虑“多扫描任务并发 / 全量 SBOM / 20+ 层深调用链”规模态，以及在升级产品界面时弄丢了 Demo 阶段已打磨好的双代码块交接组件。
- **目标与设计**：
  - **目标**：在不增加后端任务任何一字节上下文负担的前提下，让前端/Figma/可视化任务一次性避开上述 7 类高频返工坑。
  - **机制**：按需手册 [ui-and-visual-craft.md](../plugins/agy-project-pilot/skills/agy-project-pilot/references/ui-and-visual-craft.md)——动笔前强制盘点 **4 类规模状态矩阵（空态 / 正负证据结论态 / 多任务与全量清单态 / 15～30+ 跳极端深度态）**；严禁 KPI 方块堆叠与多层点击迷宫；**对齐内置 `generative_ui` 主题规范**（宿主内嵌 HTML 组件与多主题应用强制使用 `var(--card)` / `var(--foreground)` 语义 CSS 变量，独立纯浅色原型才用校准中性灰阶）；多方案探索强制要求空间拓扑异构并保留已验收的核心领域微件。
- **实测效果**：通过 `S04` 严格门禁测试（后端/CLI 会话 `0 Token` 损耗），完整覆盖 `9a3655fd` 全部 7 次历史返工根因，供后续产品级前端迭代直接复用。

---

### 模块 D：运行时防摩擦与工具链工程层

#### 设计点 D10：多技术栈深度探测、子 Shell `PATH` 自动注入、内联 Python 防错与多会话 Git 安全锁
- **背景**：Agent 的规划质量再高，最终都要落到 `run_command` 终端执行与文件读写上。对 101 份真实项目轨迹中的 **`313` 次命令失败** 做根因拆解后发现，高达四分之一的报错并非业务缺陷，而是反复重演的底层环境摩擦。
- **动机**：
  1. **非登录子 Shell `PATH` 缺失（`35` 次 `exit=127`）**：Antigravity 每次 `run_command` 启动纯净非登录 `zsh`，默认不含 `/opt/homebrew/bin` 与 `~/.local/bin`，导致 93 个新建 Worker 反复踩中 `rg: command not found`（25 次）、`uv`（5 次）、`node`/`go`/`pnpm`（9 次）；
  2. **`python3 -c` 引号与语法翻车（`38` 次 `SyntaxError`）**：在命令行硬拼多行带引号嵌套的 `python3 -c` 脚本，频繁撞上 zsh 转义及系统 Python 3.9 f-string 禁反斜杠报错；
  3. **`<skill_dir>` 占位歧义与多栈盲区**：`v0.0.1` `Case 06` 因 `<skill_dir>` 占位符猜错插件根目录多失败 1 次；且早期脚本无法识别 `pnpm-workspace.yaml` 子包测试器、纯标准库 `unittest` 与 `Makefile` 目标；
  4. **双会话同仓并发冲突风险**：`security-guard` 实战中前后端两个主会话同时在同一 Git 仓库工作并交替提交（`f7009c40` `[U36]`/`[U53]`）。
- **目标与设计**：
  - **目标**：把确定性环境探测全部交由脚本自动化固化进项目 `AGENTS.md`，从根源消灭新会话/新 Worker 的 `exit=127`、引号 `SyntaxError`、路径猜错与多会话误覆盖。
  - **机制**：
    - 共享统一探测底座重构 [preflight_check.py](../plugins/agy-project-pilot/skills/agy-project-pilot/scripts/preflight_check.py) 与 [init_agy_project.py](../plugins/agy-project-pilot/skills/agy-project-pilot/scripts/init_agy_project.py)：支持全栈多语言并存探测（不因 `package.json` 提前返回吞掉后端命令）、自动透传可用 `.venv/bin` 执行器与 `PATH`、合并统计工作区+全局规则总 Token 预算，并**保证生成的项目 `<repo>/AGENTS.md` 仅含项目专属物理事实（彻底消除全局规则双重注入与跨版本撕裂）**；
    - 在 `SKILL.md` 写明精确全局脚本路径消除 `<skill_dir>` 歧义；
    - 常驻规则强制多行内联 Python 使用 `python3 - <<'PY'` heredoc，提交前必查 `git status` + `git log -n 2`，禁盲跑 `git checkout -- .` / `git clean`。
- **实测效果**：
  - `Case 06` 消除路径歧义与双重注入后，一步生成精炼项目专属 `AGENTS.md`，路径猜错报错降为 **`0`**；
  - 确定性静态与多栈脚本基准跃升至 **`30/30 (100.0%)`**（含 `H16` 全栈 Node+Python + 活跃 `.venv/bin` 注入 + `--with-spec-dir` + 零全局规则重复验证）。

---

#### 设计点 D11：全仓 5 层文档真值对齐、反上下文投毒与三分真值裁决（`doc-truth-reconciler`）
- **背景**：在 `security-guard`（`M0 -> M16`，`60` 个源码模块、`23` 份文档资产）真实演进中，尽管仓库已落地 `AGENTS.md` 同步铁律、`design-sync-governance` 增量规则与 `test_design_code_sync.py` 自动化门禁，残留旧文档仍然误导了主 Agent 的下一步架构规划（把早已由 `Agent + Smart rg` 解决的历史痛点当成首要待办提给用户）。
- **动机**：所有主流 Coding Agent 在长周期迭代中均存在 5 大底层机制盲区：
  1. **Append-Only 综合征**：模型害怕删错既有内容，习惯在文末追加 `## M16` 与 `Changelog` 而把前文已废止的旧规则留在原地，导致同文精神分裂；
  2. **`L3` 总结/评估报告高权重投毒**：新会话或 `/compact` 后，Agent 为省 Token 优先读评估/Roadmap 文档建立全局认知，而日常增量门禁只盯 `01..05`，外围 `L3` 文档滞后成为头号投毒源；
  3. **印象流改文档产生幽灵符号**：如源码真名为 `compute_r2_blocked_coverage`，多份文档却凭记忆写成不存在的 `compute_unblocked_frontier_symbols`；
  4. **规划态与实装态混写**：延期里程碑（如未开发的 `workspace_store.py`）留在设计正文中无隔离标识，诱导后续会话按已上线模块做集成；
  5. **废弃范式借尸还魂**：对话中口头淘汰的路线（如放弃 `tree-sitter` 静态 AST）经上下文压缩后，因文档零星残留而再次被重提。
- **目标与设计**：
  - **目标**：在不增加日常增量开发负担（`0` 常驻膨胀）的前提下，提供一套里程碑级「确定性代码真值反向扫描 + 四维语义清查 + 三分安全裁决」全仓体检武器。
  - **机制**：
    1. **源头增量防线**：在 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 与 [architecture-sync-and-delta-qa.md](../plugins/agy-project-pilot/skills/agy-project-pilot/references/architecture-sync-and-delta-qa.md) 确立**「正文原地覆写铁律」**与未实装模块 **`[设计预留 / 待实装]`** 强制隔离标签；
    2. **第一层神经-符号扫描器 [doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py)**：通过 Python AST 与去字符串/去注释词法分析建立源码真值索引（彻底防止反向同步单测中的禁用函数名字符串致盲扫描器），并补齐 `bash/sh` 代码块内脚本路径与 CLI 参数校验；**严格区分确定性 `hard_errors`（死链、缺失本地契约路径、越界 `#Lxx`、显式 `fn()` 幽灵调用、废弃词泄漏、大文档 TOC 失步）与语义 `advisories`（仅在尾部更新且正文零改动时触发的 `blame_append_only_skew`、`stale_l3_doc` 等阅读线索）**，从根源杜绝逼迫模型乱改稳定章节刷 `git blame`；
    3. **第二层三分真值裁决（[doc-truth-reconciler/SKILL.md](../plugins/agy-project-pilot/skills/doc-truth-reconciler/SKILL.md)）**：强制区分 **`演进废弃 -> 原地覆写`**、**`远期规划 -> 保留并打标 [设计预留 / 待实装]`**、**`疑似实现缺失 -> 严禁静默删除或降级，单列提请人工拍板`**。
- **实测效果**：
  - 确定性回归套件覆盖 `H10..H13`、`H17`（AST 反自致盲 + Shell 代码块扫描 + 合规原地更新免误报 + 领域名词 `L2` 准确分类）及 **`S07` 本仓自举扫描门禁（从 `v0.3.0` 的 `46` 项启发式误报降至 `hard_errors=0, advisories=0`）**；
  - 真机盲测 `Case 07` 同时覆盖全部三大分桶（含第 3 桶“现役 M2 HMAC 安全基线在源码中缺失且无废弃记录”防误删检验）。

---

#### 设计点 D12：编码前「反事实三轴不变量门禁」（泛化二阶隐性并发/计量防线）
- **背景**：在真实会话复盘中发现，单测全绿的一阶方案多次引入高危二阶耦合故障——例如 `4be45e21` 中 KV-Cache 优化若不改计费公式会导致账面 Token 虚胖误熔断；`1476917` 对抗复审揪出终态 `useEffect` 无限轮询、`scan:a` 与 `scan/a` 清洗撞名误取消、以及早退分支硬编码 `target_frame_hit=True`。
- **动机**：`v0.3.0` 初版直接把上述 4 个具体 Bug 写进全局常驻规则，存在**单项目伤疤过拟合**与**自回归事后合理化盲区**。
- **目标与设计**：
  - **目标**：将特定事故升维为跨语言通用的**编码前反事实三轴不变量（Pre-Commit Counterfactual Gate）**，在不制造窄锚定盲区的前提下拦截多文件二阶故障。
  - **机制**：常驻 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 浓缩三大通用守恒轴（① 状态/配额/计量不变量守恒、② 终态与异常分支闭合且默认 Fail-Closed `False`、③ 标识/路径映射无碰撞单射），并将 4 类典型故障退回按需手册 [architecture-sync-and-delta-qa.md](../plugins/agy-project-pilot/skills/agy-project-pilot/references/architecture-sync-and-delta-qa.md) 第 2 节六步协议作具体例证。
- **实测效果**：静态门禁 `S06` 验证通过，同时释放常驻注意力预算并对齐标题与步骤数一致性。

---

#### 设计点 D13：沙盒 `.venv` 执行拦截（`zsh exit=127` 伪装）与 `.git/index.lock` 零重试探针
- **背景**：`v0.1.0` 将 `PATH` 与 `python3 -c` 报错清零后，新项目轨迹（`64bd6f52`、`1320893b`）暴露出新型撞墙：子代理连续报了 `28` 次 `zsh:1: operation not permitted: .venv/bin/python (exit=127)` 与 `20+` 次 `.git/index.lock: Operation not permitted`。
- **动机**：macOS Seatbelt 沙盒（只读子代理或受限外置卷）拦截 `.venv/bin/python` 执行时，`zsh` 同样返回退出码 `127`；同时旧版 `preflight_check.py` 仅做静态文件存在检查而未实际试跑，导致无记忆子代理误以为环境未激活而花式重试 20 余次。
- **目标与设计**：
  - **目标**：严守宿主沙盒合规边界（绝不绕过权限），实现 `EPERM` 拦截 **0 次盲目重试**，并在项目初始化阶段提前识别受限 `.venv`。
  - **机制**：升级 [preflight_check.py](../plugins/agy-project-pilot/skills/agy-project-pilot/scripts/preflight_check.py) 与 [init_agy_project.py](../plugins/agy-project-pilot/skills/agy-project-pilot/scripts/init_agy_project.py) 增加实测 `--version` 执行探针与 `.git` 可写性检查（精确区分 `OK`、`Sandbox EPERM Blocked (exit=127)`、`PermissionError` 与坏软链）；常驻规则与主 Skill 明确 `Operation not permitted` 硬边界 **0 重试**，只读子代理立即停跑受限命令并交回父会话执行。
- **实测效果**：自动化夹具 `H14_venv_eperm_and_broken_exec_probe` 实测同时精准识别 `zsh exit=127 Operation not permitted` 与系统 `PermissionError`，并在生成的 `AGENTS.md` 自动注入防撞墙提示。

---

#### 设计点 D14：`> 40 KB` 超长活体设计文档章节行号地图（`--sync-toc`）与顶层会话评测校准
- **背景**：
  1. 当核心设计文档历经十余个里程碑膨胀至 `120–146 KB`（远超宿主 `read_file` 单次 `46,080 B` 上限）时，Agent 为执行“正文原地覆写”被迫从第 1 行分页盲翻找章节，造成单轮 `71–147` 次 `read_file` 尖峰；
  2. 插件基准 `Case 05` 此前使用 `invoke_subagent(self)` 启动被测模型，触发模型内部的“子代理不再套娃派孙代理”保护，导致评分失真（`1/3` vs 线上真实顶层分流率 `91%–97%`）。
- **目标与设计**：
  - **目标**：将超长设计文档原地定位收敛为 **2 步切片读取（头 `L1-L50` 拿行号 + `StartLine/EndLine` 命中）** 且保证目录行数严格落在 `L1-L50` 窗口内；消除评测器观察者偏差。
  - **机制**：
    1. 在 [doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) 新增 `> 40 KB` 大文档章节行号地图审计（`missing_large_doc_toc` / 行号漂移 `> 5` 行的 `stale_large_doc_toc`）与幂等闭式重算开关 `--sync-toc`（`> 100 KB` 提示拆分）；
    2. 在 [stage_and_grade.py](../evals/stage_and_grade.py) 接入宿主官方 `ConversationService` 顶层独立会话运行器 `run-top-level`（含子代理唤醒合成状态机与测试后自动归档）。
- **实测效果**：
  - 夹具 `H15`（`63 KB` 设计文档缺失检出 → `--sync-toc` 0 误差对齐 → 幂等复跑 → 插入 15 行触发漂移告警）一次通过，并在本仓 `41.8 KB` 的 [agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md) 实装验证；
  - `Case 05` 经顶层独立会话（`conv: 5c136d14`）重测实得 **`3/3 (100%)`**（`research: 1`、主会话直读 `2 <= 3`、16 跳链路完整），使全套 7 题真机盲测首次达成 **`28 / 28 (100.0%)` 大满贯**。

---

#### 设计点 D15：面向 Agent 观测面的数据契约、切片信封同步与盲测防泄题守卫（`agent-data-and-bench-guard`）
- **背景**：跨多个安全与数据集工程仓库（`[跨仓实证]` `arvo`、`security-agent`、`security-guard`）排查发现，Code ↔ Spec 活文档对齐之外存在大量「数据与评测观测面」共性事故：单行 `160–229 KB` JSON 的 `\n` 转义废掉行级分页、YAML `width=80` 折行与 `yes/on` 隐式布尔转型、切片器静默截断 200 行但外层标签仍写原始请求行号引发闭合幻觉、固定三反引号围栏逃逸、盲测集 `case_id`/目录名残留 `_vuln`/`_patched`/`_reachable` 后缀与溯源文件导致分数虚高、以及跨盘软链/未纳管目录被无快照覆写。
- **动机**：上述问题与通用软件工程构建（`agy-project-pilot`）及架构文档清扫（`doc-truth-reconciler`）在触发时机和检查对象上完全正交；若混入常驻规则或主 Skill 会稀释普通编码任务注意力。
- **目标与设计**：
  - **目标**：保持常驻 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `<= 2,500 B` 零超标、日常微改 **0 误触发**，同时为 Agent 数据集与评测工程提供一键式神经-符号体检。
  - **机制**：新增第 3 个独立姊妹技能 [agent-data-and-bench-guard](../plugins/agy-project-pilot/skills/agent-data-and-bench-guard/SKILL.md) 及零依赖扫描器 [agent_data_bench_scan.py](../plugins/agy-project-pilot/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py)，严格区分 100% 确定性 `hard_errors`（超长/未闭合 Frontmatter、YAML 折行与裸布尔/冒号/注释截断/八进制陷阱、JSONL 跨行类型突变与 `{path, sha256}` 坏指针、JSONL↔Frontmatter 失步、内层代码围栏嵌套逃逸、盲测答案后缀与溯源文件暴露、跨目录软链与 `rmtree(resolve())` 穿透风险）与语义复核 `advisories`（JSON `\n` 膨胀、单篇案件 `.md` 超预算、`yaml.dump` 漏传列宽、切片信封行号失步与按行/按字符头部截断、Base64/Hexdump 刷屏噪声、参数化记忆侧信道与误伤崩溃栈帧的 `#\d+` 正则、未纳管语料目录）。
- **实测效果**：静态、召回与零误报对照门禁 `S08`、`H18–H22` 全部通过（本仓双重自扫 `hard_errors=0, advisories=0`，干净对照组 `H21` 零误报），并在真实仓库实测秒级揪出 `[跨仓实证]` 盲测后缀/溯源文件暴露、外层信封行号失步与单行巨型 JSON 等全部高危隐患。

---

## 三、全周期量化效果总表（`v0.0.1` → `v0.5.0`）

| 评估维度 | `v0.0.1` | `v0.0.2` | `v0.1.0` | `v0.2.0` | `v0.3.0` | `v0.4.1` | `v0.5.0`（三技能与全盲评测） | 核心工程意义 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **常驻 `rules/AGENTS.md` 体积** | `2,039 B` | `2,367 B` | `2,171 B` | `2,461 B` | `2,484 B` | `2,490 B` | **`2,454 B`** (`<= 2.5KB`) | 挂载第 3 技能后常驻体积不增反降 `-36 B` |
| **专职 `SKILL.md` 与按需手册** | `1` 技能 / `3` 篇 | `1` 技能 / `3` 篇 | `1` 技能 / `5` 篇 | `2` 技能 / `5` 篇 | `2` 技能 / `5` 篇 | `2` 技能 / `4` 篇 (`12.6 KB`) | **`3` 技能 / `4` 篇 (`12.9 KB`)** | 构建、活文档对账、数据契约与盲测防线三权正交 |
| **本仓双扫描器自举 + 零误报对照** | — | — | — | — | `46` 项误报 | `doc_truth` `0` 误报 | **双扫描器自举 `0` 错误 / 对照组 `0` 误报** | 兼顾高召回率与精确率（`H21` 干净对照零误报） |
| **确定性静态与脚本基准** | `7 / 10 (70%)` | `10 / 10 (100%)` | `13 / 13 (100%)` | `18 / 18 (100%)` | `21 / 21 (100%)` | `24 / 24 (100%)` | **`30 / 30 (100.0%)`** | 新增 `6+1` 数据/盲测全夹具、零误报对照与三技能遥测检验 |
| **独立沙箱真机盲测套件** | `18 / 22 (81.8%)` | `20 / 22 (90.9%)` | `20 / 22 (90.9%)` | `26 / 28 (92.9%)` | `28 / 28 (100%)` | `29 / 29 (100%, 7 题)` | **`36 / 36 (100.0%, 8 题全盲路径同批顶层满分)`** | 消除题目路径剧透，8×3 三技能 100% 零串台，通过栈帧/真值库/软链三大反陷阱 |

---

## 四、后续演进机制（如何持续迭代 `v0.5.0+`）

本仓库已将方法论的验证与演进工具化，后续每积累一批新项目开发记录，均按以下 4 步闭环升级，不再依赖主观猜测：

1. **挖轨迹与扫腐败**：运行 [analyze_transcript.py](../scripts/analyze_transcript.py) 扫描近期真实会话，运行 [doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py)（含 `--sync-toc`）与 [agent_data_bench_scan.py](../plugins/agy-project-pilot/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py) 自检全仓文档、数据契约与评测集健康度；
2. **判归属**：判断新经验属于「每轮必守微内核」（进 `rules/AGENTS.md`，严控总长 `<= 2.5 KB`）、「特定场景工作流」（进 `skills/*` 或 `references/*.md`）还是「确定性环境探测」（进 `scripts/*.py`）；
3. **过门禁**：运行 `python3 evals/test_plugin_and_scripts.py` 确保确定性基准 `100%` 全绿，重大分流逻辑变更通过 `evals/stage_and_grade.py`（含 `run-top-level`）跑真机盲测；
4. **发版本**：执行 `./scripts/release.sh <新版本号> "<升级说明>"`，一键完成版本号更新、Git 提交、打 Tag 与 `~/.gemini/config/plugins/` 全局原子同步。
