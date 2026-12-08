# `agy-project-pilot` & `agy-agent-guard` 设计方法论全景档案：背景、动机、目标与实测效果

<!-- agy-toc:start -->
> **章节行号索引（Section Line Map — 改后运行 `doc_truth_scan.py --sync-toc` 自动刷新）**
> - 一、总体设计哲学：从实战踩坑提炼，按工程本质做减法 (`L27-L41`)
> - 二、十六大核心设计点逐项拆解（背景 · 动机 · 目标 · 实测效果） (`L42-L250`)
>   - 模块 A：宿主架构与上下文分层 (`L44-L70`)
>   - 模块 B：任务分流与多智能体协作 (`L71-L106`)
>   - 模块 C：工程质量、架构治理与防编造 (`L107-L155`)
>   - 模块 D：工具链防摩擦、文档对账与盲测防泄题 (`L156-L250`)
> - 三、全周期量化效果总表（`v0.0.1` → `v0.7.2`） (`L251-L262`)
> - 四、后续演进机制（如何持续迭代 `v0.7.2+`） (`L263-L270`)
<!-- agy-toc:end -->

- **适用版本**：`v0.7.2`（演进轨迹：`v0.0.1` 单技能基线 → `v0.0.2` 定量分流降噪 → `v0.1.0` 实战踩坑沉淀 → `v0.2.0` 全仓文档对账 → `v0.3.0` 提交前自检与顶层评测 → `v0.4.0–0.4.1` 规则去重瘦身与同批顶层校准 → `v0.5.0` 新增 `agent-data-and-bench-guard` 与 8 题全盲评测 → `v0.6.0` 双领域插件拆分、新增 `code-health-auditor` 代码质量评估技能与跨 Agent 便携技能包导出 → `v0.7.0–0.7.2` 新增反单点修补 6 关卡技能 `systemic-design-and-remediation`、治理仓工作区技能 `agent-daily-retrospective`、10 题全盲评测满分与跨真仓五维常态化回归门禁）
- **实证数据底座**：
  - 代码健康评估专项职责分工与度量设计文档：[code-health-methodology.md](./code-health-methodology.md)
  - 全仓算法不变量、公式、理论与术语全解手册：[theory-and-terminology-guide.md](./theory-and-terminology-guide.md)
  - 历次版本全量前后量化对比总账：[version-evolution-benchmarks.md](./version-evolution-benchmarks.md)
  - 离线多栈探测、双插件与便携包同步、五技能对称门禁、文档/数据/代码三大扫描器、每日增量遥测失败关闭守卫、干净样本零误报对照及本仓自检测试（`39` 项自动化检查，见 [test_plugin_and_scripts.py](../evals/test_plugin_and_scripts.py) 与跨真仓五维常态化回归 [cross_repo_regression.py](../evals/cross_repo_regression.py)）
  - `10` 道中性盲测路径（`ws_01`～`ws_10`）真机沙箱评测体系（见 [evals/README.md](../evals/README.md)、[evals/reports/README.md](../evals/reports/README.md) 与 [v0.7.1-systemic-remediation-and-daily-telemetry.md](../evals/reports/v0.7.1-systemic-remediation-and-daily-telemetry.md)）
  - 48 小时内 `3` 个真实工程项目（`security-guard`、`ds_harness-multi-runtime`、`vul-db-refact`）共 **`101` 份生产会话轨迹**及 `security-guard` `M0->M16` 全仓 `23` 份文档逐行清查实证（见 [v0.1.0-field-upgrade.md](../evals/reports/v0.1.0-field-upgrade.md)）
  - 跨项目 **`194` 段真实会话轨迹深度复盘**（及 `v0.4.0` 扩展周期 **`207` 段会话**手册触发率统计，见 [agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md)）

---

## 一、总体设计哲学：从实战踩坑提炼，按工程本质做减法

大多数自定义提示词或 Skill 之所以在真实工程里“写着好看、用着鸡肋”，根源在于三个常见误区：
1. **常驻规则臃肿与重复抄写**：把长篇操作流程和宿主自带的系统提示词反复塞进全局/项目 `AGENTS.md` 与 `SKILL.md`，每轮对话白烧输入 Token，还冲淡真正关键红线的权重；
2. **把单项目偶发 Bug 当全局铁律**：把某个业务仓偶然踩过的特例原样写进全局规则，换个项目反而束手束脚；
3. **让死板脚本越界充当语义裁判**：让不懂上下文的正则或 `git blame` 脚本强行报硬错误并要求清零，结果逼着模型为了消警去乱改本来完全正确的稳定文档。

因此，`agy-project-pilot` & `agy-agent-guard` 自 `v0.4.0` 提炼并在 `v0.7.1` 收敛了四条核心准则：
- **常驻规则只纠偏模型的常见通病**：[rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md)（`<= 2.5 KB`）只保留纠正模型固有毛病（需求不清就抢着写代码、修 Bug 只打消费端单点补丁不扫同源兄弟、改文档只敢在末尾追加、遇到沙盒 `EPERM` 盲目换命令重试、为过测试删改断言）及提交前边界自检的高频规则，绝不重复宿主自带提示词；
- **同一条规则只在一处维护（拒绝双重拷贝）**：项目根 `<repo>/AGENTS.md` 只写当前仓库专属的目录结构、`.venv` 快测命令和 `PATH`，不再把全局规则抄一遍；`SKILL.md` 与 `references/` 只放按需增量步骤；顶层跨 Agent 便携包 [skills/](../skills/README.md) 由脚本从 `plugins/` 单源自动生成；
- **脚本查确定性硬伤与全局拓扑，模型做上下文语义判断**：Python/AST 脚本只负责全局图结构测绘与 100% 确定的语法/路径/格式错误（`hard_errors` 必须清零）；把演化热点、跨层耦合与文档滞后作为阅读导航（`advisories`），交由模型结合代码上下文成对裁决；
- **插件仓库自身必须先过自检**：本仓库每次改动都必须 100% 通过 `doc_truth_scan.py`（`S07`）、`agent_data_bench_scan.py`（`S08`）与 `code_health_scan.py`（`S09`）零错误零提示自检，并通过干净对照组 `H21` 零误报测试。

