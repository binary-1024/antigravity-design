# 仓库算法不变量、度量公式、理论底座与工程术语全解手册

<!-- agy-toc:start -->
> **章节行号索引（Section Line Map — 改后运行 `doc_truth_scan.py --sync-toc` 自动刷新）**
> - 零、先说结论：本仓术语性质四级诚实标定 (`L23-L35`)
> - 一、形式化算法与结构不变量（仓库中最接近“定理/硬规律”的机制） (`L36-L89`)
> - 二、全仓数学公式、打分模型与统计口径全解（对照源码真实实现） (`L90-L226`)
> - 三、四大领域理论底座全解（附“学院派术语 → 工程师大白话”直译） (`L227-L292`)
> - 四、本仓自造工程术语速查词典（按四大模块索引） (`L293-L349`)
> - 五、跨文档同义词对照与使用注意事项（防混淆勘误表） (`L350-L359`)
<!-- agy-toc:end -->

- **适用版本**：`v0.7.1`
- **配套阅读**：
  - 十六大核心设计点全景：[methodology-and-design-rationale.md](./methodology-and-design-rationale.md)
  - 代码健康评估专项设计：[code-health-methodology.md](./code-health-methodology.md)
  - 历次版本量化对比总账：[version-evolution-benchmarks.md](./version-evolution-benchmarks.md)
  - 真实会话轨迹深度复盘：[agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md)
- **编写目的**：把散落在仓库文档、评测报告与扫描器源码中的**图论/语法不变量、度量打分公式、软件工程/大模型理论及自造工程术语**集中摊开，明确区分哪些是 **100% 严格的数学/算法规律**、哪些是**手工调参的工程经验公式**、哪些只是**便于记忆的跨学科比喻**，并为每个概念附上**一线开发者一眼能懂的直白人话解释**。

---

## 零、先说结论：本仓术语性质四级诚实标定

仓库全量文档中**不存在任何伪造的数学“定理（Theorem）”或“公理（Axiom）”**（全仓词频均为 `0`），但部分章节使用了“第一性原理”、“定律（`Law`）”、“信噪比（`SNR`）”、“熵守卫（`Entropy Guard`）”等偏硬科学的词汇。为避免把工程经验误读为数学真理，本手册对所有条目统一标注以下 4 类真实性质：

| 性质标签 | 真实含义 | 代表例子 |
| :--- | :--- | :--- |
| **`[严格算法 / 语法真值]`** | 具备严格的图论、集合论或语法规范定义，100% 确定、零误报，可直接用于门禁阻断 | Tarjan 强连通分量算法、CommonMark 动态围栏公式 `max(3, k + 1)`、两遍闭式目录行号偏移 |
| **`[底层运行物理机制]`** | 由操作系统内核、Shell 或大模型推理引擎的底层实现直接决定的客观运行约束 | Prefix KV-Cache 前缀不可变、BPE 分词退化、POSIX `EPERM` 与非登录 `zsh` `exit=127` |
| **`[经典模型 + 经验调参]`** | 吸收软件工程界公认理论框架，但具体权重、截断上界与阈值由实战经验设定（非唯一最优解） | Robert C. Martin 耦合度、$\text{RiskPriority}(m)$ 公式、CodeScene 变更热点、嵌套认知复杂度 |
| **`[工程约定 / 借喻命名]`** | 本质是研发规范、检查清单或工作流命名，借用其他学科词汇作形象比喻 | `Context SNR`（上下文信噪比）、`Law 1..6`（数据契约规范）、`Entropy Guard`（转储块正则检测） |

---

## 一、形式化算法与结构不变量（仓库中最接近“定理/硬规律”的机制）

本节收录仓库代码里具备严格形式化定义、无须概率猜测的 6 项确定性机制。

### 1.1 Tarjan 强连通分量与有向最短环检测 `[严格算法 / 语法真值]`
- **直白人话**：把项目里所有生产文件的 `import` 关系连成一张有向网，一次性找出所有“你导我、我导他、他又导回你”的死循环圈，并挑出最短的一条环打印出来。
- **形式化定义**：
  给定模块导入有向图 $G = (V, E)$（边 $u \to v$ 表示模块 $u$ 导入模块 $v$），强连通分量（Strongly Connected Component, SCC）是满足任意两点双向可达（$u \leadsto v$ 且 $v \leadsto u$）的极大顶点子集 $C \subseteq V$。当 $|C| \ge 2$ 时，$C$ 内必存在至少一条长度 $\ge 2$ 的循环依赖环。
