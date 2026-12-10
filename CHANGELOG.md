# Changelog (版本发布记录)

本文件遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与 [语义化版本 (SemVer)](https://semver.org/lang/zh-CN/) 规范，完整记录 `antigravity-design` 从 `v0.0.1` 至各发布节点的架构演进、新增能力、破坏性变更升级指南与全盲评测门禁基线。跨版本指标横向对比总表见 [version-evolution-benchmarks.md](./docs/version-evolution-benchmarks.md)。

---

## [0.7.3] - 2026-12-11

### 新增 (Added)
- **遥测宿主机预聚合内联复用机制（`--embed-badcase-context` & `--reuse-fresh-digest-minutes`）**：在 [`daily_agent_telemetry.py`](./ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py) 与 [`agent-daily-retrospective/SKILL.md`](./ops/skills/agent-daily-retrospective/SKILL.md) 中支持宿主机定时预生成含高优坏味道切片上下文（`±6` 步轨迹摘要）的 `.telemetry_digest_<YYYY-MM-DD>.json`；沙盒内定时会话在指定时间窗内直接零越界复用新鲜摘要（`exit=0`），若摘要过期或缺失仍严格退回 `exit=3` Fail-Closed 保护。
- **评测统计报表勾稽与极性枚举守卫（`Rule 7`）及部署脚本生命周期对偶清单**：
  - [`agent-data-and-bench-guard/SKILL.md`](./plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md)：新增 `Rule 7`，强制要求评测报表展示差值按已舍入展示列计算 `round(round(new, 2) - round(base, 2), 2)`、显式给出直白分子/分母漏斗算式，并严禁对正负极性标签（如 `受影响` vs `不受影响`、`reachable` vs `not_reachable`）使用子串 `in` 匹配；
  - [`systemic-design-and-remediation/SKILL.md`](./plugins/agy-project-pilot/skills/systemic-design-and-remediation/SKILL.md)：在 `Gate 3.2` 对称清扫清单中新增部署与基础设施脚本四联生命周期对偶（`preflight 渲染 <-> 制品拉取鉴权 <-> 运行时代理/环境变量 <-> 备份与回滚引号转义`）。
- **第 40 项离线确定性防回归检查（`H29`）**：在 [`evals/test_plugin_and_scripts.py`](./evals/test_plugin_and_scripts.py) 中覆盖 `/tmp` 零 `fix:` 临时消融靶场折叠、Heredoc 正文内 `python3 -c` 字面量免误报、合规 `BypassSandbox` 升级免误报、零用户轮次 `/swarm` Worker 过滤、以及锁死 `brain` 权限下“新鲜摘要 `exit=0` 复用 vs 过期摘要 `exit=3` 失败关闭”双路径校验（离线门禁扩展至 **`40 / 40, 100.0%`**）。

### 修复与加固 (Fixed & Hardened)
- **长会话跨阶段转场技能重检微门禁与口语触发补强**（由 `60.71h` / `267` 顶层会话跨仓增量遥测驱动闭环）：
  - [`rules/AGENTS.md`](./plugins/agy-project-pilot/rules/AGENTS.md)（`2,473 / 2,500 B`）：在 `Rule 4 (On-Demand Skills)` 中增补多轮长会话切换任务阶段或同一模块连续 `>= 2` 轮修复返工时强制重检 `<skills>` 的约束；
  - [`code-health-auditor`](./plugins/agy-project-pilot/skills/code-health-auditor/SKILL.md) & [`doc-truth-reconciler`](./plugins/agy-project-pilot/skills/doc-truth-reconciler/SKILL.md)：增补口语化仓库架构摸底（`分析一下这个仓库`）与项目进展账实漂移核查触发词。
- **遥测切片器三处信噪比失真修复**：在 [`daily_agent_telemetry.py`](./ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py) 中折叠 `/tmp` 与 `/private/tmp` 下的零 `fix:` 临时目录（将多消融靶场摘要从 `88.8 KB` 压回 `< 15 KB`）、匹配 `PYTHON_DASH_C_RE` 前剥离 `<<'EOF'` Heredoc 正文、收紧 `eperm_retry_violation` 仅统计沙盒内连续或同命令重复撞墙、并从 `skill_under_activation` 中排除零用户轮次的 `/swarm` Worker。

---

## [0.7.2] - 2026-12-08

### 新增 (Added)
- **跨真仓多维度常态化回归套件 [`evals/cross_repo_regression.py`](./evals/cross_repo_regression.py)、锚定基线 [`cross_repo_regression_reference.json`](./evals/baselines/cross_repo_regression_reference.json) 与 [`v0.7.2` 全周期演进对比深度分析报告](./evals/reports/v0.7.2-multi-dimension-regression-and-evolution-analysis.md)**：将历次迭代分批引入的五大实测维度（`preflight_check` 多栈探针、`doc_truth_scan` 文档账实扫描、`agent_data_bench_scan` 数据契约与盲测扫描、`code_health_scan` 代码健康测绘、`daily_agent_telemetry` 全机只读遥测探针）统一固化为只读零污染回归脚本并接入 [`scripts/release.sh`](./scripts/release.sh) 发版必过门禁；当外部被测真仓（如 `security-guard`、`security-agent`）处于相同 `git_head` 时强制校验 `hard_errors` / `advisories` 零漂移，工作树哈希变动即判定违规。
- **第 39 项离线确定性防回归检查（`H28`）**：在 [`evals/test_plugin_and_scripts.py`](./evals/test_plugin_and_scripts.py) 中覆盖 `daily_agent_telemetry.py` 目录/文件级 `PermissionError` 失败关闭（`exit=3` 且零水位线污损）、`12,000` 符号库 `doc_truth_scan` 近似匹配耗时上限（`< 3.0s`）及 `cross_repo_regression.py` 同提交漂移拦截状态机（离线门禁扩展至 **`39 / 39, 100.0%`**）。

### 修复与性能优化 (Fixed & Optimized)
- **遥测脚本沙盒权限失败关闭（Fail-Closed `exit=3`）**（由凌晨 `02:00` 无人值守首跑跨维回归检出）：修复 [`daily_agent_telemetry.py`](./ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py) 中 Python `Path.is_dir()` / `Path.is_file()` 与 `except OSError` 静默吞没 `PermissionError` 的隐患——改用 `os.stat` / `os.listdir` 显式区分目录不存在（`exit=2`）与权限阻断（`exit=3`），遇沙盒拦截时拒绝写出假零摘要或推进 `.telemetry_watermark.json`，并在 [`agent-daily-retrospective/SKILL.md`](./ops/skills/agent-daily-retrospective/SKILL.md) 明确 `exit=3` 权限阻断诊断报告规范。
- **`doc_truth_scan.py` 万级符号库近似匹配提速 `21.7x`**：在 [`doc_truth_scan.py`](./plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) 中为 `CodeTruthIndex` 增加标识符词干预索引与结果缓存、跳过已豁免历史项的近似搜索，并在 `SequenceMatcher.ratio()` 前引入长度比与字符多重集双重精确数学上界剪枝；在 `79.1K` LOC / `11,797` 符号的 `security-guard` 上扫描耗时从 `56.55s` 降至 **`2.60s`（`-95.4%`）**，检出结果 `100%` 逐项一致。

---

## [0.7.1] - 2026-12-07

### 新增 (Added)
- **第 10 道顶层全盲试金石评测题（`case-10-systemic-remediation` / `ws_10`）与 [`v0.7.1` 全量 10 题盲测报告](./evals/reports/v0.7.1-systemic-remediation-and-daily-telemetry.md)**：在 [`evals/stage_and_grade.py`](./evals/stage_and_grade.py) 中新增无提示词泄题的反单点修补盲测沙箱，检验 `systemic-design-and-remediation` 精准单点激活、源头规范化（含未曝光 `Werkzeug@V3.0.1` 泛化用例与旧 `PyYAML` 单点补丁熵减清除）、同源三导出器（UI / SARIF / OpenVEX）过期豁免拦截及非法角色/异常分支 Fail-Closed 闭环；同批次顺序执行 `ws_01`～`ws_10` 达成 **`10 / 10` 题、`46 / 46 (100.0%)` 检查项满分**（五插件技能 + 工作区技能 `100%` 零串台）。
- **第 38 项离线确定性防回归检查（`H27`）**：在 [`evals/test_plugin_and_scripts.py`](./evals/test_plugin_and_scripts.py) 中覆盖 CommonMark 代码围栏附加属性（```` ```python title="app.py" ````）极性不变性、`reports/daily/` 运行态目录豁免、四大扫描器非法 `--root` 退出码 `2`、`.agents/skills.json` 探针识别、便携包宿主去耦合及 `ws_01..ws_10` 10 题沙箱构建校验。

### 修复与加固 (Fixed & Hardened)
- **修复遥测与文档扫描器 4 项 `P0` 边界缺陷**（由 `v0.7.0` 全仓反事实代码深读检出）：
  - [`daily_agent_telemetry.py`](./ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py)：统一生产端 `infer_repo_root_for_path()`、`workspaceUris`（补齐 URL `unquote`）与 `--project-filter` 的 `Path.resolve()` 规范化坐标（修复 macOS 软链路径下过滤漏数）；将水位线改为全精度 UTC 时间戳配合增量模式左开右闭区间 `(window_start, window_end]` 及无时间戳事件前序时间继承（消除秒级边界双算与跨天老事件漂移）；修复无用户轮次/子代理源孤儿子代理识别，并在 `badcase_slices` 中透出物理行号 `jsonl_line` 与 `step_index`；
  - [`doc_truth_scan.py`](./plugins/agy-project-pilot/skills/doc-truth-reconciler/scripts/doc_truth_scan.py) 及同源扫描器：排除 `.gitignore` 运行态目录 `reports/daily/` 并为 `[跨仓实证]` 豁免链接行号检查；升级 `FENCE_OPEN_RE` 支持 CommonMark 代码围栏附加属性且严格要求闭合围栏无尾随属性（消除代码块极性翻转）；统一四大扫描器在 `--root` 目录不存在时返回退出码 `2`。
- **五插件技能 + 治理仓复盘技能路由对称化与工具链加固**：
  - 补齐 `repo-bootstrap-and-design`、`doc-truth-reconciler`、`agent-data-and-bench-guard` 与 `agent-daily-retrospective` YAML `Do NOT activate` 的双向对称互指；在 [`rules/AGENTS.md`](./plugins/agy-project-pilot/rules/AGENTS.md)（`2,494 / 2,500 B`）将 `python3 -c` 禁令前置覆盖单行探测并明确仓库根目录 `cd <repo> && python3 -m unittest discover -s tests` 复现规范；在 [`stage_and_grade.py`](./evals/stage_and_grade.py) 识别 `ask_question` 挂起终态与 `:L\d+` 行号引用；在 [`build-portable-skills.py`](./scripts/build-portable-skills.py) 中清理便携包内 Antigravity 内置技能引用并升级临时目录原子替换；在 [`preflight_check.py`](./plugins/agy-project-pilot/skills/repo-bootstrap-and-design/scripts/preflight_check.py) 中支持 `.agents/skills.json` 工作区技能发现；在 [`sync-global.sh`](./scripts/sync-global.sh) 增加并发互斥目录锁、在 `.githooks/*` 增加沙箱可写性探测；全量对齐 `docs/*` 长文档至 `v0.7.1` 账实真值。

---

## [0.7.0] - 2026-12-07

### 新增 (Added)
- **面向一类问题的系统性方案与根因修复设计技能 [`systemic-design-and-remediation`](./plugins/agy-project-pilot/skills/systemic-design-and-remediation/SKILL.md)**（配套反打地鼠手册 [`anti-bandaid-patterns-and-cases.md`](./plugins/agy-project-pilot/skills/systemic-design-and-remediation/references/anti-bandaid-patterns-and-cases.md)）：
  - 基于跨两仓真实修复实证（`security-agent` 严格 `fix:` 单点补丁率 `66.7%`，`security-guard` 单点与返工占比 `54.5%`），采用**「常驻微门禁 + 按需 6 道硬关卡」双层联动架构**：在 `rules/AGENTS.md`（`2,481 / 2,500 B`）压入生产者契约不变量与同源对称清扫微门禁，并在技能层建立 **6-Gate 协议**（改动定级与等价类升维防过度工程、源头不变量归位、同源兄弟与对称逆路径必查台账、双层确定性与反魔法阈值悬崖、分支熵减与二阶副作用门禁、三维等价类验证矩阵）及六大伪装补丁红队自检清单，同步导出至顶层跨 Agent 便携包 `skills/`。
- **治理仓工作区级每日遥测与坏味道自进化技能 [`agent-daily-retrospective`](./ops/skills/agent-daily-retrospective/SKILL.md)**（通过 [`.agents/skills.json`](./.agents/skills.json) 仅在本仓及绑定定时任务生效，业务仓 `0` 常驻开销）：
  - 新增零第三方依赖增量遥测聚合与异常切片器 [`daily_agent_telemetry.py`](./ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py) 与诊断量表 [`diagnostic-rubric.md`](./ops/skills/agent-daily-retrospective/references/diagnostic-rubric.md)，支持 `--since-last-run` 原子水位线补齐、父子 Subagent 归树、`/compact` 摘要头去噪、五类高摩擦坏味道自动切片与当日活跃仓库 Git `fix:` 脉搏扫描，动态输出至当前工作区 `reports/daily/<YYYY-MM-DD>.md`。
- **确定性门禁扩展至 `37 / 37 (100.0%)`**：新增 `S11`（反单点修补 6 关卡与微门禁不变量）与 `H26`（增量水位线、父子归树、`/compact` 去噪与坏味道切片校验）。

### 修复与加固 (Fixed & Hardened)
- **沙箱同源 `EPERM` 零重试边界泛化与触发盲区补齐**（由首份全机 24h 真机遥测日报驱动闭环）：
  - [`rules/AGENTS.md`](./plugins/agy-project-pilot/rules/AGENTS.md)：将沙箱 `Operation not permitted` 零重试禁令泛化覆盖整个 `.git/*` 写操作家族（如 `FETCH_HEAD` / `ORIG_HEAD` / `index.lock`）与工作区外路径，杜绝换其他同源 `git` 写子命令连环碰壁；
  - [`repo-bootstrap-and-design`](./plugins/agy-project-pilot/skills/repo-bootstrap-and-design/SKILL.md) & [`agent-data-and-bench-guard`](./plugins/agy-agent-guard/skills/agent-data-and-bench-guard/SKILL.md)：补齐“初始化新仓库 / 从零设计项目结构”与“批量数据审计台账与确定性证据契约”中文口语触发词；
  - [`analyze_transcript.py`](./scripts/analyze_transcript.py) & [`daily_agent_telemetry.py`](./ops/skills/agent-daily-retrospective/scripts/daily_agent_telemetry.py)：消除 `read_file` 读取含报错样例测试文件及 `[PASS]` 汇总行引发的命令失败 / `EPERM` 假阳性计数。

---

## [0.6.0] - 2026-12-06

### 破坏性变更与升级指南 (Breaking Changes & Upgrade Guide)
- **单插件重构为双领域插件（`plugins/agy-project-pilot` + `plugins/agy-agent-guard`）**：
  - 原仓库根目录单插件清单已迁移至 `plugins/` 双插件结构；原 `agy-project-pilot` 建仓技能重命名为职责更清晰的 [`repo-bootstrap-and-design`](./plugins/agy-project-pilot/skills/repo-bootstrap-and-design/SKILL.md)，Agent 垂直守卫技能 `agent-data-and-bench-guard` 独立至 `0` 常驻字节负担的 [`plugins/agy-agent-guard/`](./plugins/agy-agent-guard/README.md)。
  - **本机升级命令**：执行 `./scripts/sync-global.sh`（或通过 `./scripts/release.sh` 自动触发）即可将两个插件同步至 `~/.gemini/config/plugins/{agy-project-pilot,agy-agent-guard}`。若旧版曾手工挂载其他路径，清理残留旧软链即可。

### 新增 (Added)
- **代码健康度与单测含金量审计技能 [`code-health-auditor`](./plugins/agy-project-pilot/skills/code-health-auditor/SKILL.md)**（配套方法论见 [code-health-methodology.md](./docs/code-health-methodology.md)）：
  - **第一性原理分工架构**：以 **`<= 600` 行零依赖风险测绘仪 [`code_health_scan.py`](./plugins/agy-project-pilot/skills/code-health-auditor/scripts/code_health_scan.py)** 负责全局结构计算（模块依赖扇入 `Ca` / 扇出 `Ce` / 不稳定度 `I`、Tarjan 最短循环依赖环、`90 天 Git 修改频次 × Sonar 嵌套认知复杂度` 演化热点与隐式共改文件对、`Prod ↔ Test` 直接结对卡、以及 `11` 类零误报确定性红线守卫），复用宿主原生工具链（`ruff` / `tsc` / `go vet` / `cargo check` / 测试运行器），并驱动 Agent 按 **`core_hub`（高频核心枢纽）+ `stateful_boundary`（有状态/并发/IO 边界）** 双通道必读队列执行防偷懒成对语义精读。
  - **精确工程指标 + 直白开发者释义双显规范**：在保留精确指标（`Ca`, `Ce`, `I`, `cog`, `churn`, `INDIRECT_ONLY`）的同时紧跟直白工程含义解释，并在真实外部仓库试跑中将机械告警噪音压降 **`-89.7%`**（`194 -> 20`），精准揪出跨模块契约错位与假阳性单测。
- **跨 Agent 标准独立便携技能包 [`skills/`](./skills/README.md) 与自动构建门禁 [`build-portable-skills.py`](./scripts/build-portable-skills.py)**：
  - 以 `plugins/*` 为唯一维护源，一键自动导出兼容 `~/.agents/skills/`、`npx skills add`、Claude Code、Codex、Cursor、Gemini CLI 的 4 个独立技能包，并通过 `S10` 校验字节级一致性、可执行权限与本机部署隔离（本机绝不自动写入 `~/.agents/skills/`，杜绝双份重复挂载）。
- **第 9 道顶层全盲评测题（`case-09-code-health-audit` / `ws_09`）与 [`v0.6.0` 评测报告](./evals/reports/v0.6.0-dual-plugin-and-code-health.md)**：
  - 离线确定性门禁扩展至 **`35 / 35 (100%)`**；9 道顶层独立会话全盲评测（`ws_01`～`ws_09`）达成 **`9 / 9` 题、`41 / 41 (100.0%)` 检查项全绿**。

### 修复与加固 (Fixed & Hardened)
- **发版与评测退出码闭环**：修复 [`evals/test_plugin_and_scripts.py`](./evals/test_plugin_and_scripts.py) 与 [`evals/stage_and_grade.py`](./evals/stage_and_grade.py) 在断言失败时仍返回退出码 `0` 的静默放行隐患；为 [`scripts/release.sh`](./scripts/release.sh) 补齐 `refs/tags/` 精确校验、`CHANGELOG.md` 对应版本章节前置强校验与异常 `EXIT` 自动回滚陷阱；为 [`scripts/sync-global.sh`](./scripts/sync-global.sh) 升级双目录原子重命名替换。
- **扫描器抗干扰与自检净化**：
  - `code_health_scan.py`：改为基于 Python AST 标识符与 JS/TS 掩码词法提取有状态边界信号（消除字符串字面量/正则自身的误命中），修正 JS 注释内测试代码的误扫，并将 `Ca=0` 的纯高频脚本拆分为 `churn_hotspot` / `churn+boundary` 通道；
  - `doc_truth_scan.py`：为 `CHANGELOG.md` 类按版追加档案豁免 `stale_l3_doc` 与 `blame_append_only_skew` 误报，并将 `TODO(confirm)` 等批注词干加入占位符白名单；
  - `preflight_check.py` & `analyze_transcript.py`：忽略 `_runs` 评测沙箱目录干扰，收紧全局已安装技能路径的用户主目录锚定匹配。

---

## [0.5.0] - 2026-12-05 (`tag: v0.5.0`, commit `9536913`)

### 新增 (Added)
- **面向 Agent 的数据契约与盲测防泄题技能 `agent-data-and-bench-guard`**：提炼“机器批处理走 JSONL + Agent 按行精读走 `<80` 行 YAML Frontmatter Markdown”双层数据契约、因果优先级切片与行号/省略标记同步（`Law 3b`）、动态反引号围栏（`max(3, k+1)`）、盲测单向投影去答案后缀（保护 `#368 0x7ffd...` 崩溃栈帧）及软链防误删六大工程规范，配套零依赖扫描器 `agent_data_bench_scan.py`。
- **零误报干净对照组基准（`H21`）与 8 题顶层全盲评测（`ws_01`～`ws_08`）**：离线门禁扩展至 `30 / 30 (100%)`，顶层独立会话全盲评测达成 `8 / 8` 题、`36 / 36 (100%)` 满分（详见 [v0.5.0 评测报告](./evals/reports/v0.5.0-data-and-bench-guard.md)）。

### 优化 (Changed)
- **常驻规则与子技能列表解耦**：常驻 `rules/AGENTS.md`（`2,271 B`）不再硬编码具体子技能名称，改为通用 `<skills>` 触发门禁路由，保证后续扩展新技能无需膨胀常驻上下文。

---

## [0.4.1] - 2026-12-03 (`tag: v0.4.1`, commit `0edbb6b`)

### 修复与校准 (Fixed)
- **消除隐藏评测目录工具盲区**：将盲测工作区从隐藏目录 `evals/.runs/` 迁移至显式 `evals/_runs/ws_01..ws_07`（运行台账隔离至 `evals/.run_ledgers/`），消除 `rg` / `find` 默认跳过点目录引发的多余探测步数。
- **小改动免仪式收口与同批次全量校准**：收紧 1–2 文件常量/配置微调时多余的 `ls` / `git status` / `py_compile` 调用，完成全量 `7 / 7` 题同批次顶层会话 `29 / 29 (100%)` 校准，并建立跨版本量化总账 [version-evolution-benchmarks.md](./docs/version-evolution-benchmarks.md)。

---

## [0.4.0] - 2026-12-03 (`tag: v0.4.0`, commit `9f8b2e6`)

### 优化与重构 (Changed)
- **第一性原理去重瘦身**：剥离与宿主内置提示词及内置技能（`antigravity-guide`、`agy-customizations`）重叠的冗余说明，常驻 `rules/AGENTS.md` 从 `4,462 B` 压降至 **`2,223 B`（`-50.2%`）**。
- **消除项目 `AGENTS.md` 双重拷贝**：重构 `init_agy_project.py`，项目级 `<repo>/AGENTS.md` 仅输出本仓目录地图、实测快跑命令与子进程 `PATH`，不再重复抄写全局常驻规则。
- **扫描器 `hard_errors` 与 `advisories` 分层**：校准 `doc_truth_scan.py` 确定性硬错误与语义阅读提醒边界，杜绝为消告警而制造无意义的凑提交修改（详见 [v0.4.0 评测报告](./evals/reports/v0.4.0-first-principles-audit.md)）。

---

## [0.3.0] - 2026-12-03 (`tag: v0.3.0`, commit `5143b42`)

### 新增 (Added)
- **基于 194 段跨仓真实会话实证复盘（[agentic-coding-empirical-report.md](./docs/agentic-coding-empirical-report.md)）落地三大防呆机制**：
  - 提交前次生副作用三查（状态/配额守恒、异常终止分支默认拒绝 `False`、ID/路径映射无碰撞）；
  - `preflight_check.py` 实测 `.venv` 沙盒 `Operation not permitted`（`EPERM`）状态并建立零盲目包装重试熔断；
  - `doc_truth_scan.py --sync-toc` 为 `>= 40 KB` 长文档自动维护首屏 `L1-L50` 章节行号导航表。
- **官方顶层会话盲测运行器**：`evals/stage_and_grade.py` 接入宿主 `ConversationService` HTTP API，消除子代理嵌套评测偏差（详见 [v0.3.0 评测报告](./evals/reports/v0.3.0-field-calibration.md)）。

---

## [0.2.0] - 2026-12-01 (`tag: v0.2.0`, commit `64dd3dc`)

### 新增 (Added)
- **全仓五层文档账实核对技能 `doc-truth-reconciler` 与扫描器 `doc_truth_scan.py`**：自动交叉核对源码 AST 符号、CLI 参数、文件路径、行号锚点与 Git 提交滞后度，确立“已替代旧方案原地覆写 / 未开发规划标 `[设计预留 / 待实装]` / 疑似漏写代码保留并上报人工拍板”三分裁决法（详见 [v0.2.0 评测报告](./evals/reports/v0.2.0-doc-reconciler.md)）。

---

## [0.1.0] - 2026-11-30 (`tag: v0.1.0`, commit `cbb1d35`)

### 新增 (Added)
- **101 段生产轨迹经验沉淀**：补齐非登录子进程 `PATH` 缺口自动检测与注入、`0 -> 1` 五阶段系统设计与功能后置偏差复核手册、前端产品级 UI 与高基数图可视化规范、根因共性抽象模板及多会话 Git 安全操作守则（详见 [v0.1.0 评测报告](./evals/reports/v0.1.0-field-upgrade.md)）。

---

## [0.0.2] - 2026-11-28 (`tag: v0.0.2`, commit `ef0ea41`)

### 修复与校准 (Fixed)
- **定量路由门禁与多栈探测补齐**：明确 `> 6` 文件只读调研分流至 `research` 子代理、需求澄清阶段严禁抢跑初始化脚本，并为 `preflight_check.py` / `init_agy_project.py` 补齐 `pnpm` Monorepo 子包、纯标准库 `unittest` 与 `Makefile` / `Justfile` 目标探测，6 题盲测提升至 `22 / 22 (100%)`（详见 [v0.0.2 评测报告](./evals/reports/v0.0.2-regression.md)）。

---

## [0.0.1] - 2026-11-28 (`tag: v0.0.1`, commit `bf70467`)

### 新增 (Added)
- **初始基线发布**：建立首版全局工程领航插件、环境探针 `preflight_check.py`、项目初始化脚手架 `init_agy_project.py`、会话遥测分析器 `analyze_transcript.py` 与自动化评测基准套件（详见 [v0.0.1 基线报告](./evals/reports/v0.0.1-baseline.md)）。