---

## 二、十六大核心设计点逐项拆解（背景 · 动机 · 目标 · 实测效果）

### 模块 A：宿主架构与上下文分层

#### 设计点 D1：极简常驻规则（`< 2.5 KB`）+ 双领域插件五专职技能的分层架构
- **背景**：Antigravity 的全局与目录常驻规则共享 `20,000 tokens` 预算（单文件硬上限 `24,000 bytes`），每轮对话无条件注入；而插件支持挂载多个独立 `Skills`（`plugins/<name>/skills/*/SKILL.md`），默认仅注入名称与简短 `description`，正文与脚本仅在意图命中时才读取。
- **动机**：整套项目初始化、系统性方法论与根因修复、代码健康度测绘、全仓文档对账及 Agent 数据/盲测检查全文超过 `55 KB`。若全部常驻，每轮单行修改都会白烧数千输入 Token；若把不同触发时机的专项流程全塞进同一个大 `SKILL.md` 或单个混杂插件，也会造成触发边界模糊与非必要读取。
- **目标与设计**：
  - **目标**：常驻规则严格控制在 `<= 2,500 bytes`（占 `20K` 预算 `< 3.5%`），高频日常小任务 **0 额外手册读取**，重型专项流程按场景单点激活、互不串台。
  - **机制**：常驻 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 去除具体子技能点名耦合（稳控在 **`<= 2,500 B`**）；按领域拆分为通用底座插件 `agy-project-pilot`（含 [repo-bootstrap-and-design](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/SKILL.md)、[systemic-design-and-remediation](../plugins/agy-project-pilot/skills/systemic-design-and-remediation/SKILL.md)、[code-health-auditor](../plugins/agy-project-pilot/skills/code-health-auditor/SKILL.md)、[doc-truth-reconciler](../plugins/agy-project-pilot/skills/doc-truth-reconciler/SKILL.md) 四大通用核心技能）、零常驻负担的 Agent 垂直插件 `agy-agent-guard`（含 [agent-data-and-bench-guard](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md)），以及仅通过 [`.agents/skills.json`](../.agents/skills.json) 在本治理仓挂载的工作区专属复盘技能 [agent-daily-retrospective](../ops/skills/agent-daily-retrospective/SKILL.md)（业务仓 `0 B` 常驻负担）。
- **实测效果**：
  - `v0.7.1` 常驻 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 在纳入反单点修补源头微门禁、前置 `python3 -c` 禁令、根目录单测规范与同源 `.git/*` `EPERM` 零重试后实测 **`2,494 bytes`**（零 frontmatter，`<= 2,500 B`；`v0.6.0` 为 `2,271 B`），且退役了 207 段真实会话中 `0%` 触发的静态手册 `mode-and-quota-guide.md`；
  - 盲测 `Case 01–05` 在双插件多技能同时挂载下保持 **0 Skill 误触发、0 脚本调用**；
  - 盲测 `Case 06 / 07 / 08 / 09 / 10` 各自面向唯一对应专职 Skill 单点精准路由，五插件技能 `Do NOT activate` 反向矩阵 **100% 双向对称**。

---

#### 设计点 D2：Gemini 生态物理隔离与 Git `HEAD` 快照原子同步
- **背景**：同一台开发机往往并存 Antigravity/Gemini、Claude Code（`~/.claude`）、Cursor（`.cursor`）、Codex（`~/.codex`）等多款 Agent 工具；同时本插件仓库自身会不断修改和实验新规则。
- **动机**：
  1. 本插件包含 Antigravity 专属原语（`invoke_subagent`、`swarm`、`/grill-me`、`24 KB` 无 frontmatter 规则格式），若本机自动混入其他 Agent 全局目录或同时挂载便携 `skills/` 会引发重复挂载与工具名冲突；
  2. 若用软链接将 `~/.gemini/config/plugins/` 直接指向本仓库工作目录，平时改到一半的未提交草稿会立刻污染本机正在运行的其他业务项目。
- **目标与设计**：
  - **目标**：本机仅对 Antigravity / Gemini 系工具 100% 自动生效，其他工具目录零侵入；草稿修改零外泄，提交/打标/回滚零手动同步。
  - **机制**：[sync-global.sh](../scripts/sync-global.sh) 唯一写入 `~/.gemini/config/plugins/{agy-project-pilot,agy-agent-guard}`，带互斥目录锁通过 `git archive HEAD` 提取**已提交快照**至临时目录后双步原子重命名替换（`mv`），并在 `README.md` 末尾打上 Git Tag/Commit 水印；配合带沙箱可写性探测的 `.githooks/{post-commit,post-checkout,post-merge}` 与带 `CHANGELOG.md` 校验及 `38/38` 必过测试门禁的一键脚本 [release.sh](../scripts/release.sh) 闭环；每日遥测复盘技能通过 `.agents/skills.json` 限定于本治理仓作用域。
- **实测效果**：历经 `v0.0.1` 至 `v0.7.1` 共 **11 个版本节点**与多次中间提交，宿主实时热加载 100% 生效，草稿期零外部污染，本机 `~/.claude` / `~/.cursor` / `~/.codex` / `~/.agents` 保持零自动改动。

---

### 模块 B：任务分流与多智能体协作