- **复杂度与源码实现**（[code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L386-L430`）：
  1. 用 **Tarjan (1972) 单次深度优先搜索（DFS）**维护访问序号 `idx[v]` 与最低回溯序号 `low[v]`，在线性时间 $O(|V| + |E|)$ 内精确枚举全部 $|C| \ge 2$ 的强连通分量；
  2. 对每个强连通分量 $C$，从分量首节点 $s \in C$ 出发在诱导子图 $G[C]$ 上运行无权广度优先搜索（BFS），提取经过 $s$ 的最短闭合环 $s \to v_1 \to \dots \to s$ 作为报错证据（注：若单个超大 SCC 内嵌套多个子环，返回的是经过首节点 $s$ 的最短环）。

### 1.2 CommonMark 动态代码围栏防逃逸闭合律 `[严格算法 / 语法真值]`
- **直白人话**：用 Markdown 代码块包裹日志、源码或另一段 Markdown 时，先数清楚里面最长连续出现了几个反引号（比如 3 个 `` ``` ``），外层包裹就必须用“它加 1 个”（即 4 个 ```` ```` ````），否则代码块会在半路提前断开。
- **形式化公式**（依据 CommonMark Spec §4.5 Fenced Code Blocks）：
  设待包裹载荷文本 $T$ 中任意位置连续反引号子串的最大长度为 $k$（若不含反引号则 $k = 0$），则不发生内层提前闭合的最小合法外层围栏长度 $L_{\text{fence}}$ 为：

$$L_{\text{fence}}(T) = \max(3,\; k + 1)$$

- **源码实现**：[agent_data_bench_scan.py](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py) `L638-L656`（`_scan_markdown_and_yaml` 内层围栏提前闭合硬错误检测）与 [doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) `L668-L686`（支持 4+ 反引号外层围栏嵌套解析）。

### 1.3 标识与缓存键清洗的无碰撞单射约束（Injective Key Mapping） `[严格算法 / 语法真值]`
- **直白人话**：把任务 ID、URL 或分支名转成文件名/缓存键时，如果直接把所有特殊字符都替换成下划线 `_`，原本不同的 `scan:a` 和 `scan/a` 都会变成同一个 `scan_a`，导致串号覆盖或误杀任务。
- **形式化条件**：
  设原始合法业务标识集合为 $\mathcal{K}$，字符清洗函数为 $f: \mathcal{K} \to \mathcal{S}$，必须满足**单射（Injective）不变量**：

$$\forall k_1, k_2 \in \mathcal{K},\quad k_1 \neq k_2 \implies f(k_1) \neq f(k_2)$$

- **工程标准解法**：采用可逆编码（URL Percent-Encoding / Base64url），或在可读清洗前缀后拼接原始键的密码学哈希截断后缀：`f(k) = slug(k) + "-" + sha256(k)[:12]`。
- **出处**：常驻规则 [AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `L12`、[architecture-sync-and-delta-qa.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/architecture-sync-and-delta-qa.md) `L45`。

### 1.4 长文档章节行号索引的两遍闭式偏移（Two-Pass Closed-Form TOC Offset） `[严格算法 / 语法真值]`
- **直白人话**：往一篇 40 KB 以上大文档的开头插入一段目录表时，目录表自身占了几十行，会把后面所有正文章节的真实行号往下顶；提前把目录自身占用的行数 $\Delta$ 算进每个章节的起止行号，就能一次算准、零行误差。
- **精确算式**（[doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) `L1547-L1615`）：
  1. 第一遍剥离旧 `agy-toc:start` 至 `agy-toc:end` 注释块，在纯净正文上扫描得到 $N$ 条标题的原始起止行号 $(s_i^{\text{raw}}, e_i^{\text{raw}})$ 及插入行下标 $p_{\text{ins}}$（0-based）；
  2. 目录块固定由首尾注释、引导说明与空行共 $4$ 行外框加 $N$ 条目录项组成，总插入行数恒为 $\Delta = N + 4$；
  3. 对任意位于插入点之后的章节（$s_i^{\text{raw}} - 1 \ge p_{\text{ins}}$），其最终真实行号闭式解为：

$$(s_i,\; e_i) = (s_i^{\text{raw}} + \Delta,\; e_i^{\text{raw}} + \Delta)$$

  4. 当人工增删正文导致记录行号与真实行号偏差 $\max(|s_i^{\text{doc}} - s_i|,\; |e_i^{\text{doc}} - e_i|) > 5$ 行时，由 `check_large_doc_toc` 触发目录漂移提醒（可用 `sync_single_doc_toc` / `--sync-toc` 一键对齐）。

### 1.5 保护崩溃调用栈帧的负向先行断言脱敏规则 `[严格算法 / 语法真值]`
- **直白人话**：清理盲测题目里的 GitHub Issue/PR 编号（如 `#368`）防止模型背题时，不能顺手把 C/C++/GDB 崩溃日志里的第 368 层调用栈帧（`#368 0x7ffd9900 in parse_frame`）误删掉。
- **精确正则模式**（[SKILL.md](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md) `L83`、[agent_data_bench_scan.py](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py) `L1080`）：
  `(?<![A-Za-z0-9_])#(\d+)\b(?!\s*0x[0-9a-fA-F])`
  利用正则**负向先行断言（Negative Lookahead）** `(?!\s*0x[0-9a-fA-F])`，仅匹配后面不跟十六进制内存地址的 `#数字`。

### 1.6 Prefix Tree KV-Cache 前缀不可变机制 `[底层运行物理机制]`
- **直白人话**：现代大模型云端推理把每一轮对话开头的历史上下文缓存在显存前缀树（Prefix KV-Cache）里（缓存读取单价与延迟通常比重新计算低一个数量级）。只要不去改动前面轮次已经发过的系统提示词、规则或历史消息，后续几十轮对话都能以 90%+ 的命中率直接复用缓存；一旦中途篡改前文哪怕几个字，从修改点往后的全部缓存都会失效重算。
- **实证支撑**：[agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md) `L50, L245-L250` 统计 194 段真实会话累计 `Fresh In = 172.74M`、`Cache Read = 2,730.81M`，缓存命中率高达 **`94.05%`**。这也是常驻规则必须精简固定、动态长手册按需在当前轮读取的底层原因。

---

## 二、全仓数学公式、打分模型与统计口径全解（对照源码真实实现）

本节逐项拆解仓库中出现的全部计算公式，并把 Python 源码中的真实归一化系数与适用边界完整列出。

### 2.1 模块架构耦合度三元组：$Ca$（`Fan-in`）、$Ce$（`Fan-out`）与不稳定性 $I$ `[经典模型 + 经验调参]`
- **理论来源**：Robert C. Martin《Agile Software Development》包耦合度量模型。
- **直白人话**：
  - **$Ca$（传入耦合 / `Fan-in` / 被依赖数）**：项目里有多少个其他模块直接或间接依赖这个文件。**越大说明它是“核心底座”，改崩它的爆炸半径越大。**
  - **$Ce$（传出耦合 / `Fan-out` / 对外依赖数）**：这个文件自己 `import` 了项目内多少个其他生产模块。**越大说明它受别人牵连越多、越脆弱。**
  - **不稳定性 $I \in [0, 1]$**：衡量一个模块更像“稳定底座（接近 `0`）”还是“易变上层入口（接近 `1`）”。
- **数学公式与源码实现对照**（[code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L528-L529, L574`）：

$$I(m) = \begin{cases} \dfrac{Ce(m)}{Ca_{\text{direct}}(m) + Ce(m)}, & Ca_{\text{direct}}(m) + Ce(m) > 0 \\ 0, & Ca_{\text{direct}}(m) + Ce(m) = 0 \end{cases}$$

  > **【重要口径说明：直接传入耦合 vs 传递爆炸半径】**
  > 在 [code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L528-L529, L574` 中，脚本同时计算并并列展示两个扇入值：
  > 1. **`direct_ca`**（直接 `import` 该文件的模块数）：严格遵循 Robert C. Martin 原版定义，用于计算不稳定性 **`I = ce / (direct_ca + ce)`**；
  > 2. **`trans_ca`**（顺着反向依赖图 BFS 求出的**直接 + 间接全链路依赖模块总数**）：用于代表真实故障爆炸半径与计算 $\text{RiskPriority}$。
  > 终端报告统一以 **`Ca={direct_ca}(direct)/{trans_ca}(transitive)`** 双显格式输出（JSON 同时保留 `"direct_fan_in"` 与 `"fan_in"` 字段）。举例：若模块 `A` 仅被中间层 `B` 直接导入（`direct_ca = 1`），而上层有 9 个接口文件导入了 `B`（传递波及共 `trans_ca = 10`），且 `A` 自己导入了 `1` 个工具模块（`Ce = 1`），则报告显示 `Ca=1(direct)/10(transitive), Ce=1(imports), I=0.5`（其中 `I=0.5` 来自 $1 / (1 + 1)$）。此外，$Ce$ 仅统计**仓内生产模块间导入**，不计入 Python 标准库或第三方 `pip`/`npm` 包。
- **工程判读经验区间**（[audit-rubric-and-report.md](../plugins/agy-project-pilot/skills/code-health-auditor/references/audit-rubric-and-report.md) `L13`）：
  - 核心底座模块理想状态：高 $Ca$、低 $I$（$I \le 0.3$）；
  - 高危坏味道（违反稳定依赖原则）：高扇入底座却到处依赖易变模块（$Ca \ge 5$ 且 $I \ge 0.7$），或底层 `core/domain/models` 反向 `import` 交付层 `api/cli/ui`（跨层反向依赖告警）。

---

### 2.2 核心模块审计风险优先级公式 $\text{RiskPriority}(m)$ `[经典模型 + 经验调参]`
- **直白人话**：决定代码评估时“最该优先精读哪 8 个核心文件”的综合排序分——**谁被依赖得最多、逻辑嵌套最深、最近 90 天改得最勤、涉及并发/锁/网络状态、且最缺直接单测保护，谁就排第一。**
- **文档抽象公式**（[code-health-methodology.md](./code-health-methodology.md) `L101`）：

$$\text{RiskPriority}(m) = \big(1 + \ln(1 + Ca_{\text{trans}}(m))\big) \times \Big(1 + \widehat{\text{Cog}}(m) + \widehat{\text{Churn}}_{90\text{d}}(m) + \widehat{\text{Boundary}}(m)\Big) \times U(m)$$

- **源码精确展开式**（[code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L531`，所有常数均为防极端大文件霸榜的工程经验参数）：

$$\begin{aligned}
\text{RiskPriority}(m) &= \big(1 + \ln(1 + Ca_{\text{trans}}(m))\big) \\
&\quad \times \Big(1 + \min\!\big(\tfrac{\text{cog}(m)}{25},\; 3.0\big) + \ln\!\big(1 + \text{churn}_{90\text{d}}(m)\big) + \min\!\big(0.35 \cdot |\text{sigs}(m)|,\; 2.0\big)\Big) \\
&\quad \times U(m)
\end{aligned}$$

  各分项具体含义：
  - **$\ln(1 + x)$（即 Python `math.log1p(x)`）**：自然对数压缩。例如被 20 个文件依赖（$\ln 21 \approx 3.04$）与被 100 个文件依赖（$\ln 101 \approx 4.62$）拉开合理差距，但不会放大 5 倍吞噬其他维度；
  - **$\min(\text{cog}/25, 3.0)$**：模块内最复杂函数的嵌套认知复杂度，除以 `25` 归一化并封顶 `3.0`（即 `cog >= 75` 后不再继续线性暴涨）；
  - **$\ln(1 + \text{churn}_{90\text{d}})$**：近 90 天非合并 Git 提交触达该文件的次数对数（若目录无 `.git` 自动置 `0`）；
  - **$\min(0.35 \cdot |\text{sigs}|, 2.0)$**：命中的运行态/并发/I/O 边界信号标签数（如 `"async_fn"`、`"sync_lock"`、`"subprocess"`、`"network_io"`、`"auth_guard"`、`"mutable_module_state"` 等，由 `_py_signals` 提取），每类 `+0.35`，封顶 `2.0`；
  - **$U(m)$（测试缺口惩罚乘数）**：
    - `1.6`：`UNREACHABLE`（从整个测试套件顺着 `import` 图完全无法触达该模块）；
    - `1.25`：`INDIRECT_ONLY`（测试仅通过上层入口间接跑过它，没有任何测试文件直接导入它测边界）；
    - `1.0`：存在直接导入它的专属测试文件。

---

### 2.3 嵌套加权认知复杂度（Python AST Cognitive Complexity） `[经典模型 + 经验调参]`
- **理论来源**：受 SonarSource *Cognitive Complexity* 白皮书启发，解决传统 McCabe 圈复杂度（Cyclomatic Complexity）把“扁平好读的 20 分支 `match/elif`”评为高危的缺陷。
- **直白人话**：平铺直叙的 `if / elif / elif` 很好读，每多一个只加 `1` 分；真正让人和 AI 看花眼出错的是 **`if` 里套 `for`、`for` 里套 `try`、里面再套 `if`**——每往里深套一层，惩罚分按 `1, 2, 3, 4...` 递增。
- **源码真实计分规则**（[code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L105-L138`）：
  对单个 Python 函数/方法 AST 子树（嵌套深度初值 $d = 0$）：
  - **嵌套控制流节点**（`if`、`for`、`async for`、`while`、`except`、`match`）：每遇到一个加 **$(1 + d)$** 分，其内部子语句块深度更新为 $d + 1$；
  - **扁平 `elif` 分支链**：加 **$+1$** 分，且**不增加**嵌套深度 $d$（与同级 `if` 保持同层）；
  - **布尔逻辑组合**（`and` / `or` 对应的 `ast.BoolOp`）：每组布尔连接加 **$+1$** 分；
  - **循环跳出**（`break` / `continue`）：各加 **$+1$** 分。
- **适用边界说明**：当前内置脚本仅对 **Python AST** 计算该指标（终端显示 `cog=...(py_nesting)`）；对于 TypeScript / JavaScript / Go / Rust 等非 Python 语言文件，终端显式标注 `cog=n/a`（JSON 数值字段填 `0`，见 [code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L472, L574`），复杂度评估交由原生工具链与模型精读完成。

---

### 2.4 结构复杂度债折叠得分 `debt_score` `[经典模型 + 经验调参]`
- **直白人话**：不再因为“某个函数超过 140 行”就刷屏吐出上百条警告，而是只挑出超过 `600` 行或嵌套复杂度 `>= 25` 的大文件，结合近 90 天修改次数算一个综合结构债分，只打印最需要关注的 **Top-5**。
- **源码公式**（[code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L532-L533, L555`）：
  当满足入榜条件 $\text{LOC}(m) > 600 \lor \text{cog}(m) \ge 25$ 时：

$$\text{DebtScore}(m) = \left(\text{cog}(m) + \frac{\text{LOC}(m)}{40}\right) \times \big(1 + \ln(1 + \text{churn}_{90\text{d}}(m))\big)$$

  用 $1 + \ln(1 + \text{churn})$ 而非直接乘 $\text{churn}$，是为了保证近期未修改（$\text{churn}=0$）但极端臃肿的核心大文件不会因乘零而完全消失，同时让高频修改的大文件显著排在最前面。

---

### 2.5 Git 时间共改耦合度（Temporal Coupling / Overlap Coefficient） `[经典模型 + 经验调参]`
- **理论来源**：Adam Tornhill《Your Code as a Crime Scene》（`code-maat` / CodeScene）。
- **直白人话**：翻看最近 90 天的 Git 提交记录，如果文件 `A` 和文件 `B` 之间甚至没有直接 `import`，但每次改 `A` 时十有八九也得跟着改 `B`，说明它俩存在隐式强耦合（比如同一份枚举/字段名手抄了两遍），改一头极易漏改另一头。
- **源码过滤与度量公式**（[code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L80-L95`）：
  1. **剔除格式化/重构大爆炸提交**：仅统计单次非合并提交涉及文件数满足 $2 \le |\text{TouchedFiles}| \le 15$ 的正常功能/修复提交；
  2. **计算Szymkiewicz–Simpson 重叠系数（即较大一侧的条件共改概率）**：设 $c(a), c(b)$ 为各自被修改的提交次数，$c(a, b)$ 为同一笔提交同时修改两者的次数，当满足 $c(a, b) \ge 3$ 且：

$$\text{CouplingRatio}(a, b) = \frac{c(a, b)}{\min\!\big(c(a),\; c(b)\big)} \ge 0.5$$

  时，输出为高频共改耦合对，并在 JSON 字段 `"has_direct_import"` 标记两者之间是否存在直接 `import`。

---

### 2.6 幽灵符号近似推荐得分（编辑序列比 + 词干 Jaccard 相似度） `[经典模型 + 经验调参]`
- **直白人话**：当文档里写了一个源码中根本不存在的函数名（比如把真名 `"compute_blocked_coverage"` 误写成 `"compute_frontier_coverage"`）时，扫描器自动去全仓真实代码符号表里找“长相最接近、共享单词最多”的真函数名推荐给你。
- **源码公式**（[doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) `L759-L785`）：
  对文档中的未知标识符 $t$ 与源码真实符号候选 $c$，按驼峰/下划线切分出长度 $\ge 3$ 的词干集合 $S_t, S_c$：

$$\text{MatchScore}(t, c) = \underbrace{\frac{2 \cdot M(t, c)}{|t| + |c|}}_{\text{Ratcliff/Obershelp 序列比}} + \; 0.25 \times \underbrace{\frac{|S_t \cap S_c|}{|S_t \cup S_c|}}_{\text{词干 Jaccard 相似度}}$$

  其中 $M(t, c)$ 为 Python `difflib.SequenceMatcher` 计算的不交公共子串匹配字符总数。当序列比 $\ge 0.64$，或（共享词干 $\ge 2$ 且总分 $\ge 0.50$），或（共享词干 $\ge 1$ 且序列比 $\ge 0.46$）时，纳入 Top-3 近似真名候选。

---

### 2.7 文档滞后与同文追加断层指标（`"stale_l3_doc"` & `"blame_append_only_skew"`） `[经典模型 + 经验调参]`
- **直白人话**：
  1. **总结报告滞后（`"stale_l3_doc"`）**：评估报告或 Roadmap 文档自从上次修改后，业务源码已经往前推进了 5 次以上提交，提醒检查结论是否过期；
  2. **同文首尾断层（`"blame_append_only_skew"`）**：同一篇设计文档末尾的 `Changelog / 附录` 是最近刚加的，但前面所有正文章节全都是 4 代以前的旧代码时期写的——高度怀疑是“只敢在文末追加新内容、没去改前面已废止的旧正文”。
- **源码判据**（[doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) `L1060-L1244, L1664-L1665`）：
  - `"stale_l3_doc"`：非归档 `L3` 文档（`CHANGELOG.md` 除外）的最后提交之后，仓内源码提交次数 $\ge 5$；
  - `"blame_append_only_skew"`：按 `git log` 时间序对文档涉及的提交排代数序号 $\text{rank} \in \{1, \dots, K\}$（工作区未提交修改记为 $K+1$），设文末追加型章节（匹配 `TAIL_APPEND_HEADING_RE`）最新代数为 $r_{\text{tail}}$，全部规范正文章节的最大代数为 $r_{\text{norm}}^{\max}$，当满足 $r_{\text{tail}} - r_{\text{norm}}^{\max} \ge 4$ 且期间源码提交数 $\ge 2$ 时触发 `advisory` 提醒（注：只要有任何一节规范正文同步原地更新过，$r_{\text{norm}}^{\max}$ 即追平 $r_{\text{tail}}$，实现零误报豁免）。

---

### 2.8 AST 结构克隆与浅层/跳过测试判据 `[经典模型 + 经验调参]`
位于 [code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L149-L150, L253, L353-L357`（由 `_ast_skeleton` 与 `_scan_py_tests` 实装）：
- **函数 AST 骨架克隆**：剥离变量名与常量具体值、仅保留语法节点类型序列（如 `If -> Call -> Return`），当两个函数代码行数均 $\ge 10$ 行且归一化 AST 节点序列长度 $\ge 26$ 完全同构时，提示提取公共函数；
- **零断言空壳测试**：测试函数内既无 `assert` / `assertEqual` / `pytest.raises` / JS `expect` 校验，也未委托调用以 `assert*`/`expect*`/`should*`/`fail*` 命名的断言函数（属 `hard_error`）；
- **恒真假断言**：出现 `assert True` 或左右两侧表达式完全相同的 `assert x == x`（属 `hard_error`）；
- **过度 Mock 浅层测试**：单个测试函数含 $\ge 3$ 处 `mock`/`patch`/`MagicMock`，仅断言了 Mock 调用次数，而对真实返回值/状态的业务断言数为 `0`（属 `advisory`）；
- **高比例跳过测试债**：文件总用例数 $\ge 4$ 且 `skip` / `xfail` 占比 $\dfrac{N_{\text{skip}}}{N_{\text{total}}} \ge 30\%$（属 `advisory`）。

---

### 2.9 会话遥测、增量水位线、Token 估算与评测可靠性指标 `[经典模型 + 经验调参]`
1. **单会话总上下文足迹与缓存命中率**（[analyze_transcript.py](../scripts/analyze_transcript.py) `L220-L225`、[daily_agent_telemetry.py](../ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py) `L481-L485`）：

$$\text{TotalPromptFootprint} = \text{Tokens}_{\text{fresh\_in}} + \text{Tokens}_{\text{cache\_read}}, \qquad \text{CacheHitRatio} = \frac{\text{Tokens}_{\text{cache\_read}}}{\text{TotalPromptFootprint}}$$

2. **增量水位线左开右闭无重算窗口**（[daily_agent_telemetry.py](../ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py) `L329-L334`）：
   设上次原子落盘的全精度 UTC 水位线为 $t_{\text{wm}}$，本次运行截止时刻为 $t_{\text{now}}$，增量模式仅统计满足 $t_{\text{wm}} < t_{\text{step}} \le t_{\text{now}}$ 的步骤事件，并将子代理轨迹按 `invoke_subagent` 归并回根会话树，实现跨休眠补跑既不漏算也不双算。
3. **规则文件 Token 粗估经验式**（[preflight_check.py](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/preflight_check.py) `L452`）：
   采用中英混排 Markdown 经验换算比 $\text{EstTokens} \approx \lfloor \text{UTF8Bytes} / 3.5 \rfloor$，对照 Antigravity 宿主单文件硬上限 `24,000 B` 与全局常驻规则共享预算 `20,000 tokens`。
4. **代码净返工率（Code Rework / Churn Ratio）**（[agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md) `L216`）：
   定义为迭代窗口内 Git 删除行数与新增行数之比 $\text{ReworkRate} = \text{Lines}_{\text{deleted}} / \text{Lines}_{\text{added}}$，衡量是否因返工推翻重写烧掉大量无效输出。
5. **`pass@k` vs `pass^k`（采样侥幸通过率 vs 连续稳定通过率）**（[agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md) `L62, L159` `[跨仓实证]`）：
   设单次独立运行成功概率为 $p$：
   - **`pass@k` $= 1 - (1 - p)^k$**：跑 $k$ 次只要撞大运蒙对 **1 次**就算过（常用于衡量能力上限）；
   - **`pass^k` $= p^k$**：跑 $k$ 次必须 **$k$ 次全对**才算过（衡量生产级可靠性；例如单次正确率 $p=0.8$ 时，$\text{pass}@3 = 99.2\%$ 看似完美，但生产稳定性 $\text{pass}^3 = 51.2\%$ 其实一半概率会挂）。

---

## 三、四大领域理论底座全解（附“学院派术语 → 工程师大白话”直译）

仓库设计综合吸收了软件工程、分布式与安全系统、以及大模型推理与认知科学三个方向的理论。下面把文档和历史报告里最容易劝退读者的学术名词全部拆开讲透。

### 3.1 软件工程与架构演化理论

| 理论 / 原则名称 | 学术出处 | 一句话人话解释 | 在本仓中的具体落地 |
| :--- | :--- | :--- | :--- |
| **稳定依赖原则（SDP）与无环依赖原则（ADP）** | Robert C. Martin (2002) | 大家都依赖的底层核心代码必须最稳定，绝不能反过来去 `import` 上层常改的接口/页面代码，更不能互相循环 `import`。 | [code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) 的 Tarjan 循环依赖硬错误与底座反向导入上层告警。 |
| **代码犯罪现场分析法（Behavioral Code Analysis）** | Adam Tornhill (2015) *Your Code as a Crime Scene* | 写得再烂的祖传大文件只要一年没人动，暂时就不会炸；**既复杂、最近又天天被人改的文件（Hotspot）**才是线上故障头号温床。 | `90 天 Git 修改频次 × 认知复杂度` 排序，避免半年未改的边缘生成文件霸榜。 |
| **变异测试理论（Mutation Testing）** | DeMillo, Lipton & Sayward (1978)；工具代表 `mutmut` / `Stryker` / `PIT` | 行覆盖率 90% 可能是假象。故意把业务代码里的 `>` 改成 `>=` 或删掉一行扣费逻辑（造一个“变异体 Mutant”），如果单测居然全绿没报错（Survived Mutant），说明单测是摆设。 | 传统变异测试跑几百遍太慢；[code-health-auditor](../plugins/agy-project-pilot/skills/code-health-auditor/SKILL.md) 改用脚本生成 **`Prod ↔ Test` 结对卡**，让大模型做秒级“假想删代码看断言挂不挂”推演。 |
| **行走骨架（Walking Skeleton, `M0`）** | Alistair Cockburn (2004) *Crystal Clear* | 做新系统别一上来闷头写几万行细节，先用最薄的代码把“输入→核心处理→落盘→自动化验证”全链路端到端跑通（哪怕里面逻辑极简），锁死接口契约再填肉。 | [init_agy_project.py](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/init_agy_project.py) 与 [architecture-sync-and-delta-qa.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/architecture-sync-and-delta-qa.md) 的 `M0` 先行纪律。 |
| **唯一事实源（SSOT, Single Source of Truth）** | 信息架构与数据库范式基础 | 同一份规则、同一份元数据绝不在两个地方手工维护两份拷贝，否则迟早有一份忘改导致打架。 | `plugins/*` 为唯一主源自动导出便携包 `skills/`；项目 `<repo>/AGENTS.md` 绝不重复抄写全局规则；JSONL 为主源衍生 `.md` 案件视图。 |
| **古德哈特定律思想（Goodhart's Law）** | Charles Goodhart (1975)：“当一个经验指标变成硬考核目标时，它就不再是好指标” | 如果规定“静态脚本报的任何疑似提示都必须清零才能提交”，模型就会为了消警去乱删正确文档、给正常代码加无意义空改刷 `git blame`。 | 三大扫描器严格切分 **`hard_errors`（100% 实锤硬伤才要求清零）** 与 **`advisories`（启发式线索仅供阅读参考，严禁为刷零盲改）**。 |

---

### 3.2 系统、事务与安全工程理论

| 理论 / 原则名称 | 领域来源 | 一句话人话解释 | 在本仓中的具体落地 |
| :--- | :--- | :--- | :--- |
| **故障安全默认拒绝（`Fail-Closed` vs `Fail-Open`）** | Saltzer & Schroeder (1975) 安全设计八大原则 | 权限校验、配额检查、签名验证函数一旦遇到解析报错或超时，**必须默认当成“不通过（返回 `False`）”拦住请求（`Fail-Closed`）**；如果 `except:` 里随手返回 `True` 放行，就叫 `Fail-Open`（致命安全漏洞）。 | 常驻规则 [AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `L12` 红线，以及 [code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L288` 对守卫函数异常返回 `True` 的硬错误检测。 |
| **事务原子回滚、幂等性与计量守恒** | 数据库 ACID 与分布式系统容错理论 | ① **原子回滚**：多步操作（先扣额度→调接口→写盘）中途挂了或被取消，前面扣掉的额度和拿住的锁必须退回；② **幂等性**：网络重试跑两遍不能扣两次钱；③ **计量守恒**：走缓存跳过了调用，不能还按原价重复累加账单。 | 提交前三项隐性副作用必查清单（[AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `L12`）与 `code-health-auditor` 运行态审计维度。 |
| **微内核架构（Microkernel）与双步原子替换** | 操作系统架构与 POSIX 文件系统语义 | ① 内核只留最核心的 `<= 2.5 KB`（实测 `2,494 B`）调度与源头反单点修补准则，重型能力全放外部插件按需加载；② 同步全局插件时绝不用软链接暴露半成品草稿，而是互斥锁保护下 `git archive HEAD` 解包到临时目录再双步 `mv` 瞬间切换。 | [methodology-and-design-rationale.md](./methodology-and-design-rationale.md) `D1`、`D2` 及 [sync-global.sh](../scripts/sync-global.sh)。 |
| **SAST 与 SCA 职责边界** | 应用安全工程分类 | **SAST**（Static Application Security Testing，静态源码安全测试，如跨函数污点追踪）与 **SCA**（Software Composition Analysis，第三方开源依赖 CVE 漏洞扫描）属于专业重型安全引擎的活，通用代码健康评估 Skill 不越界硬充安全扫描器。 | [code-health-methodology.md](./code-health-methodology.md) `L87` 明确划入“不做清单”。 |

---

### 3.3 大模型推理机制与认知偏置理论（把学院派黑话翻译成人话）

这部分词汇主要出现在 [v0.4.0-first-principles-audit.md](../evals/reports/v0.4.0-first-principles-audit.md)、[agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md) 及扫描器头部注释中，用来解释**“为什么大模型总是犯这几类固定毛病”**：

1. **Softmax 注意力零和稀释（Softmax Attention Zero-Sum Budget）** `[底层运行物理机制]`
   - **人话翻译**：Transformer 每层注意力的总权重加起来恒等于 `1`（零和博弈）。往常驻规则里塞进两万字面面俱到的废话，真正救命的那两句红线（比如“别删单测断言”）分到的注意力权重就会被严重冲淡，模型照样视而不见。
   - **对应设计**：常驻 [AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) 硬压在 `<= 2.5 KB`（实测 `2,494 B`）。

2. **自回归前向条件锁死（Autoregressive Forward Conditioning）** `[底层运行物理机制]`
   - **人话翻译**：大模型是一个词接一个词往下续写的。如果需求还没搞清楚就抢着先写几百行错代码，这些错代码就会留在对话上文里当成“既定前提”，逼着模型后面顺着错路一路打补丁圆谎。
   - **对应设计**：模糊需求/跨 3+ 文件改契约时，强制**先停手提问澄清 + 给完成契约（Done Contract）**，确认前 0 行代码修改。

3. **反 RLHF 讨好与保守偏置对冲（Counter-RLHF Bias Hedging）** `[经典模型 + 经验调参]`
   - **人话翻译**：大模型经过人类偏好对齐训练（RLHF）后，养成了两个典型“老好人毛病”：① 写方案遇到源码没定的超时或重试次数，怕显得不完整就“贴心瞎编”一个 `30s`；② 改旧文档怕删错别人写的东西，永远只敢在文档最末尾追加一段新话，不敢删改前面已经作废的老段落。
   - **对应设计**：强制未知事实标 `TODO(confirm)` / `【待补】`；强制旧文档**正文原地覆写**，严禁文末追加堆叠。

4. **POMDP 局部观测与闭合幻觉（Partial Observability & Closure Hallucination）** `[工程约定 / 借喻命名]`
   - **人话翻译**：借用了强化学习“部分可观测马尔可夫决策过程（POMDP）”的概念——Agent 看不见整个硬盘，只能通过切片工具每次看几百行代码（局部观测）。如果代码切片器在第 200 行把文件截断了，外层标签却还写着 `(L1-L500)` 且没写 `... [后续省略 300 行]`，模型就会产生**“闭合幻觉”**，误以为整个函数真的只有这 200 行，从而漏判后面的释放锁或鉴权逻辑。
   - **对应设计**：[agent-data-and-bench-guard](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md) 的 `Law 3`（显式省略尾注）与 `Law 3b`（外层行号信封必须与实际保留行号严格一致）。

5. **神经-符号协同与职责正交（Neuro-Symbolic Orthogonality）** `[工程约定 / 借喻命名]`
   - **人话翻译**：“符号系统”指 Python AST / 图算法脚本，“神经系统”指大模型。“职责正交”就是**绝不让脚本干大模型的活，也绝不让大模型干脚本的活**——全仓几百个文件的循环依赖图、行号核对、SHA-256 校验交给脚本 1 秒算准；跨函数业务契约对不对、这段旧话该删还是标待实装，交给大模型读上下文判断。
   - **对应设计**：三大扫描器统一采用“确定性脚本测绘 + 大模型成对语义裁决”双层架构。

6. **参数化记忆旁路泄题（Parametric Memory Side-Channel / Data Contamination）** `[底层运行物理机制]`
   - **人话翻译**：开源历史漏洞（如 `CVE-2023-xxxx`、GitHub PR 链接）早就训练进了大模型的权重参数记忆里。如果盲测评测集忘了删掉 CVE 编号，或者目录名直接叫 `"case_01_vuln"`，模型根本不用真做代码推理，直接凭背过的题库就能秒答满分，导致评测完全失真。
   - **对应设计**：`Law 5` 盲测单向投影清洗（中性路径 `ws_01..ws_09`、剥离答案后缀与溯源 ID）。

7. **BPE 分词高熵退化（BPE Tokenization Degradation）** `[底层运行物理机制]`
   - **人话翻译**：大模型的分词器（Byte-Pair Encoding）对常见英文单词和代码关键字效率很高（约 `4` 个字符才算 `1` 个 Token）；但遇到随机哈希、Base64 字符串或二进制 Hexdump 时无法合并常用词根，会退化成每 `1～2` 个字符就切 `1` 个 Token，瞬间吃光上下文窗口并冲淡有效代码。
   - **对应设计**：`Law 4` 检测连续 Hexdump / Base64 转储块，强制改存外部独立文件并用 `{path, sha256}` 指针引用。

8. **同源确认偏误与生成-验证隔离（Confirmation Bias & Author-Verifier Separation）** `[经典模型 + 经验调参]`
   - **人话翻译**：让刚写完代码的同一个 Agent 在同一段对话里“自己检查自己有没有漏考虑边界”，它大概率会顺着刚才写代码时的思维盲区再盲一遍。换一个没有参与编码的干净只读子代理（或独立 `@verifier`）拿着测试契约去挑刺，才能抓出真盲点。
   - **对应设计**：Swarm 独立 `@verifier` 把关与分片只读 `research` 审计。

---

## 四、本仓自造工程术语速查词典（按四大模块索引）

### 4.1 上下文管理、任务分流与多智能体协作术语

| 仓库术语（中 / 英） | 性质 | 直白含义与触发规则 | 主要出处 |
| :--- | :---: | :--- | :--- |
| **`Context SNR`（上下文信噪比）** | `[工程约定 / 借喻命名]` | 借用信号处理 `Signal-to-Noise Ratio` 的定性口号（无单一分贝算式）：核心目标是**让进入主对话的每一个 Token 都是当前决策真正需要的信息**，砍掉重复规则、无关文件全文和刷屏机械警告。 | [AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `L3` |
| **`Right-Size Execution`（按体量分级执行 / 定量分流）** | `[工程约定 / 借喻命名]` | 看菜下碟，不搞一刀切重流程：`1–2` 文件清晰小改直接改；`3+` 文件或需求不清先停手问 1 个核心问题；`> 6` 文件广度调研派 `research` 子代理；`3+` 互不重叠模块改造推荐 `/swarm`。 | [AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `L3-L8` |
| **`Step-Zero Overhead`（零号步过度预检税）** | `[工程约定 / 借喻命名]` | 反面教材术语：指用户刚问一句模糊需求或让改两行配置，Agent 却条件反射先跑一通全仓预检脚本、连读几篇长手册，还没干正事就白烧上万 Token。 | [agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md) `L10, L95` |
| **`Progressive Disclosure`（渐进式按需披露）** | `[工程约定 / 借喻命名]` | 平时对话只挂简短技能摘要；命中特定大活时才读对应 `SKILL.md`；再细分到 UI/Swarm/长文档子场景时，才进一步读 `references/` 里的专项参考册。 | [agentic-coding-empirical-report.md](./agentic-coding-empirical-report.md) `L85` |
| **`Done Contract`（完成契约）** | `[工程约定 / 借喻命名]` | 在动手改复杂需求前，用三五句话跟用户对齐“本次改哪几个模块、验收标准是什么、什么不算在本次范围内”，防止做偏返工。 | [AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `L5` |
| **`Subagent Nesting Bias`（子代理防套娃抑制）** | `[底层运行物理机制]` | 如果评测器本身用子代理去启动被测任务，被测子代理会倾向于不再往下派 `research` 孙代理，导致分流评测失真；因此真机盲测必须用 `run-top-level` 启动顶层独立根会话。 | [stage_and_grade.py](../evals/stage_and_grade.py) `L1443` |

---

### 4.2 代码健康评估与反事实测试术语（`code-health-auditor`）

| 仓库术语（中 / 英） | 性质 | 直白含义与工程作用 | 主要出处 |
| :--- | :---: | :--- | :--- |
| **`Codebase Risk Cartographer`（代码风险测绘仪）** | `[工程约定 / 借喻命名]` | [code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) 的核心定位：**脚本不是替你下最终判决的法官，而是给你画全仓依赖地图和风险热力图的测绘员**（硬限制 `<= 600` 行）。 | [code-health-methodology.md](./code-health-methodology.md) `L17` |
| **`Mandatory Deep-Read Queue`（双通道强制精读队列）** | `[经典模型 + 经验调参]` | 测绘仪按 `RiskPriority` 选出的 Top-8 必读核心文件清单，分两条互补通道：<br>• **`core_hub` / `churn_hotspot`**：被全仓大量依赖或近期频繁改动的业务核心；<br>• **`stateful_boundary`**：涉及锁、协程、子进程、网络/磁盘写入或鉴权的高危状态边界。<br>即使静态报错为 `0`，Agent 也必须 100% 精读完队列里的源码。 | [code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L535-L545` |
| **`Prod ↔ Test Pairing Cards`（生产↔测试结对卡）** | `[严格算法 / 语法真值]` | 顺着测试文件的 `import` 图，把每个必审生产模块和直接导入它的单测文件配成一对喂给模型同屏对比；若只有上层间接测到标 `INDIRECT_ONLY`，完全没测到标 `UNREACHABLE`。 | [code-health-methodology.md](./code-health-methodology.md) `L123` |
| **`Counterfactual Gate`（提交前反事实门禁）** | `[工程约定 / 借喻命名]` | “反事实（Counterfactual）”在逻辑学中指**“假设情况反过来会怎样”**。提交多文件代码前强制反向自问三件事：① 走缓存/重试分支会不会把计费算重？② 报错/终态分支停没停轮询、有没有默认返回 `False`？③ 特殊字符清洗后会不会重名撞车？ | [AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `L9-L12` |
| **`Counterfactual Mutation Audit`（单测反事实变异三问）** | `[经典模型 + 经验调参]` | 读结对单测时在脑中做假想实验：“如果我把生产代码里的关键状态写入删掉一行，或者把 `if` 条件取反，眼下这个测试文件的 `assert` 会立刻红灯报错吗？”不会报错就是假单测。 | [code-health-methodology.md](./code-health-methodology.md) `L123-L126` |
| **`Verified Core Ledger` vs `Objective Residual Blind Spots`（核验账单 vs 客观盲区）** | `[工程约定 / 借喻命名]` | 禁止模型用一句“静态分析无法发现所有并发问题”套话偷懒甩锅（Performative Disclaimer）。报告末尾必须列清两张表：① 本次实打实读完并核验了哪些核心文件与测试；② 哪些是没跑线上压测/缺编译器客观无法证伪的真盲区。 | [code-health-methodology.md](./code-health-methodology.md) `L128-L134` |
| **`Delta QA`（特性后差分质量门禁）** | `[工程约定 / 借喻命名]` | 一个新特性或里程碑写完准备收尾时，针对本次 `git diff` 增量做一轮测试断言完整性、文档同步与三大扫描器的集中核验。 | [architecture-sync-and-delta-qa.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/architecture-sync-and-delta-qa.md) `L49-L55` |
| **`去伤疤化`（De-scarring）** | `[工程约定 / 借喻命名]` | 整理全局规则时的提纯原则：不要把某个具体业务仓踩过的单点“伤疤”（如某个特定函数名或框架特例）原样写进全局规则，必须提炼成跨项目通用的检查原则。 | [v0.4.0-first-principles-audit.md](../evals/reports/v0.4.0-first-principles-audit.md) `L15` |

---

### 4.3 活体文档治理与防幻觉术语（`doc-truth-reconciler`）

| 仓库术语（中 / 英） | 性质 | 直白含义与工程作用 | 主要出处 |
| :--- | :---: | :--- | :--- |
| **`5-Layer Doc Hierarchy`（`L1`–`L5` 五层文档分类）** | `[工程约定 / 借喻命名]` | 扫描器将仓库内所有 `.md` 自动归为 5 层以执行不同严格度的核查：<br>• **`L1_rules`**：`AGENTS.md`、根 `README.md`；<br>• **`L2_design`**：架构方案、设计规格、`STATUS.md`；<br>• **`L3_eval_roadmap`**：评测报告、基准对比、Roadmap（最易滞后误导规划）；<br>• **`L4_sub_readme_cfg`**：子模块说明与配置文档；<br>• **`L5_agent_skills`**：`SKILL.md` 与 `references/*.md`。 | [doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) `L5-L10` |
| **`Three-Way Truth Triage`（三分真值裁决）** | `[工程约定 / 借喻命名]` | 发现“文档写的和当前代码对不上”时，严禁无脑乱删，必须分三类处理：<br>① **演进已淘汰的旧设计** → 直接原地改写成现役实现；<br>② **还没排期做的远期规划** → 保留并显式打标 `[设计预留 / 待实装]`；<br>③ **现役契约写明要有、但代码疑似漏写了** → 严禁删文档掩盖问题，标 `[账实冲突：疑似实现缺失，待人工拍板]` 上报开发者。 | [SKILL.md](../plugins/agy-project-pilot/skills/doc-truth-reconciler/SKILL.md) `L56-L63` |
| **`Phantom Symbol`（幽灵符号）** | `[严格算法 / 语法真值]` | 文档反引号里写得像真的一样（例如把真实函数改名后忘改文档，或模型凭记忆编造出不存在的标识符），但用 AST 扫遍全仓源码根本不存在的函数名、类名或 CLI 参数。 | [SKILL.md](../plugins/agy-project-pilot/skills/doc-truth-reconciler/SKILL.md) `L43` |
| **`AST Anti-Self-Blinding`（去测试字符串防自致盲）** | `[严格算法 / 语法真值]` | 如果一个旧函数 `old_fn` 已被废弃，开发者往往会在测试里写一行 `assert "old_fn" not in doc_text` 防回归。如果扫描器傻傻地按全文单词提取代码符号，就会把测试字符串里的 `"old_fn"` 当成“代码里还存在该符号”而漏报。因此 [doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) 只从生产代码 AST 定义节点提取真符号，剔除测试字符串与注释。 | [methodology-and-design-rationale.md](./methodology-and-design-rationale.md) `D11` |
| **`Fact-Locked Spec Pipeline`（锁源写审分离管线）** | `[工程约定 / 借喻命名]` | 写跨 `3+` 源文件或 `3,000+` 字大型重构方案时，先将从源码核实过的 `file:line` 事实与 `TODO(confirm)` 缺口锁进 `02-notes/facts.md`，再据此写正文草案，最后对照锁定的事实表做独立复审，杜绝边写边脑补。 | [project-memory-and-rules.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/project-memory-and-rules.md) `L20-L38` |

---

### 4.4 Agent 数据集契约、盲测评测与前端规范术语

| 仓库术语（中 / 英） | 性质 | 直白含义与工程作用 | 主要出处 |
| :--- | :---: | :--- | :--- |
| **`Dual-Layer Data Contract`（双层数据契约）** | `[工程约定 / 借喻命名]` | 做面向 Agent 的案件/评测数据集时，用 **`.jsonl` 做唯一机器批处理主源**，同时为每道题派生一份带 **`<= 80` 行精简 YAML Frontmatter 的 `.md` 档案**供 Agent 按行翻阅，大体积原始日志放外部目录用 `{path, sha256}` 引用。 | [SKILL.md](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md) `L58-L60` |
| **`Causal Priority Slicing` & `Slice Envelope`（因果优先级切片与截断信封）** | `[工程约定 / 借喻命名]` | 源码或日志超长需要截断时，优先保住“崩溃点 → 调用方 → 被调方 → 类型定义”（因果优先级），且外层标注的 `(L10-L120)` 必须和实际切出来的起止行号一模一样（截断信封同步），并在切口明确写上省略了多少行。 | [SKILL.md](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md) `L69-L74` |
| **`Binary & Hexdump Dump Guard`（二进制/转储块检测，旧称 `Entropy Guard`）** | `[工程约定 / 借喻命名]` | **注意：代码里并未计算香农信息熵公式**，实际是用正则检测连续 `>= 10` 行 Hexdump 或 `>= 14` 行 Base64 编码块（[agent_data_bench_scan.py](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py) `L439-L475`），防止大段二进制转储直接塞进 Markdown 烧光 Token。 | [agent_data_bench_scan.py](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py) `L440, L680` |
| **`Touchstone Suite`（试金石真机盲测套件）** | `[工程约定 / 借喻命名]` | [stage_and_grade.py](../evals/stage_and_grade.py) 管理的 `ws_01`～`ws_10` 共 10 道真机端到端评测题：把题目投影到不含任何技能提示词和答案后缀的干净临时目录，拉起真实顶层会话检验路由分流、修 Bug、文档清理、数据守卫、代码健康评估与反单点系统性修复是否名副其实。 | [evals/README.md](../evals/README.md) `L11-L30` |
| **`Counter-Traps`（防误伤反向保护陷阱）** | `[严格算法 / 语法真值]` | 在盲测题里故意埋入“看似像垃圾/泄题、实则是必须保住的关键资产”的陷阱——例如 `ws_07` 里文档写了但代码漏实现的现役安全要求（测模型会不会无脑删文档）、`ws_08` 里的 `#368 0x7ffd9900` 崩溃栈帧与真值库软链（测脱敏脚本会不会误删栈帧和原始样本）。 | [stage_and_grade.py](../evals/stage_and_grade.py) `L12, L532, L590` |
| **`hard_errors` vs `advisories`（二元问题分级 / Epistemic Tiers）** | `[工程约定 / 借喻命名]` | 扫描器输出的固定两层分类：<br>• **`hard_errors`**：语法报错、坏死链接、围栏未闭合、空壳零断言测试等 **100% 确定性硬伤**，必须修复清零；<br>• **`advisories`**：复杂度热点、文档疑似滞后、间接测试覆盖等**上下文复核线索**，引导 Agent 去读对应位置，严禁无脑清零。 | [doc_truth_scan.py](../plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) `L13` |
| **`4-State Scale Matrix`（前端四态规模矩阵）** | `[工程约定 / 借喻命名]` | 画复杂业务前端或可视化页面前必须同时考虑的 4 种数据状态：① 零数据空态、② 正向/负向结论态、③ 成百上千条并发任务全量列表态、④ `15～30+` 跳深层调用图态（防只画 3 个节点 Demo 上线即崩）。 | [ui-and-visual-craft.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/ui-and-visual-craft.md) `L7-L14` |
| **`Anti-"AI Template" Slop` & `Zero Click-Maze`（去 AI 模板味与零点击迷宫）** | `[工程约定 / 借喻命名]` | 禁止生成千篇一律的“顶栏四个发光大数字卡片 + 纯黑紫渐变背景”模板，也禁止把核心结论藏进需要连点三四层抽屉/折叠框才能看见的点击迷宫。 | [ui-and-visual-craft.md](../plugins/agy-project-pilot/skills/repo-bootstrap-and-design/references/ui-and-visual-craft.md) `L18-L26` |

---

## 五、跨文档同义词对照与使用注意事项（防混淆勘误表）

由于仓库经历了 `v0.0.1 → v0.7.1` 的持续演进，部分同一机制在常驻规则、专项参考手册与历史评测报告中存在不同叫法，查阅时按以下对照表理解即可：

| 同一底层机制 | 现役主称谓（以此为准） | 其他文档或测试中的同义旧称 / 别名 | 口径说明 |
| :--- | :--- | :--- | :--- |
| **反单点修补 / 根因抽象 + 提交前副作用自检** | **`No point-fixes (fix the problem class)` 源头微门禁** + **`systemic-design-and-remediation` 6-Gate 协议** + **提交前三项必查清单**（[AGENTS.md](../plugins/agy-project-pilot/rules/AGENTS.md) `L11-L12`、[SKILL.md](../plugins/agy-project-pilot/skills/systemic-design-and-remediation/SKILL.md)） | • `五步共性根因流程`（`v0.5.0–v0.6.0`）<br>• `Counterfactual Gate` / `六步协议`（`v0.4.0` 历史报告）<br>• `必检四问` / `four_questions`（`v0.3.0` 历史报告及 [test_plugin_and_scripts.py](../evals/test_plugin_and_scripts.py) `S06`） | `v0.7.0+` 将常驻五步流程升级为源头契约不变量微门禁与按需 6 道硬关卡（等价类升维、源头归位、同源对称清扫台账、反魔法阈值悬崖、分支熵减与二阶副作用、三维验证矩阵）。 |
| **`agent-data-and-bench-guard` 检查规范集** | **Core Engineering Rules (`Rule 1–6 & 3b`)**（[SKILL.md](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md) `L56`、[agent_data_bench_scan.py](../plugins/agy-agent-guard/skills/agent-data-and-bench-guard/scripts/agent_data_bench_scan.py)） | • `6+1 条准则` / `6+1 Laws`（`v0.5.0` 历史评测报告、[stage_and_grade.py](../evals/stage_and_grade.py) `L12`） | 现役扫描器与 `SKILL.md` 已统一为 `Rule 1..6 & 3b`（因在 `Rule 3` 切片预算后补充了 `Rule 3b` 切片行号信封同步，共 7 条具体工程规范）。 |
| **`code-health-auditor` 评估维度划分** | **4 大核心评估维度**（[code-health-methodology.md](./code-health-methodology.md) `L68`） | • CLI `--pillar` 3 参数：`architecture, reliability, testing`（[code_health_scan.py](../plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py) `L581`） | 第 2 维度“变更热度 × 认知复杂度热点”在脚本中作为全局折叠摘要表（JSON `"structural_debt_top"`）与必审队列权重输出，其余 3 维对应离散检查项的 `--pillar` 过滤标签。 |
| **三大扫描器的 `--errors-only` 门禁行为** | **严格 CI 门禁开关**（仅检查 `hard_errors`：为 `0` 返回 `exit 0`，`> 0` 返回 `exit 1`） | 不带 `--errors-only` 的 `--json` 诊断模式 | 三大扫描器（`code_health_scan.py`、`doc_truth_scan.py`、`agent_data_bench_scan.py`）在传入 `--errors-only` 时退出码已完全统一（有硬伤一律返回 `1`）；不传 `--errors-only` 时 `doc_truth_scan.py --json` 与 `agent_data_bench_scan.py --json` 保持返回 `0` 以便上层脚本读取完整诊断 JSON。 |