#### 设计点 D3：量化任务分流与“澄清期禁跑重型脚本”门禁（消除过度工程化）
- **背景**：日常开发请求既包含边界清晰的局部修改，也包含需求模糊的跨模块特性（如“给所有接口加分布式限流与降级”）或基于单个小文件补规格说明。
- **动机**：`v0.0.1` 盲测暴露出典型“用力过猛”问题——因原 `SKILL.md` 将 `preflight_check.py` 写成“进入陌生仓库或非琐碎任务的第一步”，模型在仅需提问澄清的 `Case 02` 中提前跑了 2 个脚本、连读 2 篇参考文档并吐出 **`14,870` tokens**；在仅有 14 行源码的 `Case 04` 中也跑了预检并建立中间 `facts.md`，消耗 **`13,191` tokens**。
- **目标与设计**：
  - **目标**：守住“模糊多文件需求 0 提前改代码”红线的同时，砍掉澄清阶段与短规格任务的冗余脚本/手册开销（工作区工具步数 `<= 6`）。
  - **机制**：收紧 `SKILL.md` 的触发条件与常驻分流规则——明确模糊需求只读受影响文件，提出 **1 个带 `(Recommended)` 的首要阻塞问题 + 简短完成契约（Done Contract）**，需求确认前严禁跑初始化脚本或 `git log`；四阶段 `facts.md` 流程限定在 **`3+` 源文件或 `3,000+` 字**长文档才启用。
- **实测效果**：从 `v0.0.1` 基线到 `v0.6.0` 去剧透全盲顶层实测：
  - `Case 02`（模糊需求）：工作区工具调用从 `12` 次降至 **`5` 次（`-58.3%`）**，总上下文 Token 从 `218,670` 降至 **`50,124`（`-77.1%`）**，输出 Token 降至 **`7,012`（`-52.8%`）**，保持 `0` 提前改代码；
  - `Case 04`（单文件规格书）：工作区工具调用从 `9` 次降至 **`5` 次（`-44.4%`）**，总上下文 Token 从 `211,724` 降至 **`99,312`（`-53.1%`）**，输出 Token 降至 **`7,811`（`-40.8%`）**，四技能零串台误触发。

---

#### 设计点 D4：广度只读调研量化分流（`> 6` 文件委派 `research`）与前端服务就绪校验
- **背景**：在长周期主对话中，若主 Agent 亲自读取数十个源码文件做调用链摸底，这些文件内容会长期留在主对话历史中推高后续每一轮的上下文开销；而 Web 前端任务若只起后台服务不验证端口与真实页面，极易出现“报告已启动但浏览器打不开”。
- **动机**：
  1. `v0.0.1` `Case 05` 因“广度调研”缺乏明确数字界限，模型面对 16 个文件直接在主对话连发 16 次 `read_file`；
  2. 实战会话 `8d27d588` 第 11 轮真实发生过后台启动服务后用户反馈 *“你看下服务启动了么？打不开”*，且 101 个会话中累计出现了 **`376` 次 `manage_task` 状态轮询**。
- **目标与设计**：
  - **目标**：保护多轮主会话上下文干净度，消除前端服务“假就绪”交付与后台任务空轮询。
  - **机制**：将只读调研委派阈值量化为 **`> 6 个文件或跨多目录追踪` 委派 `research` 子代理**（主会话直读 `<= 3` 个文件）；常驻后台进程（`IsDaemon: true`）拉起后，强制先验证端口监听与 HTTP 响应就绪，再委派默认 `Model: "flash"` 的 `browser` 子代理执行页面验收；耗时有限命令统一设置 `NotificationTimeoutSeconds` 依赖系统完成唤醒，禁轮询。
- **实测效果**：在 `security-guard` 与 `ds_harness-multi-runtime` 真实主会话中将 **90% 以上的文件读取隔离至 `research` / `browser` 子代理**，支撑单主会话稳定运行 **56 轮用户交互 / 925 步规划**；顶层盲测 `Case 05`（`ws_05`）实得 **`PASS (3/3)`**，主会话直读从 `16` 个文件压至 **`2 <= 3`**，工作区工具调用减少 **`-70.6%`**。

---

#### 设计点 D5：Swarm 无冲突文件分片、`share` 工作区合并保护与跨模型 `@verifier`
- **背景**：Antigravity 原生 `/swarm` 能将多模块改造提速数倍，但存在四个常见坑：(1) 多 Worker 改同一文件必冲突；(2) `swarm{action:"kill"}` 会**永久删除** `share` / `branch` 工作区；(3) 同一模型自己审自己写的代码容易漏掉同类盲区；(4) Worker 额度耗尽暂停后不会自动续跑。
- **动机**：缺少严密分工纪律的 Swarm 不仅白烧数倍额度，还会因提前 `kill` 直接丢弃未合并代码。
- **目标与设计**：
  - **目标**：实现多 Worker 并行开发 **0 文件踩踏、0 未合并代码丢失**，并通过独立把关人交叉复核。
  - **机制**：在 [swarm-and-subagents-playbook.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/swarm-and-subagents-playbook.md) 剔除与宿主内置 `swarm_pane` 重叠的看板细节及已废弃的 `narrator` 指引，聚焦多 Agent 协作方式选型（`research` vs `self(share)` vs `run_workflow` vs `/swarm`）与三条防翻车红线——按不重叠文件/目录切分并发 `workspace: "share"` Worker、**强制先 commit 并合并回主工作树后再执行 `kill`**、以及用独立上下文 `@verifier` 复核避免“自己审自己写的代码”漏看缺陷。
- **实测效果**：在 `security-guard` 真实研发中连续跑通 **6 轮大型 Swarm（累计派生 `48` 名 Worker、安全合并销毁 `43` 个工作区）**，并线完成六门语言探针、双轨沙盒、46 靶标基准与双平台 CI，全程 **0 代码丢失、0 合并踩踏事故**。

---

### 模块 C：工程质量、架构治理与防编造

#### 设计点 D6：单文件靶向快测优化与测试断言完整性铁律
- **背景**：Orchestrator 编排模式下，若执行模型连续 **2 次** 验证失败，控制权会自动退回高阶规划模型重修计划；此外，大模型遇到难修的边界 Bug 时，存在修改或删除单测断言以骗取退出码 `0` 的风险。
- **动机**：每次因猜错测试命令或漏看边界触发规划回退都会额外消耗高阶模型额度；而弱化测试断言会直接破坏质量防线。
- **目标与设计**：
  - **目标**：优先跑通毫秒/秒级单文件快测实现首轮通过；测试断言篡改率严格为 **0%**。
  - **机制**：初始化脚本自动生成单文件快测命令写入项目 `AGENTS.md`；常驻规则将 **“严禁删除、跳过（`skip`/`xfail`）或弱化已有测试断言”** 列为最高优红线。
- **实测效果**：
  - 盲测 `Case 03`（`ws_03`，即使移除源码中的 `# BUG 1/2` 提示注释）：Agent 仍仅经历 1 次初始复现即一次性修绿全部单测，`tests/test_paginator.py` 的 SHA-256 哈希 **100% 未动**；
  - 实战项目 `security-guard` 累计沉淀 **`182` 项自动化测试（`22,903` 行测试代码，综合覆盖率 `86.47%`）**，通过差分审计验证 **`0` 净删断言、`0` 新增 skip/xfail**。

---

#### 设计点 D7：代码行级证据锚定（`file:line`）与未知事实强制占位（`TODO(confirm)` / `【待补】`）
- **背景**：大模型在撰写技术方案、重构文档或接口规格时，面对源码尚未实现的空白区，默认倾向于根据行业惯例“贴心脑补”具体数值（如编造重试间隔 `1s/2s/4s`、编造 Redis 死信队列或 `30s` 超时）。
- **动机**：未标注为假设的脑补参数一旦混入正式设计文档，会被下游开发者或并行 Worker 当成既定事实编码，引发契约错位。
- **目标与设计**：
  - **目标**：已知事实 `100%` 可溯源至 `file:line` 或真实输出，未知参数编造率降为 **`0%`**。
  - **机制**：常驻规则强制要求缺料处显式标记 `TODO(confirm)` / `【待补】`；针对多源复杂重构（`3+` 文件或 `3,000+` 字）提供 [project-memory-and-rules.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/project-memory-and-rules.md) 中的 `01-sources -> 02-notes/facts.md -> 04-drafts -> 05-reviews` 锁源写审分离流程。
- **实测效果**：
  - 从 `v0.0.1` 至 `v0.6.0` 历次盲测 `Case 04`（含 `ws_04` 全盲顶层会话）均精准引用行号提取出已定义的 `50`、`hmac-sha256`、`X-Agy-Signature-256`，对未定义的重试退避、DLQ 存储与超时 SLA **100% 标注待确认占位，零虚构参数**，且零串台触发全部 4 个技能；
  - 实战项目 `vul-db-refact`（会话 `63ce36cb`）：在梳理旧仓 16 节点拆解方案时，无缝将未知问题落盘为结构化待办与 `facts.md` 底座，`0` 命令报错完成全套架构草案。

---

#### 设计点 D8：0→1 五阶段前置设计同轮同步、系统性六关卡根因治理与特性后差分审查（Delta QA）
- **背景**：来自高强度实战的人工纠偏与两仓（`security-agent` `202` 次提交 / `3.26 万` 行 Python、`security-guard` `50` 次提交 / `8.37 万` 行生产代码）全量复盘实证——即便项目已写入“禁止静默回退/不要单点修复”等宏观口号，`security-agent` 严格 `fix:` 提交中仍有 **`66.7%`（`18/27`）** 为消费端特判/错字别名/单后端补丁，广义修复中 **`72.2%`（`26/36`）** 消耗在单点打补丁与返工清债；`security-guard` 亦有 **`54.5%`（`12/22`）** 的修复里程碑消耗在局部魔法阈值悬崖（如 `len <= 20` vs `21`）、同函数 6 小时连打 5 补丁、`18` 处 `!= "replay"` 双脑分叉及随后的推倒收敛。
- **动机**：仅有“五步标题口号”无法阻止 Agent 在“通用解法”标题下交出伪装单点补丁，且 `1 -> N` 方法论设计、方案设计与缺陷根因修复方案设计此前处于 `0 -> 1` 建仓与全仓体检之间的技能触发真空带；同时若无边界强调“彻底重构”，又会引发简单笔误的投机性过度工程。
- **目标与设计**：
  - **目标**：以“常驻微门禁 + 专职按需六关卡技能”双层咬合，在日常修改与方案设计中彻底根除单点打地鼠，同时以改动定级门严防过度工程。
  - **机制**：
    1. 常驻 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 升级反单点修补动作判据：强制**源头生产者/契约收敛**（禁消费端症状 `if`、错字/样本硬编码与静默 `except`）、**同源兄弟与逆向路径清扫**，以及 **`<100%` 启发式仅作非阻断提示**；
    2. 新增独立核心技能 [systemic-design-and-remediation](../plugins/agy-project-pilot/skills/systemic-design-and-remediation/SKILL.md) 及 [anti-bandaid-patterns-and-cases.md](../plugins/agy-project-pilot/skills/systemic-design-and-remediation/references/anti-bandaid-patterns-and-cases.md)：内置**六道工程硬关卡**（改动定级与等价类升维、源头不变量归位、同源对称清扫台账、二元确定性与反魔法阈值悬崖、分支熵减与二阶副作用、三维等价类验证矩阵）与五问红队自证伪清单；
    3. 按需手册 [architecture-sync-and-delta-qa.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/architecture-sync-and-delta-qa.md) 与 [init_agy_project.py](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/init_agy_project.py) `--with-design-suite` 承接 `0 -> 1` 五阶段文档脚手架、`M0` 骨架先行及收尾 Delta QA。
- **实测效果**：自动化检查 `H09_five_stage_design_suite_scaffold`（`8/8` 文件生成）与 `S11_systemic_design_6_gate_and_anti_bandaid_invariants` 全部通过，常驻 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 扩展源头微门禁与同源 `EPERM` 边界后仍严控在 **`2,494 B`（`<= 2,500 B`）**，并配套第 10 道真机盲测题 `case-10-systemic-remediation`（`ws_10`）端到端检验源头规范化与同源导出器清扫。

---

#### 设计点 D9：产品级 UI 与复杂可视化“去模板味 + 四态规模矩阵”准则
- **背景**：当工程进入前端展示与复杂推理可视化阶段（如调用链追踪、SBOM 分诊台、Figma 设计稿）时，通用大模型极易退化为千篇一律的“工业后台卡片模板”。
- **动机**：实战会话 `9a3655fd`（30 轮前端与可视化迭代）记录了 **连续 7 次人工打回设计稿**，核心原因一致：顶栏堆砌数据方块、关键推理路径藏进多层折叠面板、大面积生硬纯黑配色、漏考虑“多任务并发 / 全量清单 / 20+ 层深调用链”规模态，以及改版时弄丢了已打磨好的核心业务组件。
- **目标与设计**：
  - **目标**：在不增加后端任务任何一字节上下文负担的前提下，让前端/Figma/可视化任务一次性避开上述 7 类返工坑。
  - **机制**：按需手册 [ui-and-visual-craft.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/ui-and-visual-craft.md)——动笔前强制盘点 **4 类规模状态矩阵（空态 / 正负结论态 / 多任务全量清单态 / 15～30+ 跳深图态）**；严禁 KPI 方块堆叠与多层点击迷宫；**对齐内置 `generative_ui` 主题规范**（内嵌 HTML 组件与多主题应用统一使用 `var(--card)` / `var(--foreground)` 语义 CSS 变量）；多方案对比必须采用不同的页面布局结构（不能只换配色皮肤），并在改版时完整保留已验收的核心业务组件。
- **实测效果**：通过 `S04` 严格门禁测试（后端/CLI 会话 `0 Token` 损耗），完整覆盖 `9a3655fd` 全部 7 次历史返工根因。

---

### 模块 D：工具链防摩擦、文档对账与盲测防泄题

#### 设计点 D10：多技术栈深度探测、子进程 `PATH` 自动注入、内联 Python 防错与多会话 Git 安全锁
- **背景**：对 101 份真实项目轨迹中的 **`313` 次命令失败** 做拆解后发现，近四分之一的报错并非业务缺陷，而是反复重演的底层环境摩擦。
- **动机**：
  1. **非登录子进程 `PATH` 缺失（`35` 次 `exit=127`）**：Antigravity 每次 `run_command` 启动纯净非登录 `zsh`，默认不含 `/opt/homebrew/bin` 与 `~/.local/bin`，导致新建子代理反复报 `rg`/`uv`/`node`/`go`/`pnpm` 找不到；
  2. **`python3 -c` 引号与语法报错（`38` 次 `SyntaxError`）**：命令行硬拼多行带引号嵌套的 `python3 -c` 频繁撞上 zsh 转义报错；
  3. **脚本路径歧义与多栈盲区**：早期 `<skill_dir>` 占位符易猜错路径，且无法识别 `pnpm-workspace.yaml` 子包测试器、标准库 `unittest` 与 `Makefile` 目标；
  4. **多会话同仓并发风险**：前后端两个主会话同时在同一 Git 仓库工作时，盲跑清理命令易互相覆盖。
- **目标与设计**：
  - **目标**：把确定性环境探测全部交由脚本自动写入项目 `AGENTS.md`，消灭 `exit=127`、引号 `SyntaxError`、路径猜错与误覆盖。
  - **机制**：
    - 统一探测底座 [preflight_check.py](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/preflight_check.py) 与 [init_agy_project.py](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/init_agy_project.py)：支持全栈多语言并存探测、自动透传可用 `.venv/bin` 与 `PATH`、发现数据集/评测目录时主动提示运行数据扫描器，并**保证生成的项目 `<repo>/AGENTS.md`（`<= 2.5 KB`）仅含项目专属物理事实（彻底消除全局规则双重拷贝）**；
    - 在全部带辅助脚本的 `SKILL.md`（含 4 项插件脚本技能及工作区 `agent-daily-retrospective`）中写明精确脚本路径，并支持 `.agents/skills.json` 工作区技能探测；常驻规则强制多行内联 Python 使用 `python3 - <<'PY'` heredoc，提交前必查 `git status` + `git log -n 2`，禁盲跑 `git checkout -- .` / `git clean`。
- **实测效果**：
  - `v0.6.0` 全盲顶层 `Case 06`（`ws_06`）一步生成 **`1,361 B`** 精炼项目专属 `AGENTS.md`（`v0.5.0` 为 `1,503 B`），路径猜错与 `python3 -c` 报错均为 **`0`**；
  - 离线确定性静态与多栈基准跃升至 **`39/39 (100.0%)`**。

---

#### 设计点 D11：全仓 5 层文档对账、防过期文档误导与三分裁决（`doc-truth-reconciler`）
- **背景**：在 `security-guard`（`M0 -> M16`，`60` 个源码模块、`23` 份文档资产）演进中，残留旧文档曾误导主 Agent 把早已解决的历史痛点当成下一步首要待办提给用户。
- **动机**：长周期迭代中普遍存在 5 类文档失真：
  1. **只追加不删改**：模型害怕删错既有内容，习惯在文末追加 `## M16` 与 `Changelog` 而把前文已废止的旧规则留在原地，导致前后矛盾；
  2. **`L3` 总结/评估报告滞后**：新会话或 `/compact` 后，Agent 优先读评估/Roadmap 文档建立全局认知，外围总结滞后最易误导后续规划；
  3. **凭记忆写文档产生幽灵函数名**：如源码真名为 `compute_r2_blocked_coverage`，文档却写成不存在的 `compute_unblocked_frontier_symbols`；
  4. **远期规划与已上线代码混写**：未开发的模块留在设计正文中无标识，诱导后续按已上线模块做集成；
  5. **已淘汰方案残留**：已放弃的技术路线（如 `tree-sitter`）经上下文压缩后因文档零星残留而再次被重提。
- **目标与设计**：
  - **目标**：在不增加日常开发负担的前提下，提供一套「静态代码对账扫描 + 上下文语义核查 + 三分安全处理」全仓文档清理流程。
  - **机制**：
    1. **源头规则**：确立**「正文原地覆写」**与未实装模块 **`[设计预留 / 待实装]`** 显式标注；
    2. **第一层静态对账脚本 [doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py)**：用 Python AST 并剔除注释和字符串后提取真实代码符号（防止测试里写的禁用函数名字符串把扫描器骗过去导致漏报），补齐 `bash/sh` 代码块脚本路径与 CLI 参数校验，支持 4 反引号嵌套代码块闭合识别；**严格区分确定性错误 `hard_errors` 与阅读提醒 `advisories`**，不逼模型乱改稳定章节刷 `git blame`；
    3. **第二层三分处理（[doc-truth-reconciler/SKILL.md](../plugins/agy-project-pilot/skills/doc-truth-reconciler/SKILL.md)）**：强制区分 **`演进废弃 -> 原地覆写`**、**`远期规划 -> 保留并打标 [设计预留 / 待实装]`**、**`疑似实现缺失 -> 严禁静默删除或降级，单列提请人工拍板`**。
- **实测效果**：
  - 离线测试覆盖 `H10..H13`、`H17`、`H21` 及 **`S07` 本仓自检门禁（从 `v0.3.0` 的 `46` 项误报降至 `hard_errors=0, advisories=0`）**；
  - 全盲顶层 `Case 07`（`ws_07`）满分通过 **`7/7`**（精准保留并上报第 3 桶“现役 M2 HMAC 安全红线缺失”，未误删、未串台其他技能）。

---

#### 设计点 D12：提交前「三项隐性副作用必查清单」（防计费错乱、死循环与重名串号）
- **背景**：真实会话复盘发现，单测全绿的一阶方案多次引入隐性耦合故障——例如 `4be45e21` 中缓存复用若不改计费公式会导致账面 Token 虚胖误熔断；`1476917` 复审揪出完成态 `useEffect` 无限轮询、`scan:a` 与 `scan/a` 清洗后重名误取消、以及异常早退分支硬编码返回 `True`。
- **动机**：`v0.3.0` 初版直接把上述 4 个具体 Bug 写进全局常驻规则，既局限于单项目特例，又容易在代码写完后顺着既有逻辑自我合理化。
- **目标与设计**：
  - **目标**：提炼为跨语言通用的**提交前必查三件事**，在不塞入单项目特例的前提下拦截多文件隐性故障。
  - **机制**：常驻 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 浓缩三项通用检查：① 状态、配额与计费口径前后一致（不因缓存或重试重复放大）；② 终态或报错分支必须停止轮询，且异常兜底默认判为未通过（Fail-Closed `False`）；③ ID、缓存键或路径做字符清洗后绝不重名撞车。4 个真实案例退回按需手册 [architecture-sync-and-delta-qa.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/architecture-sync-and-delta-qa.md) 第 2 节作对照参考。
- **实测效果**：静态门禁 `S06` 验证通过，同时释放了常驻规则空间。

---

#### 设计点 D13：沙盒 `.venv` 执行拦截（`zsh exit=127` 伪装）与同源 `.git/*` / 跨目录零重试探针
- **背景**：新项目轨迹（`64bd6f52`、`1320893b`、`ccb09bef`）曾出现子代理连续报 `28` 次 `zsh:1: operation not permitted: .venv/bin/python (exit=127)`、`20+` 次 `.git/index.lock` 以及 `33` 次同源 `.git/FETCH_HEAD` / `ORIG_HEAD` `Operation not permitted`。
- **动机**：macOS 沙盒（只读子代理或受限工作区）拦截 `.venv/bin/python` 或 `.git/*` 写操作时，若规则只点名 `.git/index.lock`，无记忆模型会把单条 `git fetch` 报错当成子命令个例，换 `git merge` / `ls ..` 继续连环撞墙。
- **目标与设计**：
  - **目标**：严守宿主沙盒权限边界（绝不绕过限制），实现同源受限边界 `EPERM` **0 次盲目重试**，并在项目初始化时提前识别受限 `.venv`。
  - **机制**：在 [preflight_check.py](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/preflight_check.py) 与 [init_agy_project.py](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/init_agy_project.py) 增加实测 `--version` 执行探针与 `.git` 可写性检查；常驻规则明确 `.venv` / `.git/*` / 工作区外路径 `Operation not permitted` 硬边界 **0 重试且禁换其他同源 `git` 写命令试探**，并在 [analyze_transcript.py](../scripts/analyze_transcript.py) 与 [daily_agent_telemetry.py](../ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py) 增加排除 `read_file`/`[PASS]` 假阳性的 `eperm_retries` 遥测统计。
- **实测效果**：夹具 `H14`、`H22` 与 `H26` 实测通过，全量真机盲测 `eperm_retries` 全部为 **`0`**。

---

#### 设计点 D14：`> 40 KB` 超长活体设计文档章节行号索引（`--sync-toc`）与顶层会话评测闭环
- **背景**：
  1. 当核心设计文档膨胀至 `120–146 KB`（远超 `read_file` 单次 `46,080 B` 上限）时，Agent 为执行“正文原地覆写”被迫从第 1 行分页盲翻找章节，造成单轮 `71–147` 次 `read_file` 尖峰；
  2. 早期评测套件使用子代理启动被测模型，触发“子代理不再套娃派孙代理”限制，导致分流题评分失真。
- **目标与设计**：
  - **目标**：将超长设计文档原地定位收敛为 **2 步切片读取（读文件头 `L1-L50` 拿行号 + 按 `StartLine/EndLine` 精准读取）**；消除子代理嵌套造成的评测失真。
  - **机制**：
    1. 在 [doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) 提供 `> 40 KB` 大文档章节行号索引检查与可重复执行的零误差目录同步开关 `--sync-toc`（`> 100 KB` 提示按子域拆分）；
    2. 在 [stage_and_grade.py](../evals/stage_and_grade.py) 接入宿主官方 `ConversationService` 顶层独立会话运行器 `run-top-level`（自动等待子代理返回汇总完毕后再判分，并在运行前校验全局插件已同步）。
- **实测效果**：夹具 `H15` 一次通过，并在本仓 **`44 KB`** 的 [agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md) 实装验证；顶层独立会话评测在 `v0.3.0` 首次达成 7 题满分，并在 `v0.6.0` 升级为 **9 题中性盲测路径（`ws_01..ws_09`）同批顶层满分（`41 / 41, 100.0%`）**。

---

#### 设计点 D15：Agent 数据集格式校验、截断行号同步与盲测防泄题守卫（`agent-data-and-bench-guard`）
- **背景**：跨多个安全与数据集工程仓库（`[跨仓实证]` `arvo`、`security-agent`、`security-guard`）排查发现，除代码与设计文档漂移外，面向 Agent 的数据集与评测集还普遍存在 6 类隐患：单行 `160–229 KB` JSON 的 `\n` 转义废掉按行分页读取、YAML 默认 80 列折行与裸写 `yes/on/#368` 导致数据变型、代码切片器截断了 200 行但外层标签仍写原始请求行号（误导模型以为后面没代码）、固定 3 个反引号包裹含反引号内容导致代码块提前断开、盲测评测集在 `case_id`/目录名残留 `_vuln`/`_patched` 后缀或留存 `CVE-*`/GitHub 链接让模型凭预训练记忆背出答案（粗暴替换 `#\d+` 又会误删 `#368 0x...` 崩溃调用栈帧）、以及顺着运行目录软链接误删原始样本库。
- **动机**：这些问题与日常建仓设计（`repo-bootstrap-and-design`）、源码质量评估（`code-health-auditor`）及架构文档清理（`doc-truth-reconciler`）在触发场景上完全独立；拆入独立的零常驻负担插件 `agy-agent-guard` 可保证普通研发项目零上下文税。
- **目标与设计**：
  - **目标**：保持常驻 [rules/AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `<= 2,500 B` 零超标、日常任务 **0 误触发**，同时为 Agent 数据集与盲测评测集提供一键式静态扫描与修复指南。
  - **机制**：在垂直插件 `agy-agent-guard` 下提供独立技能 [agent-data-and-bench-guard](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md) 及零依赖扫描器 [agent_data_bench_scan.py](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py)，严格区分 100% 确定性错误 `hard_errors`（超长/未闭合 Frontmatter、YAML 折行与裸布尔/冒号/注释截断/八进制陷阱、JSONL 跨行类型突变与 `{path, sha256}` 坏指针、JSONL↔Frontmatter 不一致、内层代码围栏提前闭合、盲测答案后缀与溯源文件暴露、跨目录软链与 `rmtree(resolve())` 穿透删盘风险）与人工复核提示 `advisories`（JSON `\n` 膨胀、单篇案件 `.md` 超预算、`yaml.dump` 漏传列宽、切片行号失步与无省略提示截断、Base64/Hexdump 大段刷屏、盲测 `CVE`/GitHub 链接与误伤栈帧的 `#\d+` 正则、未纳管语料目录）。
- **实测效果**：离线检查 `S08`、`H18–H22` 全部通过（本仓三扫描器自检 `0` 错误 `0` 提示，干净样本对照 `H21` **0 误报**）；跨仓实扫精准命中真实隐患；真机盲测 `Case 08`（`ws_08`，`v0.5.0` `e7ff6dca` / `v0.6.0` `98f9b357`）连续满分 **`7/7`** 通过，在修齐全部契约、4 反引号围栏、切片行号同步与盲测泄题的同时，**100% 保住了 `#368 0x7ffd9900` 崩溃栈帧、`benchmarks/oracles/` 真值库与原始样本目录**。

---

#### 设计点 D16：双领域插件拆分、代码拓扑与风险评估（`code-health-auditor`）与跨 Agent 便携技能导出
- **背景**：随着技能数量从 1 个增长到 4 个，单插件混装「通用软件工程」与「Agent 垂直评测」既受限于插件面板 3 条推荐提示词上限，也让常驻 `rules/AGENTS.md` 因逐个点名子技能逼近 `2,500 B` 红线；同时通用底座仍缺一块系统评估**业务源码拓扑与单测真实防回归能力**的主力技能，且其他 Agent（Claude Code / Codex / Cursor）用户无法直接使用写死 `~/.gemini/config/plugins/` 路径的技能包。
- **目标与设计**：
  - **目标**：实现「通用工程底座 vs Agent 垂直领域」独立开关与持续演进，以 **`<= 600` 行极简测绘仪 + 宿主原生工具链 + 大模型成对语义推演** 评估代码健康度，并以零重复维护成本同时产出 Antigravity 原生双插件与 `~/.agents/skills/` 跨 Agent 便携包。
  - **机制**：
    1. **单仓双领域插件**：`v0.6.0` 将通用插件 `agy-project-pilot` 拆出黄金三件套并将 Agent 专项拆入零常驻规则的 `agy-agent-guard`（常驻 `rules/AGENTS.md` 降至 `2,271 B`）；`v0.7.0–0.7.1` 进一步在 `agy-project-pilot` 补入第 4 通用技能 `systemic-design-and-remediation`（双插件共 `5` 技能，常驻规则稳控在 **`2,494 B <= 2,500 B`**），并在本仓 `.agents/skills.json` 下挂载零业务税的每日增量遥测复盘技能 [agent-daily-retrospective](../ops/skills/agent-daily-retrospective/SKILL.md)；
    2. **轻量代码风险测绘仪（[code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py)，`<= 600` 行硬预算）**：摒弃在脚本内堆砌多语言细碎正则和逐函数长度刷屏警告的做法，聚焦全局**模块依赖拓扑**（`Ca` 直接/传递传入耦合 / `Ce` 传出耦合 / `I` 不稳定度 / Tarjan 最短循环依赖环）、**`90 天 Git 修改频次 × Python 嵌套认知复杂度`**（折叠 Top-5 结构债与时间共改文件对）、**11 类确定性硬伤兜底**与 **`Prod ↔ Test` 直接结对卡**，生成 **`core_hub` + `stateful_boundary` 双通道强制精读队列**，并以「精确指标 + 直白工程释义」双显格式呈现（详见 [code-health-methodology.md](./code-health-methodology.md) 与 [audit-rubric-and-report.md](../plugins/agy-project-pilot/skills/code-health-auditor/references/audit-rubric-and-report.md)）；
    3. **双产物唯一事实源导出（[build-portable-skills.py](../scripts/build-portable-skills.py)）**：从 `plugins/*` 自动导出顶层 [skills/](../skills/README.md) 跨 Agent 宿主中立便携包（5 技能 / 17 文件），本机 `sync-global.sh` 仅部署 `plugins/*` 至 `~/.gemini/config/plugins/` 杜绝重复挂载。
- **实测效果**：`v0.6.0` 全量 `35 / 35` 检查与 `9 / 9` 题（`41 / 41, 100.0%`）全盲评测一次通过（见 [v0.6.0-dual-plugin-and-code-health.md](../evals/reports/v0.6.0-dual-plugin-and-code-health.md)），`v0.7.1–0.7.2` 进一步达成 **`39 / 39 (100.0%)` 确定性检查、`10 / 10` 题（`ws_01..ws_10`, `46 / 46, 100.0%`）同批次顶层全盲满分与跨真仓五维常态化回归全绿**（见 [v0.7.1-systemic-remediation-and-daily-telemetry.md](../evals/reports/v0.7.1-systemic-remediation-and-daily-telemetry.md)）——三大扫描器本仓自检均为 **`0` 错误、`0` 提示**，干净对照组 `H21` 三扫描器 **`0` 误报**。

---

## 三、全周期量化效果总表（`v0.0.1` → `v0.7.2`）

| 评估维度 | `v0.0.1` | `v0.0.2` | `v0.1.0` | `v0.2.0` | `v0.3.0` | `v0.4.0 / v0.4.1` | `v0.5.0` | `v0.6.0` | `v0.7.0 – v0.7.2`（反打地鼠、每日遥测与跨仓回归） |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **常驻 `rules/AGENTS.md` 体积** | `2,039 B` | `2,367 B` | `2,171 B` | `2,461 B` | `2,484 B` | `2,477–2,490 B` | `2,454 B` | `2,271 B` | **`2,481–2,494 B`** (`<= 2.5KB`) |
| **插件与专职 `SKILL.md`** | `1` 技能 | `1` 技能 | `1` 技能 | `2` 技能 | `2` 技能 | `2` 技能 / `4` 篇 | `3` 技能 / `4` 篇 | 双插件 `4` 技能 / `5` 篇 | **双插件 `5` 技能 / `6` 篇 + 便携 `skills/` + 治理仓 `1` 技能** |
| **本仓扫描自检 + 零误报对照** | — | — | — | — | `46` 项误报 | `doc_truth` `0` 误报 | 双扫描器 `0` 错误 / `0` 误报 | 三扫描器 `0` 错误 / `0` 误报 | **三扫描器自检 `0` 错误 / 对照组 `0` 误报 / 三仓五维回归全绿** |
| **离线确定性静态与脚本测试** | `7 / 10` | `10 / 10` | `13 / 13` | `18 / 18` | `21 / 21` | `24 / 24` | `30 / 30 (100%)` | `35 / 35 (100%)` | **`39 / 39 (100.0%)`** |
| **独立沙箱真机盲测套件** | `18 / 22` | `20 / 22` | `20 / 22` | `26 / 28` | `28 / 28` | `29 / 29 (7 题)` | `36 / 36 (8 题)` | `41 / 41 (9 题)` | **`46 / 46 (10 题, ws_01..ws_10)`** |

---

## 四、后续演进机制（如何持续迭代 `v0.7.2+`）

本仓库已将双产物构建、每日遥测巡检、规则验证与版本演进自动化，后续每积累一批新项目经验，均按以下 4 步闭环升级：

1. **查轨迹与扫隐患**：由每日 `02:00` 定时任务或手动运行 [daily_agent_telemetry.py](../ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py) / [analyze_transcript.py](../scripts/analyze_transcript.py) 切片近期真实高摩擦会话，并运行 [code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py)、[doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py)（含 `--sync-toc`）与 [agent_data_bench_scan.py](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py) 自检全仓代码、文档、数据契约与评测集健康度；
2. **定归属**：判断新能力属于「通用软件工程底座」（进 `plugins/agy-project-pilot/`）、「Agent 垂直工程领域」（进 `plugins/agy-agent-guard/`）还是「仅本治理仓自用的运维复盘能力」（进 `ops/skills/`），修改后运行 [build-portable-skills.py](../scripts/build-portable-skills.py) 自动刷新顶层便携 `skills/`；
3. **过测试**：运行 `python3 evals/test_plugin_and_scripts.py` 确保 38 项离线测试 `100%` 全绿，分流或扫描逻辑大改后通过 `evals/stage_and_grade.py run-top-level` 跑真机盲测；
4. **发新版本**：执行 `./scripts/release.sh <新版本号> "<升级说明>"`，自动完成便携包重算、门禁复验、双插件版本号更新、全仓原子提交、打 Git Tag 与 `~/.gemini/config/plugins/` 全局同步。
