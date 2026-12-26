# Babel Agent OS × ADPS × Embabel 企业级执行增强 PRD

> 文档类型：产品与架构规划，只读调研结论，不包含本轮代码实现
> 状态：Draft for Review
> 生成时间：2026-08-08 10:48（Asia/Shanghai）
> 当前代码基线：babel-agent-os-api commit fc3aac4
> ADPS 研究口径：官网 Pattern Catalog v0.3，Public review draft，2026-07-13
> ADPS 案例口径：Case Registry v0.6，Public review draft，2026-08-02
> Embabel 研究口径：GitHub v1.0.0，2026-07-20；在线指南采用 1.0.0-RC1-SNAPSHOT 交叉核验
> 适用范围：Agent、Workflow、Spec-to-Graph、Code-first、Tool、CLI、Multi-Agent、Trace、Skill/Workflow 发布治理

## 0. 执行摘要

本 PRD 的核心结论是：

**不要把 ADPS 或 Embabel 当成需要直接嵌入 Agent OS 的第二套运行框架。应把 ADPS 作为设计词汇、编译规范和发布校验框架，把 Embabel 的 Goal / Action / Condition / Blackboard / Replan 思想适配到现有 Python + LangGraph 技术栈中，建设 Agent OS 自己的“企业执行内核”。**

该内核要解决的不是“Agent 会不会调用工具”，而是以下企业级问题：

1. Agent 是否理解了一个可验证的业务目标，而不只是收到一段提示词。
2. 精确业务值是否来自权威工具与收据，而不是被模型重新生成。
3. 执行顺序、依赖、审批点和恢复点是否由程序状态机控制。
4. 所有写操作是否有权限、幂等、前置校验、后置验证和补偿边界。
5. 服务重启、重复事件、审批延迟、网络超时后是否可以安全恢复。
6. “工具返回成功”是否经过外部读回或业务验收，而不是直接当成任务完成。
7. 多 Agent 的交接是否传递结构化产物、证据和机械状态，而不是整段聊天历史。
8. Workflow、Skill 和 Agent 能力是否经过证据运行与责任人认证后才进入生产。

建议采用以下总原则：

> 模型负责语义理解、候选计划、内容生成与受限判断；程序负责机械状态、权限、调度、审批、幂等、收据、验收、审计与恢复。

目标形态：

~~~text
自然语言 / SOP / Code-first 项目
  -> Goal Contract 与 Typed IR
  -> Planner Router
  -> 可验证 DAG / 受限规划岛
  -> Policy + Approval + Durable State
  -> Enterprise Tool Broker
  -> Action Receipt
  -> External Acceptance Probe
  -> Failure Journal / Capability Certification
~~~

## 1. 背景与问题定义

### 1.1 当前 Agent OS 已具备的优势

当前项目已经拥有较完整的设计与执行骨架：

- Code-first 主入口可完成持久化访谈、代码生成、单测、真实 CLI 样例验收、用户试运行、反馈修复和人工确认。
- Spec-to-Graph 后端保留严格分阶段的 requirement、capability、execution detail、compiler、validator 编译链。
- Workflow 已覆盖模型、工具、代码、HTTP、知识库、条件、循环、变量、文档与图像等节点，并具备图结构校验。
- Agent Runtime 已有 LangChain middleware、模型调用次数限制、工具异常转换、摘要和 checkpointer 扩展面。
- Tool Provider 已统一承载 API、MCP、CLI 等来源，CLI Runtime 已具备较好的权限和审计语义。
- Workflow 已有 Result、Node Debug Record、Graph Version、Run Trace、Trace Event、Usage 等持久化基础。
- Multi-Agent 已支持 workflow、supervisor、hierarchical、swarm 等拓扑，并对已发布服务做版本指纹约束。

这意味着本项目无需推倒重来，也不应迁移到另一套语言或运行框架。

### 1.2 当前企业执行缺口

代码审计确认，当前主要缺口是：

- 普通 Workflow 仍是进程内 LangGraph 执行，编译时未接入持久化 checkpointer，无法形成通用 pause / resume。
- 当前正式 NodeType 中没有持久化 Approval 节点；历史规范中曾描述 human_in_loop，但当前源码已移除，不能视为现有能力。
- NodeResult 主要表达 running / succeeded / failed、输入、输出、延迟和错误，缺少业务 Outcome、Evidence、Action Receipt、Retry Decision 与 Compensation。
- Agent 的 review_config 主要是输入关键字拦截与输出文本替换，不等于企业权限、业务审批或副作用治理。
- API、MCP、CLI、HTTP、Code 的风险控制不统一；CLI 权限较完整，但尚未进入 Agent 与 Workflow 的统一调用链。
- HTTP 与 API 调用缺少统一 timeout、SSRF、幂等、重试、审计和回读验证。
- Code Node 允许 Python exec，当前不是强隔离执行环境。
- 多 Agent 当前的 result_recorded 只能证明返回了结果，不能证明结果满足业务验收条件。
- 已有 Trace 可以记录运行事件，但尚未形成跨 Agent、Workflow、Tool、Approval、Receipt、Acceptance 的统一 Trace Contract。
- 缺少 Eval Case、Golden Set、Outcome Score、Policy Decision、Approval Record、Action Attempt、Failure Journal、Capability Certification 等正式领域模型。

### 1.3 本 PRD 要解决的核心问题

本 PRD 规划一个兼容现有产品的企业执行增强层，使 Agent OS 从：

> “可以生成、编排和调用”

升级为：

> “可以在明确权限与证据边界内执行、恢复、验证、审计，并证明业务目标真的完成”。

## 2. 目标、非目标与成功定义

### 2.1 产品目标

1. 为 Agent、Workflow、Structured Service 建立统一 Enterprise Execution Profile。
2. 建立 Goal、Context、Evidence、Decision、Action、Trace、Acceptance 等结构化契约。
3. 建立 Narrative、Mechanical、Task 三类状态平面，禁止模型改写精确业务状态。
4. 建立跨 API / MCP / CLI / HTTP / Code / Built-in 的统一 Enterprise Tool Broker。
5. 建立持久化执行状态机、Approval Task、外部事件等待、服务重启恢复和幂等执行。
6. 建立外部验收、结果评测、失败返工、补偿和能力认证闭环。
7. 为严格交易、内容生成、研究探索和多 Agent 协作提供不同的规划模式。
8. 在不破坏现有 Workflow 的前提下，以增量 Profile 和发布门逐步迁移。

### 2.2 非目标

- 本轮不修改业务代码、数据库或前端。
- 不把 Agent OS 重写为 Java / Kotlin，也不替换现有 Python + LangGraph 主链。
- 不把 ADPS 34 个模式全部做成画布节点。
- 不把 Embabel Experimental 模块作为生产依赖。
- 不默认开放全平台 Open Mode 或让 LLM 自由组合生产写操作。
- 不保存模型隐藏思维链；只保存结构化决策摘要、证据引用和执行元数据。
- 不承诺仅靠模型评审即可达到合规、事务或业务正确性。
- 不把工具 HTTP 200、模型自报成功或节点 succeeded 直接等同于业务完成。
- 不在 P0 引入去中心化 Choreography。

### 2.3 企业级成功定义

一个 execution 或 hybrid 类型的运行，只有同时满足以下条件才能进入 completed：

- Goal Contract 的所有硬性成功条件已通过。
- 所有受保护参数均能追溯到用户输入、系统事实或工具收据。
- 所有写操作均通过权限与风险策略，并具备可验证的 Action Receipt。
- 必要审批已经完成，且审批后重新校验的环境与计划仍然有效。
- 外部 Acceptance Probe 已确认权威系统中的真实结果。
- Trace Contract 必需事件完整，敏感字段已脱敏。
- 不存在未补偿的部分写入、未解决的冲突或过期机械状态。

### 2.4 目标用户与核心场景

| 角色 | 核心诉求 |
| --- | --- |
| Workflow / Agent 设计者 | 用可视化配置与 Code-first 把 SOP 编译为可发布能力，不必手写治理代码 |
| 业务操作员 | 知道 Agent 当前做到了哪一步、为什么等待、最终结果是否真的生效 |
| 审批人 | 在批准前看到对象、字段差异、来源、风险、可回滚性和政策依据 |
| 平台管理员 | 管理 Tool 权限、风险、租户、预算、认证和 kill switch |
| 安全与审计人员 | 从业务结果追溯到 Goal、计划、审批、工具、收据、证据和责任人 |
| 能力维护者 | 在工具、模型、政策或 schema 变化后识别失效资产并重新认证 |

核心场景：

1. 严格交易：报销、采购、入职、权限变更、工单执行。
2. 长任务：等待审批、外部事件或异步系统处理后恢复。
3. 内容与研究：并行探索、生成、独立评审、证据与引用。
4. 多 Agent 交付：上游产物通过验收后才解锁下游。
5. 能力生命周期：从试验、候选、认证到失效、暂停和退役。

## 3. 调研方法、证据等级与版本边界

### 3.1 资料范围

本次调研只使用官方或第一方资料：

- [ADPS 官网](https://adpsagent.com/)
- [ADPS Pattern Catalog v0.3](https://adpsagent.com/patterns/)
- [ADPS Case Registry](https://adpsagent.com/cases/)
- [ADPS Concept Registry](https://adpsagent.com/concepts/)
- [ADPS 官方模式仓库](https://github.com/huangjia2019/agent-design-patterns)
- [ADPS 论文 arXiv:2605.13850](https://arxiv.org/abs/2605.13850)
- [Embabel Agent 官方仓库](https://github.com/embabel/embabel-agent)
- [Embabel v1.0.0 Release](https://github.com/embabel/embabel-agent/releases/tag/v1.0.0)
- [Embabel 固定版模块状态](https://github.com/embabel/embabel-agent/blob/v1.0.0/embabel-agent-docs/src/main/asciidoc/modules/page.adoc)
- [Embabel v1.0.0 API Evolution](https://github.com/embabel/embabel-agent/blob/v1.0.0/embabel-agent-docs/src/main/asciidoc/reference/api-evolution/page.adoc)
- 当前本地 Agent OS 代码与现有规范。

### 3.2 ADPS 证据边界

ADPS 官网 v0.3 明确是 Public review draft，定义的是共享架构词汇与评审框架，不认证产品、实现或组织成熟度。案例库同样是贡献者披露材料，发布不等于独立审计或产品认证。

因此本 PRD 将 ADPS 用作：

- 设计检查表；
- 模式选择语言；
- 编译和发布契约；
- 案例启发。

不会把 ADPS 页面中的解释性指标当作行业基准，也不会声称 Agent OS 因采用这些模式而自动获得企业认证。

### 3.3 ADPS 版本漂移处理

官网 v0.3、论文 v2 与 GitHub README 的部分坐标并未完全同步。例如：

- 官网将 P3 Progressive Discovery 放在 Perception × Loop，旧论文或旧 README 曾放在 Orchestrate。
- 官网将 M1 Hierarchical Retention 放在 Memory × Hierarchy，旧材料曾放在 Route。
- 官网 Catalog 当前口径是 28 core + 6 extensions / candidates = 34。

本 PRD 固定以官网 Pattern Catalog v0.3、2026-07-13 为主口径。模式坐标只保存在可升级元数据中，不做不可变数据库枚举。

### 3.4 Embabel 证据边界

Embabel 最新稳定版为 v1.0.0，但官方模块存在成熟度分层：

- Stable：核心 API、Code、MCP Server、OpenAI、Shell、RAG Core / Lucene 与主要 Starter。
- Incubating：共享 Domain、A2A、ONNX、Tika、Neo4j / pgvector / DICE、测试支持等。
- Experimental：Eval、Remote Actions、Agent Skills、可序列化 Agent Spec、Discord 等。

Experimental 官方不建议生产使用，并可能无替代删除；Incubating 也可能在 minor release 出现破坏性变化。固定 v1.0.0 Tag 内仍存在部分文档漂移，因此任何未来 Sidecar 集成都必须锁定版本并做独立 Spike。

## 4. ADPS 模式研究与 Agent OS 映射

### 4.1 7 × 6 核心矩阵

| 认知功能 | Chain | Route | Parallel | Orchestrate | Loop | Hierarchy |
| --- | --- | --- | --- | --- | --- | --- |
| Perception | P2 Semantic Compaction | P1 Context Triage | P4 Multi-Modal Fusion | — | P3 Progressive Discovery | — |
| Memory | M2 RAG | — | — | M3 Progress Tracking | M4 Failure Journals | M1 Hierarchical Retention |
| Reasoning | R1 Chain-of-Thought | R2 Complexity Routing | R3 Parallel Exploration | — | R4 Iterative Hypothesis Testing | — |
| Action | A3 Prompt Chaining | A1 Tool Dispatch | — | A2 Plan-and-Execute | — | A4 Guardrail Sandwich |
| Reflection | F1 Generator-Critic | F2 Skill Package | — | — | F4 Self-Heal Loop | F3 Experience Replay |
| Collaboration | C4 Handoff Chain | — | C2 Fan-out / Gather | — | C3 Adversarial Review | C1 Hierarchical Delegation |
| Governance | G3 Progressive Commitment | G1 Approval Gate | — | G4 Observability Harness | — | G2 Blast-Radius Control |

六个扩展或候选规范为 M5 Procedural Memory、R5 Talker-Reasoner、A5 Minimal Tool Set、C5 Sub-Agent Isolation、G5 Hooks Pipeline、C6 Choreography。

### 4.2 五类工程契约

| 契约 | 企业问题 | Agent OS 规划落点 |
| --- | --- | --- |
| Context Contract | 什么进入上下文，什么只保留句柄，什么禁止进入 | Agent Runtime middleware、Code-first Requirement、Start 节点 |
| Evidence Contract | 证据的来源、版本、范围、时效、引用和权限是什么 | RAG、Artifact Ledger、Outcome Evaluator |
| Decision Contract | 模型判断如何变成可校验的 Route / Plan / Review 结构 | Question Classifier、Planner Router、Decision Record |
| Action Contract | 工具参数、权限、审批、幂等、回滚和验证如何约束 | Tool Registry、Enterprise Tool Broker、Action 节点 |
| Trace Contract | LLM、工具、交接、审批、状态与业务结果如何串在同一 Trace | RunTrace、TraceEvent、Usage、Approval、Receipt、Probe |

本 PRD 另外增加 Goal Contract 与 Acceptance Contract，用于补齐“为什么执行”和“什么才算完成”。

### 4.3 完整 34 模式规划

#### Perception

| 模式 | Agent OS 结合方式 | 优先级 |
| --- | --- | --- |
| P1 Context Triage | Start / Agent 执行前按 tenant、goal、policy、evidence handle 分层装配上下文 | P0 |
| P2 Semantic Compaction | 长任务压缩时保留目标、禁令、机械状态引用、错误、否决路径与摘要 lineage | P1 |
| P3 Progressive Discovery | 知识库、代码库、文档采用广扫、精读、深挖的受预算检索循环 | P1 |
| P4 Multi-Modal Fusion | 文档、图片、表格、日志并行解析，合成带来源的 EvidenceBundle | 条件启用 |

#### Memory

| 模式 | Agent OS 结合方式 | 优先级 |
| --- | --- | --- |
| M1 Hierarchical Retention | Memory 按 org / tenant / project / user / session / turn 分层，并定义冷热、晋升、过期和删除 | P1 |
| M2 RAG Pipeline | 现有知识库增加权限、版本、时效、反证、原文位置和 RetrievalTrace | P0 / 已有增强 |
| M3 Progress Tracking | Run 增加 Goal、Plan Revision、StateRef、Checkpoint、Resume Cursor、Receipt | P0 |
| M4 Failure Journals | 区分失败事实、候选诊断、已验证经验；模型诊断不能直接进入长期规则 | P1 |
| M5 Procedural Memory | 将验证通过的 Workflow / Skill 资产化、版本化，依赖变化触发重新认证 | P1 |

#### Reasoning

| 模式 | Agent OS 结合方式 | 优先级 |
| --- | --- | --- |
| R1 Chain-of-Thought | 记录结构化 Decision、EvidenceRef 与模型元数据，不记录隐藏思维链 | P0 |
| R2 Complexity-Based Routing | 同时路由模型、effort、预算、规划模式、审批和多 Agent | P0 |
| R3 Parallel Exploration | 用独立候选、统一证据契约和冲突解析增强现有模型对比 | 条件启用 |
| R4 Iterative Hypothesis Testing | 诊断采用假设、证据、修订和收敛上限 | P1 |
| R5 Talker-Reasoner | 前台 Talker 负责状态沟通，后台 Reasoner 处理深任务，共享结构化 belief state | 后期 |

#### Action

| 模式 | Agent OS 结合方式 | 优先级 |
| --- | --- | --- |
| A1 Tool Dispatch | Registry 增加 effect、risk、fresh-state、approval、quota、rollback、parallel-safe 等元数据 | P0 |
| A2 Plan-and-Execute | Spec-to-Graph 输出可验证 DAG；计划成为版本资产；只允许受控局部重规划 | P0 |
| A3 Prompt Chaining | 继续复用现有线性节点，但节点间传 Typed Artifact，不只传自由文本 | P0 / 已有增强 |
| A4 Guardrail Sandwich | Tool / HTTP / Code / CLI 统一执行 Pre-check、Execute、Post-check | P0 |
| A5 Minimal Tool Set | 每个 Goal 和步骤只暴露当前允许的工具，低频工具按需发现 | P0 |

#### Reflection

| 模式 | Agent OS 结合方式 | 优先级 |
| --- | --- | --- |
| F1 Generator-Critic | 用于报告、方案、结构化编译等主观质量任务；确定性条件直接程序校验 | P1 |
| F2 Skill Package | SkillOps 增加 golden cases、认证状态、tested_with、失效与回滚 | P1 |
| F3 Experience Replay | 检索已验证轨迹摘要，不把原始运行全量注入上下文 | 后期 |
| F4 Self-Heal Loop | 仅在存在确定失败信号时自动诊断、修复、独立验证与断路 | P1 |

#### Collaboration

| 模式 | Agent OS 结合方式 | 优先级 |
| --- | --- | --- |
| C1 Hierarchical Delegation | Supervisor 持有根 Goal；Worker 独立执行并返回 ArtifactEnvelope | 条件启用 |
| C2 Fan-out / Gather | 仅并行无依赖分支；Gather 负责去重、冲突解析、跨切片检查与归因 | 条件启用 |
| C3 Adversarial Review | 高风险判断使用独立生成者、批评者与裁决者，不能只换角色提示词 | 条件启用 |
| C4 Handoff Chain | Agent / Workflow 交接使用 HandoffPacket，不传完整聊天轨迹 | P1 |
| C5 Sub-Agent Isolation | 子 Agent 独立上下文、工具、权限、预算、工作区和失败边界 | P1 |
| C6 Choreography | 仅在中央编排确实成为跨团队瓶颈后评估 | 暂缓 |

#### Governance

| 模式 | Agent OS 结合方式 | 优先级 |
| --- | --- | --- |
| G1 Approval Gate | Deny / Allow / Ask；审批是持久等待、可恢复和可审计的业务状态 | P0 |
| G2 Blast-Radius Control | 限制能力范围、执行隔离、调用配额、预算、kill switch 与补偿范围 | P0 |
| G3 Progressive Commitment | 按 Shadow、Recommend、Reversible Write、Full Autonomy 逐级授权 | P1 |
| G4 Observability Harness | Trace 串联 Goal、Plan、Node、Agent、Tool、Approval、Receipt、Probe 与 Outcome | P0 |
| G5 Hooks Pipeline | Session、Prompt、PreTool、PostTool、PreCompact、Stop 等确定性中间件 | P0 |

### 4.4 ADPS 对本项目最有价值的案例机制

#### 企业 SaaS Execution Agent

[官方案例](https://adpsagent.com/cases/liangbo-execution-agent/)揭示了一个核心失败：Agent 能选对工具，却可能改写或错绑上一次调用返回的业务 ID。

本项目应吸收：

- Narrative / Mechanical / Task 三状态平面。
- 路径未知时允许受限 ReAct；依赖确定后切换到 DAG。
- 敏感节点进入 durable waiting；审批后重新加载状态、复核前置条件再恢复。
- ID、金额、租户、版本、审批号只从 Tool Receipt 注入。
- Activity Timeline 串联模型、工具、状态、延迟、成本和收据。

#### GIS 发布与外部验收

[官方案例](https://adpsagent.com/cases/xuanxu-gis-agent/)说明接口成功不等于用户端可用，HTTP 200 也可能承载错误正文。

本项目应吸收：

- End 节点不能只看上游 success。
- 稳定 SOP 应尽量转成经过认证的确定性执行路径，不要求每次调用 LLM。
- 发布后使用权威外部读回、文件检查、截图、查询接口等 Acceptance Probe。
- 能力经过 draft → candidate → active；代码、schema、规则或依赖变化后失效。

#### Typed IR 与结构化写回

[官方案例](https://adpsagent.com/cases/ark-mbse-agent/)将自然语言逐步编译为 Typed IR 与 WriteSet，并在写回前检查作用域、类型、引用闭包和真实状态变化。

本项目应吸收：

- Code-first / Spec-to-Graph 不直接从自然语言跳到可执行图。
- 中间存在 Goal、Requirement、Action、Condition、Plan、WriteSet 等 Typed IR。
- 终态区分 APPLIED、APPLIED_WITH_WARNINGS、BLOCKED、NOOP。
- 信息不足时恢复同一个 PendingOperation，而不是重新创建任务。

## 5. Embabel 可借鉴能力

### 5.1 核心运行模型

Embabel 的核心模型可以抽象为：

~~~text
Typed Domain Objects
  -> Blackboard World State
  -> Actions + Preconditions + Effects
  -> Goal Predicate
  -> Planner
  -> Execute One Action
  -> Observe Result
  -> Replan
~~~

关键机制：

- Action 参数类型形成前置条件，返回类型形成效果。
- Condition 应无副作用，因为可能被反复计算。
- 默认 GOAP Planner 使用 A* 搜索，并在每个 Action 后重新规划。
- Utility Planner 以价值与成本选择当前动作。
- Supervisor Planner 由 LLM 选择序列，官方明确它是非确定性模式，不适合严格可审计顺序。
- Blackboard 按类型保存对象，采用追加新版本而不是原地修改。
- Process 具备 RUNNING、COMPLETED、FAILED、TERMINATED、KILLED、STUCK、WAITING、PAUSED 等状态。
- State / WaitFor 支持分支、循环和人机协作等待。
- ToolCallContext 可传递 tenant、correlation、auth 等不进入 LLM JSON Schema 的上下文。
- Focused、Closed、Open 三种调用模式提供不同自治范围。

官方参考：

- [Embabel Concepts](https://github.com/embabel/embabel-agent/blob/v1.0.0/embabel-agent-docs/src/main/asciidoc/overview/concepts.adoc)
- [Flow / Blackboard / Context](https://github.com/embabel/embabel-agent/blob/v1.0.0/embabel-agent-docs/src/main/asciidoc/reference/flow/page.adoc)
- [Planners](https://github.com/embabel/embabel-agent/blob/v1.0.0/embabel-agent-docs/src/main/asciidoc/reference/planners/page.adoc)
- [States](https://github.com/embabel/embabel-agent/blob/v1.0.0/embabel-agent-docs/src/main/asciidoc/reference/states/page.adoc)
- [Invoking Agents](https://github.com/embabel/embabel-agent/blob/v1.0.0/embabel-agent-docs/src/main/asciidoc/reference/invoking/page.adoc)
- [Tools / ToolCallContext](https://github.com/embabel/embabel-agent/blob/v1.0.0/embabel-agent-docs/src/main/asciidoc/reference/tools/page.adoc)

### 5.2 建议直接借鉴

| Embabel 概念 | Agent OS 适配 |
| --- | --- |
| Goal | Goal Contract 与 success predicate |
| Action | 统一 Action Contract，覆盖 Tool / HTTP / Code / CLI / Agent / Workflow |
| Condition | 无副作用、可重复计算的 precondition / postcondition |
| Typed Domain Object | ArtifactEnvelope 与 MechanicalStateRef |
| Blackboard | 数据库持久化、追加式 Artifact Ledger |
| Execute then Replan | 每个受限 Action 后验证世界状态，再局部重规划 |
| AgentProcess | 统一 Run / Node / Attempt 生命周期 |
| Focused / Closed / Open | FIXED / BOUNDED / OPEN_SANDBOX 自治等级 |
| ToolCallContext | tenant、principal、correlation、auth reference 的带外上下文 |
| Budget / Termination | 最大步骤、Token、时间、成本、工具调用与 kill switch |

### 5.3 不应照搬

- 不迁移整个 Agent OS 到 JVM。
- 不用 Embabel 替代现有可视化 Workflow。
- 不使用默认内存 Blackboard 或 Process Repository 承载企业恢复。
- 不把 Supervisor Planner 用于严格交易链。
- 不默认并发执行所有可达 Action。
- 不在生产写入场景开启 Open Mode。
- 不把工具元数据中的 readOnly 当作真实权限系统。
- 不默认采集 Prompt、工具结果与完整 World State。
- 不依赖 Experimental 的 Eval、Remote Actions、Agent Spec、Agent Skills。
- 不在 P0 自动把 Agent OS 图编译成 Java Agent。

### 5.4 推荐融合方式：外层确定性工作流 + 内层受限规划岛

~~~mermaid
flowchart LR
    A["Agent OS Workflow / Structured Service"] --> B["Goal Contract"]
    B --> C{"Planner Router"}
    C -->|Strict write| D["Static DAG"]
    C -->|Certified actions| E["GOAP-style Planning Island"]
    C -->|Content / read only| F["Bounded Supervisor"]
    E --> G["Plan Preview"]
    F --> G
    D --> H["Policy / Approval"]
    G --> H
    H --> I["Enterprise Tool Broker"]
    I --> J["Receipt + External Verify"]
    J --> K{"Goal reached?"}
    K -->|No| C
    K -->|Yes| L["Completed"]
~~~

### 5.5 可选 Embabel Sidecar

当未来需要深度复用 Java / Spring 领域模型、事务与服务时，可以增加受限 Sidecar：

- Java 侧只用 Stable Core API 手写少量领域 Agent。
- 通过稳定 MCP Server 或 HTTP 暴露受限 Goal。
- Agent OS 保留 UI、目录、租户、权限、审批、运行台账和跨系统编排。
- Embabel 只负责 Java 领域内部 typed planning。
- 不使用 Experimental Remote Actions、Agent Spec 或 A2A 作为 P0 依赖。

Sidecar 属于 P3 可选验证，不是本 PRD 的主路线。

## 6. 当前 Agent OS 代码基线

### 6.1 对话 Agent

当前对话链会装配模型、工具、知识库、Workflow、Skill 和 Memory，再进入 AgentRuntime：

- 服务装配入口：internal/service/chat_service_service.py:915
- AgentConfig 扩展面：internal/core/agent/entities/agent_entity.py:51
- 默认 middleware：internal/core/agent/agents/agent_runtime.py:116
- create_agent 与 checkpointer：internal/core/agent/agents/agent_runtime.py:148
- 工具、Token、价格和结果事件：internal/core/agent/agents/agent_runtime.py:357

适合增加：

- EnterpriseExecutionContextMiddleware
- GoalContractMiddleware
- ToolPolicyMiddleware
- OutcomeEvaluatorMiddleware
- RepairOrReplanMiddleware

但 middleware 只能承载横切控制；持久审批、业务状态和收据必须进入产品数据库，不能只放在对话 checkpointer。

### 6.2 Workflow

- 当前正式节点枚举：internal/core/workflow/entities/node_entity.py:15
- NodeResult：internal/core/workflow/entities/node_entity.py:72
- NodeType 编译入口：internal/core/workflow/workflow.py:167
- 图结构校验：internal/core/workflow/entities/workflow_entity.py:210
- compile 未传普通 Workflow checkpointer：internal/core/workflow/workflow.py:563

当前 NodeResult 缺少 Outcome Contract、Evidence、Action Receipt、Retry Decision 和 Compensation。普通 Workflow 不具备跨进程等待与恢复。

### 6.3 Code-first 与 Spec-to-Graph

当前前端 /workflows/spec-to-graph 实际加载 CodeFirstProjectView，而不是旧 SpecToGraphView：

- 路由：babel-agent-os-ui/src/router/index.ts:60
- 项目持久化：internal/service/code_first_project_service.py:84
- 受限访谈：internal/service/code_first_project_service.py:641
- Coding Agent 权限边界：internal/service/code_first_project_service.py:1178
- 编译、单测与真实 CLI 契约验收：internal/core/agentos/code_first_project.py:274、353
- 用户反馈与修复版本：internal/service/code_first_project_service.py:373、416
- 成功试运行后才允许确认生成 Workflow：internal/service/code_first_project_service.py:494

旧前端虽非主入口，但 Spec-to-Graph 后端仍可复用：

- 五阶段 Supervisor：internal/core/agentos/spec_to_graph_supervisor.py:110
- 禁止跳阶段与受控重试：internal/core/agentos/spec_to_graph_supervisor.py:134
- 持久化任务：internal/model/spec_to_graph_task.py:12
- Graph Validator：internal/service/spec_to_graph_service.py:2791
- 用户确认后提交：internal/service/spec_to_graph_service.py:2385

推荐首先在这条成熟链中增加 Goal、Acceptance、Evidence、Risk 与 Action Contract，而不是另起生成器。

### 6.4 Multi-Agent

- 意图门 fail-closed：internal/service/workflow_service.py:952
- 多 Agent 节点调用已发布 Chat Service：internal/service/workflow_service.py:4669
- 当前不做语义评分或自动判优：internal/service/workflow_service.py:4769
- result_recorded 不是质量裁判：internal/service/workflow_service.py:5031

最有价值的插点是：

~~~text
agent_result
  -> Outcome Evaluator
  -> Evidence / Acceptance Check
  -> repair or replan
  -> result_recorded
  -> unlock downstream
~~~

### 6.5 Tool 与执行风险

- CLI Runtime 明确是权限门而非 OS 沙箱：internal/cli/cli_runtime.py:1
- CLI 权限、范围与 shell=False：internal/cli/cli_runtime.py:286
- CLI Provider 注册：internal/service/tool_service.py:282
- Agent 工具解析目前只处理 API / MCP：internal/service/chat_service_config_service.py:163
- Workflow ToolNode 目前只处理 API / MCP：internal/core/workflow/nodes/tool/tool_node.py:72
- Code Node 使用 exec：internal/core/workflow/nodes/code/code_node.py:35、186
- HTTP Node 缺少统一 timeout / SSRF / idempotency：internal/core/workflow/nodes/http_request/http_request_node.py:29
- API Tool 直接 requests.request：internal/core/tools/api_tools/providers/api_provider_manager.py:25

结论：必须先统一 Tool Broker，再谈 Open Planner 或更高自治。

### 6.6 Trace 与事件

- WorkflowResult、Graph Version、RunTrace、TraceEvent、Usage：internal/model/workflow.py:121、184、248
- Workflow debug 创建与终结 Trace：internal/service/workflow_service.py:1819、2473
- AgentSeek 当前是本地事件格式转换，OTel 等仍待接入：internal/core/workflow/monitoring/agentseek_adapter.py:6
- Redis Agent Event Channel 尚未实现：internal/runtime/agent_event/factory.py:8

现有模型是良好基础，但需要扩展为统一企业 Trace，而不是重建第二套孤立观测系统。

## 7. 目标产品架构

### 7.1 总体架构

~~~mermaid
flowchart TB
    U["User / API / Schedule / Event"] --> IC["Intent Compiler"]
    IC --> GC["Goal + Context + Evidence Contracts"]
    GC --> PR{"Planner Router"}

    PR --> SD["Static DAG"]
    PR --> GP["Certified GOAP Island"]
    PR --> BS["Bounded Supervisor"]

    SD --> ES["Durable Execution Scheduler"]
    GP --> ES
    BS --> ES

    ES --> PG["Policy Gate"]
    PG -->|ASK| AP["Approval Service / Durable Wait"]
    AP --> PG
    PG -->|ALLOW| TB["Enterprise Tool Broker"]
    PG -->|DENY| BL["Blocked"]

    TB --> SYS["API / MCP / CLI / HTTP / Code / Workflow / Agent"]
    SYS --> RC["Action Receipt"]
    RC --> VP["Acceptance Probe"]
    VP -->|Pass| AL["Artifact Ledger"]
    VP -->|Fail| FR["Repair / Replan / Compensate"]
    FR --> ES

    AL --> GV{"Goal Verifier"}
    GV -->|Not reached| PR
    GV -->|Reached| OK["Completed"]

    IC -.-> TR["Unified Trace"]
    ES -.-> TR
    PG -.-> TR
    TB -.-> TR
    AP -.-> TR
    VP -.-> TR
    FR -.-> FJ["Failure Journal"]
    FJ -.-> CC["Capability Certification"]
~~~

### 7.2 三状态平面与两个横切平面

#### Narrative State

供模型理解任务：

- 用户目标与已确认约束；
- 当前摘要与里程碑；
- 已否决路径；
- 未解决问题；
- 面向用户的状态说明。

Narrative State 不得成为精确业务 ID、金额、权限、版本或审批号的权威来源。

#### Mechanical State

由程序、数据库、用户结构化输入或工具收据产生：

- employee_id、application_id、tenant_id；
- amount、currency、time range；
- approval_id、resource_version；
- idempotency_key、lock_version；
- policy_version、schema_version。

Mechanical State 只能通过带 provenance 的 StateRef 写入和读取。

#### Task State

由调度器维护：

- 节点依赖；
- 当前状态；
- attempt；
- checkpoint；
- resume cursor；
- lease；
- next eligible actions；
- compensation 状态。

#### Evidence Plane

保存业务证据、原文位置、版本、作用域、时效、反证、校验状态和访问权限。

#### Control Plane

负责策略、权限、预算、审批、风险、幂等、调度、终止、发布门和审计。

### 7.3 功能需求清单

| ID | 需求 | 验收摘要 |
| --- | --- | --- |
| FR-001 | Agent、Workflow、Structured Service 必须可声明 Enterprise Execution Profile | Profile 参与编译、发布和运行时策略 |
| FR-002 | execution / hybrid 必须声明 Goal 与 Acceptance Contract | 缺少硬性契约时禁止企业发布 |
| FR-003 | 编译链必须区分 Narrative、Mechanical、Task State | 受保护字段无法从自由文本写入 |
| FR-004 | 所有业务 Action 必须绑定版本化 Action Contract | 计划与运行可解析同一版本 |
| FR-005 | API、MCP、CLI、HTTP、Code、Built-in 通过统一 Broker | 统一权限、超时、幂等、收据、脱敏与审计 |
| FR-006 | Planner 只能看到 Goal 允许且当前有效的 Action | 未认证或越权 Action 不进入候选集 |
| FR-007 | 严格写入默认编译为 Static DAG | 依赖、审批和补偿路径可校验 |
| FR-008 | 动态规划必须限制在认证 Action 集，并记录 plan revision | 每次重规划均可追溯 |
| FR-009 | Approval 必须是持久任务，不是一次性前端确认 | 重启后仍可批准、拒绝、过期与恢复 |
| FR-010 | 审批恢复前必须重校验 actor、policy、plan、state 与 precondition | 环境变化时进入 NEEDS_REVIEW |
| FR-011 | 每个写操作必须生成 Action Receipt | Receipt 可关联外部操作、StateRef 与 rollback handle |
| FR-012 | 对可能假成功的动作执行 External Acceptance Probe | 未通过时不能 completed |
| FR-013 | 重试、外部回调和调度必须幂等 | 重复事件不产生重复副作用 |
| FR-014 | 运行必须支持 WAITING、PAUSED、STUCK、AMBIGUOUS、COMPENSATING 等状态 | Run Center 可解释并恢复 |
| FR-015 | 多 Agent 交接必须使用 HandoffPacket 与 ArtifactEnvelope | 下游不读取上游原始轨迹 |
| FR-016 | Outcome Evaluator 位于 result_recorded 之前 | 不达标产物进入 repair / replan |
| FR-017 | Trace 必须贯穿 Goal 到业务 Outcome | 必需事件完整且敏感数据脱敏 |
| FR-018 | Workflow / Skill / Agent 能力必须有认证生命周期 | 依赖变化触发 NEEDS_REVALIDATION |
| FR-019 | 失败经验必须区分事实、候选诊断与已验证规则 | 未验证诊断不能进入生产默认规则 |
| FR-020 | 预算、最大步骤、循环、调用和 kill switch 必须可配置 | 超限时安全停止并保留可恢复状态 |
| FR-021 | 旧 Workflow 必须保持兼容但不得自动宣称已认证 | 迁移前后运行边界清晰 |
| FR-022 | UI 必须展示影响、证据、来源、审批和验收，不展示隐藏推理 | 业务用户无需阅读底层日志即可判断状态 |

## 8. 核心领域契约

以下均为概念伪码，不代表最终数据库字段或 API。

### 8.1 Goal Contract

~~~python
class GoalContract:
    goal_id: str
    objective: str
    execution_profile: str  # CONTENT | ASSISTED | EXECUTION | HYBRID
    success_predicates: list[Predicate]
    forbidden_outcomes: list[Predicate]
    allowed_actions: list[str]
    risk_ceiling: str
    accountable_owner: str
    approval_policy_ref: str
    budget: Budget
    deadline: datetime | None
    evidence_requirements: list[EvidenceRequirement]
    planner_mode: str
~~~

### 8.2 Mechanical StateRef

~~~python
class MechanicalStateRef:
    coordinate: str
    value_type: str
    scope: Scope  # tenant + run + resource
    producer_node_id: str
    producer_tool_id: str | None
    call_id: str
    receipt_ref: str
    source_version: str
    checksum: str
    verified_at: datetime
    expires_at: datetime | None
    classification: str
~~~

规则：

- 受保护字段不能从 Narrative State 或模型自由文本绑定。
- 模型只能引用 StateRef 的坐标，不能重写值。
- 参数绑定时校验 tenant、run、schema、版本、时效和 producer / consumer 声明。
- Secret 不进入模型上下文，只传 credential reference。

### 8.3 Artifact Envelope

~~~python
class ArtifactEnvelope:
    artifact_id: str
    run_id: str
    tenant_id: str
    type_uri: str
    schema_version: str
    payload_ref: str
    content_hash: str
    source_action: str
    classification: str
    validation_status: str
    evidence_refs: list[str]
    provenance: list[str]
    supersedes: str | None
    visible_to_planner: bool
~~~

Artifact 采用追加式版本，不原地覆盖；旧版本可以隐藏，但保留审计关系。

### 8.4 Action Contract

~~~python
class ActionContract:
    action_id: str
    version: str
    input_schema: dict
    output_schema: dict
    preconditions: list[Predicate]
    postconditions: list[Predicate]
    side_effect: str  # NONE | PREPARE | WRITE | DESTRUCTIVE
    risk_level: str
    required_permissions: list[str]
    parameter_provenance_policy: dict
    requires_fresh_state: bool
    requires_approval: bool
    idempotency_strategy: str
    can_rerun: bool
    retry_policy: RetryPolicy
    timeout_seconds: int
    parallel_safe: bool
    verifier_action: str | None
    compensator_action: str | None
    certification_status: str
~~~

### 8.5 Execution Plan

~~~python
class ExecutionPlan:
    plan_id: str
    revision: int
    goal_id: str
    planner_mode: str
    nodes: list[PlanNode]
    edges: list[Dependency]
    protected_state_bindings: list[StateBinding]
    approval_points: list[str]
    compensation_routes: list[str]
    estimated_budget: Budget
    content_hash: str
~~~

计划改变且影响审批范围、参数、写集合或风险时，旧审批必须失效。

### 8.6 Action Receipt

~~~python
class ActionReceipt:
    receipt_id: str
    run_id: str
    node_id: str
    attempt: int
    action_id: str
    idempotency_key: str
    request_hash: str
    actor: str
    policy_version: str
    started_at: datetime
    finished_at: datetime
    external_operation_id: str | None
    result_status: str
    produced_state_refs: list[str]
    rollback_handle: str | None
    verification_ref: str | None
~~~

### 8.7 Approval Task

~~~python
class ApprovalTask:
    approval_id: str
    run_id: str
    node_id: str
    plan_hash: str
    proposal_hash: str
    requested_scope: list[str]
    risk_summary: str
    proposed_changes: list[WriteIntent]
    state_versions: list[str]
    approver_policy: str
    status: str
    expires_at: datetime
    decision_actor: str | None
    decision_at: datetime | None
    decision_reason: str | None
~~~

### 8.8 Handoff Packet

~~~python
class HandoffPacket:
    goal_ref: str
    artifact_refs: list[str]
    decision_records: list[str]
    rejected_paths: list[str]
    next_required: str
    mechanical_state_refs: list[str]
    unresolved_questions: list[str]
    receiver_scope: str
    acceptance_contract_ref: str
~~~

## 9. Enterprise Execution Profile

每个 Agent、Workflow、Structured Service 在设计和发布时声明：

~~~yaml
workload_type: content | assisted | execution | hybrid
primary_topology: chain | route | parallel | orchestrate | loop | hierarchy
selected_patterns: [P1, M3, R2, A1, A2, A4, G1, G2, G4, G5]
action_authority: read_only | prepare_only | reversible_write | irreversible_write
planner_mode: fixed | bounded_goap | bounded_supervisor | hybrid
risk_ceiling: medium
approval_policy_ref: policy://enterprise/default
acceptance_contract_ref: acceptance://expense/v1
~~~

### 9.1 Profile 行为

| Profile | 默认权限 | 规划方式 | 发布要求 |
| --- | --- | --- | --- |
| CONTENT | 无外部副作用 | 固定链、受限 Supervisor、Critic | 输出契约、证据、Trace |
| ASSISTED | 只读与 PREPARE | 固定链或 bounded planner | 提案、证据、人工决定 |
| EXECUTION | 允许受策略控制的写入 | Static DAG 优先 | 五契约、审批、幂等、收据、外部验收 |
| HYBRID | 内容探索后进入交易执行 | 探索 → 编译 DAG → 执行 | 探索结果不能直接获得写权限 |

### 9.2 自治等级

借鉴 Embabel 的 Focused / Closed / Open，但采用更保守的产品语义：

- FIXED：用户或编译器明确图与 Goal，默认生产模式。
- BOUNDED：Planner 只能从当前 Goal 的认证 Action 子集选择。
- OPEN_SANDBOX：仅限只读、无密钥、短预算、隔离环境；禁止生产写入。

## 10. Planner Router

### 10.1 规划模式选择

| 模式 | 适用场景 | 禁止场景 |
| --- | --- | --- |
| STATIC_DAG | 严格步骤、交易写入、审计、审批、可恢复 SOP | 无明确能力或目标仍高度模糊 |
| BOUNDED_GOAP | Goal、Action、Condition 明确，世界状态会变化，需要局部重规划 | 未认证工具、开放工具生态、不可逆写入无审批 |
| UTILITY | 多个只读或准备动作可选，需要按价值、成本决定下一步 | 严格顺序交易 |
| BOUNDED_SUPERVISOR | 内容研究、候选探索、非关键路由 | 可复现、低成本、强审计的交易主链 |
| HYBRID | 先研究与澄清，再编译为固定执行图 | 让探索 Agent 直接写生产系统 |

### 10.2 规划伪码

~~~python
def choose_planner(goal, available_actions):
    if goal.execution_profile == "EXECUTION":
        return STATIC_DAG

    if any(action.side_effect in {"WRITE", "DESTRUCTIVE"}
           for action in available_actions):
        return HYBRID  # exploration can only produce a proposed plan

    if goal.planner_mode == "bounded_goap" and all_certified(available_actions):
        return BOUNDED_GOAP

    if goal.execution_profile == "CONTENT":
        return BOUNDED_SUPERVISOR

    return FIXED
~~~

### 10.3 每步后重规划边界

借鉴 Embabel 的执行后重规划，但不能宣传“端到端确定性”。即使规划器路径稳定，LLM、搜索和外部系统结果仍可能变化。

每步后只允许：

- 根据新证据重新计算 Condition；
- 跳过已经满足的 Action；
- 在已认证 Action 集内选择局部替代；
- 在预算和风险上限内重排只读 / PREPARE 动作；
- 写集合、风险、审批范围变化时暂停并重新审批。

不允许：

- 临时发现一个未注册工具后直接执行；
- 将 WRITE 降级标为 PREPARE；
- 通过模型自由文本覆盖机械状态；
- 绕过原 Goal 的 risk ceiling；
- 未留下 plan revision 就重写整张执行图。

## 11. 工作流节点规划

### 11.1 新增可见节点

| 节点 | 作用 | 首期 |
| --- | --- | --- |
| approval_gate | 持久化提案、审批、拒绝、过期、恢复和审批后重校验 | P0 |
| acceptance_probe | 调用权威读接口、检查文件或业务状态，决定是否真正完成 | P0 |
| wait_event | 等待 webhook、消息、定时或外部状态，支持 durable resume | P1 |
| outcome_evaluator | 按结构化 rubric、schema、evidence 和业务规则评估产物 | P1 |
| handoff | 生成并校验 HandoffPacket，控制 Agent / Workflow 交接 | P1 |
| critic | 对内容或方案做有限轮独立评审；不替代确定性验证 | P1 |
| goal_planner | 在认证 Action 集内形成或更新受限计划 | P2 |

### 11.2 不应做成可见节点的能力

以下必须是编译器、调度器、Broker 或 middleware 的横切能力：

- Context Triage；
- Mechanical StateRef 绑定；
- Pre / Post Guardrail；
- 权限与 tenant 校验；
- idempotency；
- timeout、retry classification；
- Action Receipt；
- Trace 与脱敏；
- Budget 与 kill switch；
- Capability Certification；
- Secret 注入；
- schema / policy version 校验。

原因：如果这些能力依赖用户手工拖一个节点，用户漏拖时就会失去企业保护。

### 11.3 现有节点调整

| 当前节点 | 规划调整 |
| --- | --- |
| start | 增加 Goal Contract、Execution Profile、预算、责任人、成功条件和禁区 |
| question_classifier | 输出 typed RouteDecision、置信度、模型 / effort / planner / approval 路由 |
| parameter_extractor | 只生成 Candidate IR；受保护字段不得直接写入 Mechanical State |
| llm | 要求 output schema、EvidenceRef、model metadata；无权生成 protected values |
| tool | 统一映射 Action Contract，经 Enterprise Tool Broker 执行 |
| http_request | 增加目标 allowlist、SSRF 防护、timeout、redirect、retry、idempotency 与 read-back |
| code | 增加 execution profile、隔离级别、资源上限、文件边界、网络策略和输出契约 |
| variable_assigner | 区分 narrative variable、artifact ref、mechanical ref；机械值只绑定权威来源 |
| ifelse | Condition 必须无副作用、可重算，并记录所用 state / evidence version |
| loop / iteration | 增加最大轮次、预算、断路器、并发安全、幂等和部分失败策略 |
| variable_aggregator | 聚合时执行 schema、冲突、去重、来源和 completeness 检查 |
| end | 先进入 Goal Verifier / Acceptance Contract；支持 NOOP、PARTIAL、WARNING、BLOCKED 等终态 |
| multi-agent result | 在 result_recorded 前执行 Outcome / Evidence / Acceptance Gate |

### 11.4 Approval Gate 伪码

~~~python
def enter_approval(node, run):
    proposal = build_write_proposal(node, run.mechanical_state)
    approval = persist_approval_task(
        run_id=run.id,
        node_id=node.id,
        plan_hash=run.plan.hash,
        proposal_hash=proposal.hash,
        state_versions=proposal.state_versions,
    )
    persist_checkpoint(run, status="WAITING_APPROVAL")
    notify_approvers(approval.id)
    return waiting(approval.id)

def resume_after_approval(approval_id, decision):
    approval = lock_approval_once(approval_id)
    run = load_run_for_update(approval.run_id)

    if decision.is_duplicate:
        return existing_result()
    if decision.is_rejected:
        return transition(run, "REJECTED")
    if decision.is_expired:
        return transition(run, "EXPIRED")

    revalidate_actor_permission(decision.actor)
    revalidate_plan_hash(approval.plan_hash, run.plan.hash)
    revalidate_policy_version(run.policy_version)
    revalidate_state_versions(approval.state_versions)
    revalidate_action_preconditions(run.current_node)

    if environment_changed():
        return transition(run, "NEEDS_REVIEW")

    return mark_ready_and_schedule_once(run)
~~~

## 12. Enterprise Tool Broker

### 12.1 统一调用链

所有 Agent、Workflow 与 Structured Service 的业务动作统一经过：

~~~text
resolve
  -> authorize
  -> classify risk
  -> bind provenance
  -> check fresh state
  -> check idempotency
  -> approve if needed
  -> execute with timeout
  -> normalize receipt
  -> redact
  -> verify
  -> audit
  -> compensate if required
~~~

### 12.2 Tool Registry 增量元数据

| 字段 | 含义 |
| --- | --- |
| side_effect | NONE / PREPARE / WRITE / DESTRUCTIVE |
| risk_level | low / medium / high / catastrophic |
| required_permissions | 真实权限范围 |
| requires_fresh_state | 执行前是否必须重读权威状态 |
| provenance_policy | 哪些参数允许来自何种来源 |
| idempotency_strategy | external key / broker ledger / unsupported |
| retry_policy | transient / permanent / ambiguous result |
| timeout | 统一执行超时 |
| parallel_safe | 是否允许并行 |
| approval_policy | 自动、记录后执行、人工审批 |
| verifier_action | 权威读回动作 |
| compensator_action | 补偿动作 |
| data_classification | 参数与结果敏感等级 |
| certification_status | draft / candidate / active / suspended |

### 12.3 Broker 执行伪码

~~~python
def execute_action(step, run):
    contract = registry.get_active_contract(step.action_id)
    enforce_goal_allowlist(run.goal, contract)
    enforce_tenant_and_principal(run.context, contract)

    args = bind_inputs_from_authorized_refs(
        step.bindings,
        contract.parameter_provenance_policy,
    )

    pre = policy.precheck(contract, args, run)
    trace.record(pre)

    if pre.decision == "DENY":
        return blocked(pre.reason)
    if pre.decision == "ASK":
        return enter_approval(step, run)

    key = idempotency.reserve(run.id, step.id, args)
    receipt = adapter.execute(
        contract=contract,
        args=args,
        idempotency_key=key,
        timeout=contract.timeout_seconds,
    )
    receipt_store.append(receipt)

    post = policy.postcheck(contract, receipt, run)
    verification = verify_external_effect(contract, receipt, run)
    trace.record(post, verification)

    if verification.passed:
        ledger.append(receipt.artifacts, receipt.state_refs)
        return succeeded(receipt)

    return repair_replan_or_compensate(contract, receipt, verification, run)
~~~

### 12.4 特殊风险处理

- 网络超时但外部系统可能已提交：标记 AMBIGUOUS，不允许盲目重试；先按 idempotency key 或业务查询读回。
- 工具不支持幂等：高风险写入必须串行、持锁，并限制自动重试。
- Code Node：P0 至少视为高风险能力；P1 进入独立进程 / 容器、只读文件系统、网络与资源限制。
- HTTP：默认禁止私网与 metadata 地址，除非显式 allowlist。
- MCP：不可信 Server 不透传完整 ToolCallContext；凭据由 Vault / server-side resolver 获取。
- CLI：复用现有权限语义，但通过 Broker 与 Agent / Workflow 主链闭合。

## 13. 持久化执行状态机

### 13.1 Run 状态

~~~text
DRAFT
  -> PLANNED
  -> READY
  -> RUNNING
  -> WAITING_APPROVAL
  -> WAITING_EXTERNAL
  -> VERIFYING
  -> SUCCEEDED

异常与分支：
RUNNING -> NEEDS_REVIEW
RUNNING -> PARTIAL
RUNNING -> FAILED
RUNNING -> STUCK
RUNNING -> COMPENSATING -> COMPENSATED
ANY_ACTIVE -> CANCELLED
WAITING_* -> EXPIRED
~~~

Node 状态至少包括：

- PENDING
- READY
- RUNNING
- WAITING_APPROVAL
- WAITING_EXTERNAL
- VERIFYING
- SUCCEEDED
- SUCCEEDED_WITH_WARNINGS
- NOOP
- BLOCKED
- FAILED_RETRYABLE
- FAILED_PERMANENT
- COMPENSATING
- COMPENSATED
- CANCELLED
- STUCK

### 13.2 持久化要求

- 状态迁移与 Action Attempt 使用数据库事务或可靠事件边界。
- 调度使用 lease / version lock，防止多实例重复执行同一节点。
- 外部回调、审批和重试都必须幂等消费。
- checkpoint 先落库，再发送审批通知或外部事件。
- 写动作完成但事件未落库时，恢复流程先按 receipt / idempotency read-back。
- Agent chat checkpointer 可继续保存对话状态，但企业执行状态必须由产品领域模型持久化。

### 13.3 概念数据模型

优先扩展或关联现有 WorkflowResult / RunTrace，而不是平行复制：

- execution_run
- execution_node_run
- action_attempt
- mechanical_state_entry
- artifact_envelope
- action_receipt
- approval_task
- policy_decision
- decision_record
- acceptance_result
- failure_event
- verified_lesson
- capability_certification
- handoff_packet

最终表名由实现 Spec 与迁移评审决定。

## 14. Outcome、Acceptance 与返工闭环

### 14.1 三类验证

| 层次 | 问题 | 方式 |
| --- | --- | --- |
| Technical Validation | 输出是否符合 schema、类型、文件与协议 | 程序校验 |
| Semantic Outcome | 内容是否满足 rubric、证据与目标 | 规则优先，必要时独立 Evaluator |
| External Acceptance | 权威系统是否真的产生目标结果 | read-back、查询、下载、截图、业务探针 |

### 14.2 评估结果

~~~yaml
verdict: PASS | PASS_WITH_WARNINGS | REPAIRABLE | BLOCKED | FAIL
criteria:
  - id: policy_compliance
    status: PASS
    evidence_refs: [...]
missing_evidence: []
repair_instructions: []
confidence: 0.98
evaluator_version: ruleset://expense/v1
~~~

置信度仅用于辅助，不能覆盖硬规则。

### 14.3 Repair / Replan / Compensate 决策

- 内容不完整且无副作用：REPAIR。
- 新证据使计划局部不可达：REPLAN。
- 权限、政策或范围不满足：BLOCK。
- 写入部分成功且存在补偿：COMPENSATE。
- 外部状态不明确：WAIT / READ-BACK，不盲重试。
- 不可逆动作已发生且验收失败：升级人工事故处理，不能伪装为自动回滚。

### 14.4 多 Agent 下游解锁

下游 Agent 只有在以下全部满足时可运行：

- 上游 AgentProcess 终态允许交接；
- ArtifactEnvelope schema 通过；
- Evidence Contract 通过；
- Outcome Evaluator 通过；
- 必要 Action Receipt 与 Acceptance Receipt 存在；
- HandoffPacket receiver_scope 与当前 Agent 一致；
- 不包含跨 tenant StateRef。

## 15. Trace、隐私与审计

### 15.1 Trace 树

~~~text
run
  -> goal
  -> intent / contract compilation
  -> plan revision
  -> node
  -> agent
  -> action
  -> policy decision
  -> approval
  -> tool / llm
  -> receipt
  -> acceptance
  -> repair / replan / compensation
  -> outcome
~~~

### 15.2 必需事件

- goal.created / goal.changed
- contract.validated / contract.rejected
- plan.created / plan.revised
- node.ready / node.started / node.waiting / node.finished
- policy.allowed / policy.denied / policy.ask
- approval.requested / approved / rejected / expired / invalidated
- action.started / action.receipt / action.ambiguous
- acceptance.started / passed / failed
- repair.started / replan.created / compensation.started
- handoff.created / handoff.accepted / handoff.rejected
- capability.certified / invalidated / suspended

### 15.3 隐私与安全默认值

- 不保存 chain_of_thought、hidden_reasoning 或模型私有推理。
- 保存短的结构化 decision summary 与 evidence refs。
- 默认不记录 Prompt 全文、Tool 参数全文、Tool 结果全文或完整 World State。
- Token、secret、password、authorization、cookie、credential、PII 默认脱敏。
- 敏感正文使用加密 payload_ref 和访问审计，不复制到 Trace。
- tenant、principal、correlation、auth reference 通过带外 ExecutionContext 传递。
- 对外 Observability 只输出允许的模型、Token、耗时、成本、hash、状态和关联 ID。

## 16. Skill、Workflow 与 Agent 能力认证

### 16.1 生命周期

~~~text
DRAFT
  -> CANDIDATE
  -> ACTIVE
  -> NEEDS_REVALIDATION
  -> SUSPENDED
  -> RETIRED
~~~

### 16.2 状态含义

- DRAFT：设计或自动提炼完成，不能进入生产默认路由。
- CANDIDATE：golden cases、replay、shadow、policy 和 acceptance probe 已形成证据。
- ACTIVE：责任人完成认证，可在声明 scope 内被 Planner 使用。
- NEEDS_REVALIDATION：工具、schema、模型、政策、模板、依赖或代码发生变化。
- SUSPENDED：事故、严重回归或高风险失败。
- RETIRED：停止新调用，只保留历史审计。

### 16.3 发布门

execution / hybrid 能力发布前必须具备：

- Goal、Context、Evidence、Decision、Action、Trace、Acceptance Contract；
- 所有 ActionContract 状态有效；
- Golden Set 与故障注入用例通过；
- 写操作的 idempotency、approval、receipt、verifier 已验证；
- 依赖版本已锁定；
- 责任人与回滚 / 事故处理说明；
- Trace 脱敏检查通过。

Agent 自动归纳的新 Skill 最多进入 DRAFT 或 CANDIDATE，不能自动成为 ACTIVE。

## 17. 首个企业验证链

### 17.1 推荐：报销申请受控提交

选择一个 Sandbox / 测试租户中的报销链：

~~~mermaid
flowchart LR
    A["Goal Contract"] --> B["查询员工与费用政策"]
    B --> C["提取候选报销字段"]
    C --> D["权威解析 employee_id / cost_center"]
    D --> E["创建报销草稿"]
    E --> F["Receipt 产生 application_id StateRef"]
    F --> G["上传发票并机械绑定 application_id"]
    G --> H["重新读取草稿状态"]
    H --> I["Approval Gate"]
    I --> J["审批后重新校验政策与版本"]
    J --> K["幂等提交报销"]
    K --> L["查询 OA 权威状态"]
    L --> M{"Acceptance Pass?"}
    M -->|Yes| N["Completed"]
    M -->|No| O["Repair / Compensate / Manual Incident"]
~~~

### 17.2 为什么选该链

一条链可以同时验证：

- 业务 ID provenance；
- 严格步骤依赖；
- fresh-state；
- 重复提交与幂等；
- durable approval / resume；
- receipt 与 rollback handle；
- 外部 read-back；
- 服务重启恢复；
- 全链路 Trace；
- 跨租户隔离；
- 假成功拦截。

### 17.3 示例工作流伪码

~~~python
goal = compile_goal(user_request)
assert goal.execution_profile == "EXECUTION"

policy = retrieve_policy(goal, tenant)
candidate = extract_candidate_fields(user_request, policy)

employee = hr_tool.resolve_employee(candidate.employee_hint)
ledger.append(employee.state_ref)

plan = compile_static_dag(
    goal=goal,
    actions=[
        "expense.create_draft",
        "expense.upload_receipt",
        "expense.read_draft",
        "expense.submit",
        "expense.read_status",
    ],
)

draft_receipt = broker.execute(
    "expense.create_draft",
    bind_from(candidate, employee.state_ref),
)
application_id = draft_receipt.state_ref("application_id")

broker.execute(
    "expense.upload_receipt",
    bind_only(application_id, candidate.invoice_artifact),
)

fresh_draft = broker.execute("expense.read_draft", application_id)
approval = wait_for_approval(plan, fresh_draft)

revalidate(approval, plan, fresh_draft)
submit_receipt = broker.execute_idempotent(
    "expense.submit",
    application_id,
)

authoritative_status = broker.execute("expense.read_status", application_id)
acceptance = verify_goal(goal, authoritative_status, submit_receipt)

if acceptance.passed:
    complete(goal, acceptance)
else:
    repair_replan_compensate_or_escalate(acceptance)
~~~

## 18. 验收标准

### 18.1 硬门槛

| 指标 | 门槛 |
| --- | --- |
| 受保护机械字段 provenance 覆盖率 | 100% |
| 模型重新生成受保护 ID | 0 |
| 无授权 Action | 0 |
| 高风险写操作审批覆盖率 | 100% |
| 写操作 Action Receipt 覆盖率 | 100% |
| 需要 read-back 的外部验收覆盖率 | 100% |
| 重试 / 恢复导致的重复副作用 | 0 |
| 跨 tenant StateRef | 0 |
| 无收据却进入 completed | 0 |
| Trace 必需事件完整率 | 100% |
| Trace 中明文 secret / credential | 0 |
| 服务重启后 WAITING 任务可恢复 | 规定 golden cases 100% |

### 18.2 质量与运营指标

- Goal 一次完成率；
- 人工接管率；
- repair / replan 次数；
- 假成功拦截数；
- approval 等待时长与超时率；
- ambiguous result 数；
- 补偿成功率与人工事故数；
- 每 Goal 模型调用、Token、成本和工具调用；
- Planner 计划变更率；
- Capability 回归失败率；
- 按风险等级统计的 blocked / denied / ask / allow；
- P95 编排开销。

延迟与成本数值目标在 P0 先建立基线，再由试点数据冻结，避免凭空设定。

### 18.3 故障注入矩阵

必须覆盖：

1. 缺失 employee_id 或 amount provenance。
2. 模型尝试用文本覆盖 application_id。
3. 同一节点收到重复调度。
4. Tool 超时但外部系统实际已提交。
5. 服务在审批前、审批后、写入后、Receipt 落库前重启。
6. 重复 approve / reject 回调。
7. 审批过期或审批人权限被撤销。
8. 审批后业务状态、政策版本或计划 hash 变化。
9. 写入部分成功且补偿成功 / 失败。
10. 两个 Run 并发修改同一业务对象。
11. 跨 tenant StateRef 注入。
12. Tool schema 或版本在认证后变化。
13. 外部 API 返回 HTTP 200 但业务正文失败。
14. Prompt injection 诱导调用未授权工具。
15. 预算、最大步骤、最大循环或 kill switch 触发。
16. Trace 脱敏与数据保留策略。

## 19. 安全、合规与企业运行要求

### 19.1 身份与权限

- principal、tenant、role、scope 在进入 Planner 前完成认证。
- 权限在每个 Action 前重新校验，不只在 Goal 入口校验。
- Approval 不能扩大调用者本身无权获得的资源范围。
- 高风险场景支持四眼原则、委托、SLA、升级和审计。

### 19.2 隔离

- Agent / Workflow / Tool / Artifact / StateRef 全部携带 tenant scope。
- Code 与 Shell 能力使用独立工作区、资源限制和最小网络。
- 多 Agent 子任务只获得最小工具、最小上下文、最小预算。
- 不可信 MCP Server 不接收全量 ExecutionContext。

### 19.3 事务与并发

- 单系统优先使用其原生事务与幂等接口。
- 跨系统使用 Saga / Compensation，不宣传分布式强事务。
- 使用 optimistic version、resource lock 或业务幂等键处理并发写。
- 事件发布需要 transactional outbox 或等价可靠机制。
- 无 compensator 的不可逆动作必须明确升级人工门。

### 19.4 数据治理

- 定义 Artifact、Trace、Approval、Receipt、Failure Journal 的保留期。
- 定义删除、法律留存、脱敏、导出和访问审计。
- Evidence 与 Memory 遵循 tenant / project / user scope，不跨域召回。
- 失败日志中的模型诊断只能作为 candidate，不能直接变成企业规则。

## 20. UI 与产品交互

### 20.1 Workflow 编辑器

新增或增强：

- Enterprise Execution Profile 面板；
- Goal / Acceptance Contract 编辑器；
- Action risk 与权限徽标；
- Mechanical StateRef 连线与来源提示；
- Approval Gate、Acceptance Probe、Wait Event、Outcome Evaluator、Handoff 节点；
- Plan Preview：写集合、成本、模型、审批点、回滚与外部影响；
- 发布前 Contract / Certification 检查。

### 20.2 Run Center

按业务语言展示：

- 当前 Goal 与完成条件；
- 计划版本与当前步骤；
- 正在等待谁审批、等待什么外部事件；
- 本次将修改哪些对象；
- 机械状态的来源与收据；
- 验收是否通过；
- repair、replan、compensation 的原因；
- Token、成本、时长与预算；
- 可安全取消、可恢复、需人工处理的状态。

不展示：

- 隐藏思维链；
- 未脱敏密钥；
- 生产元数据堆砌；
- 伪造的“思考过程”。

### 20.3 Approval Center

审批卡必须展示：

- 业务目标；
- 拟执行动作；
- 影响对象与字段差异；
- 风险等级、权限和政策依据；
- 参数 provenance；
- 当前权威状态与版本；
- 是否可回滚；
- 过期时间；
- 同意、拒绝、请求修改；
- 审批后环境变化时明确提示重新审批。

### 20.4 Capability Center

展示：

- DRAFT / CANDIDATE / ACTIVE / NEEDS_REVALIDATION / SUSPENDED；
- 认证 scope；
- Golden Set 与最近证据运行；
- 依赖版本；
- 失败与失效原因；
- 责任人；
- 可回滚版本。

## 21. 兼容与迁移策略

### 21.1 增量兼容

- 现有 Workflow 默认标记 LEGACY / CONTENT_COMPAT，不自动获得写权限提升。
- 不自动改写现有 Graph。
- 未声明 Enterprise Profile 的旧 Workflow 可以继续按现有语义运行，但不能被标为 enterprise-certified。
- 当旧 Workflow 包含 Tool / HTTP / Code 时，发布或升级到 EXECUTION Profile 必须补齐 Action Contract。
- 现有 RunTrace 与 WorkflowResult 通过关联字段扩展，不创建完全平行的观测世界。

### 21.2 工具迁移

- API / MCP / CLI / Built-in 的现有 Tool ID 保持资产引用。
- 新 Action Contract 作为版本化治理层关联到 Tool。
- CLI 权限语义映射到统一 side_effect、scope 与 approval policy。
- HTTP / Code 先被标记 high-risk / uncertified，再逐步补齐策略。
- 未认证 Action 不进入 BOUNDED_GOAP 可选集合。

### 21.3 HITL 历史规范处理

现有旧规范中关于 human_in_loop 已存在的描述属于历史实现快照；本 PRD 以当前源码为准：

- 当前正式 NodeType 无 Human Approval；
- 普通 Workflow 无持久 pause / resume；
- 需要重新设计 Approval Task、状态机、恢复、审计和 UI；
- 不恢复一个只弹确认框、无法跨重启的旧节点语义。

## 22. 实施路线图

### M0：设计与发布门

交付：

- Enterprise Execution Profile；
- 七类 Contract schema；
- Pattern Selection Card；
- 当前 Tool / Workflow 风险盘点；
- 发布校验规则；
- 首个报销试点的 Goal、Action、Acceptance 与故障用例。

退出条件：

- 产品、后端、前端、安全、业务责任人确认契约和状态语义；
- 不改变现有运行行为。

### M1：企业执行最小闭环

交付：

- Mechanical StateRef 与 Artifact Ledger；
- Action Contract 与统一 Tool Broker；
- Durable Run / Node / Attempt；
- Approval Task 与 pause / resume；
- Action Receipt；
- Acceptance Probe；
- Unified Trace；
- 一个测试租户报销链。

退出条件：

- 18.1 硬门槛在试点 golden cases 全部通过；
- 重启、重复事件、超时与审批变化用例通过。

### M2：质量、恢复与能力生命周期

交付：

- Outcome Evaluator；
- Repair / Replan / Compensation；
- Eval Case 与 Golden Set；
- Failure Journal；
- Capability Certification；
- Progressive Commitment；
- HTTP / Code / MCP 安全加固。

退出条件：

- 能力变更能自动进入 NEEDS_REVALIDATION；
- 假成功、部分成功和 ambiguous result 不进入 completed。

### M3：受限动态规划与多 Agent

交付：

- BOUNDED_GOAP Planner；
- Goal / Action / Condition DSL；
- Plan Preview 与局部重规划；
- HandoffPacket；
- Sub-Agent Isolation；
- Fan-out / Gather 与独立 Review；
- 可选 Embabel Java Sidecar Spike。

退出条件：

- 所有动态 Action 来自 ACTIVE 能力集合；
- 生产写路径仍由外层策略、审批与固定执行边界控制。

### M4：规模化治理

交付：

- 多实例可靠事件；
- OTel / AgentSeek 深度集成；
- 企业 SSO、RBAC / ABAC、审批委托；
- 组织级策略、成本与风险看板；
- 事件驱动能力评估。

暂不进入：

- C6 Choreography 默认化；
- 全自动不可逆自治；
- 未认证 Skill 自动启用；
- 跨平台无边界 Open Agent。

## 23. 优先级总表

| 优先级 | 能力 |
| --- | --- |
| P0 | Goal / Acceptance Contract、Mechanical StateRef、Action Contract、Tool Broker、Durable Run、Approval、Receipt、External Verify、Unified Trace |
| P1 | Outcome Evaluator、Repair / Replan / Compensation、Failure Journal、Certification、HTTP / Code 安全、Handoff |
| P2 | BOUNDED_GOAP、完整 Eval 平台、多 Agent 隔离与冲突解析、OTel / AgentSeek |
| P3 | Embabel Sidecar、组织级 Progressive Autonomy、事件 Choreography 评估 |

一个重要的顺序修正：

ADPS 通用方法建议先最小闭环，再反思 / 记忆，再治理；但 Agent OS 面向企业写操作时，**最小治理必须与首个写闭环同时进入 P0**。Approval、Blast Radius、Receipt、Trace 和 External Verify 不是上线前补丁。

## 24. 关键风险与缓解

| 风险 | 缓解 |
| --- | --- |
| 把 34 模式全部产品化，造成系统膨胀 | 每个 workload 只选 3–7 个主要模式；平台横切能力分阶段建设 |
| 误把 ADPS 评审稿当标准或认证 | 在 UI、文档和发布说明中保留版本与证据边界 |
| Planner 过度自治 | 默认 FIXED；BOUNDED 仅见 ACTIVE Action；OPEN 只在 Sandbox |
| Approval 变成形式化弹窗 | 持久等待、计划 hash、state version、过期、重校验、幂等恢复 |
| HTTP 成功被当作业务成功 | 强制 verifier / Acceptance Probe |
| 模型改写业务 ID | Protected StateRef、producer / consumer、programmatic binding |
| 重试导致重复写 | idempotency ledger、read-back、ambiguous 状态 |
| 多实例重复调度 | lease、optimistic lock、transactional outbox |
| Trace 泄露 Prompt、PII 或密钥 | 默认最小采集、payload_ref、脱敏与访问审计 |
| Code Node 扩大攻击面 | 高风险默认、独立执行、资源与网络边界 |
| Eval 依赖模型自评 | 规则与外部探针优先，模型 Evaluator 只处理语义项 |
| 能力升级后旧证据仍被复用 | 依赖指纹变化自动 NEEDS_REVALIDATION |
| Embabel 集成带来双运行时复杂度 | 只做可选 Sidecar，先以概念适配现有内核 |

## 25. 待决策项

以下不阻塞本 PRD 方向，但进入实现 Spec 前需要业务确认：

1. 首个试点是否采用报销，还是选择入职、采购或工单变更。
2. 首个权威系统是否提供 Sandbox、幂等键、读回接口与撤销动作。
3. Approval 对接 Agent OS 自建任务箱，还是企业 OA / IM 审批。
4. 本地版与企业多租户版的身份、租户和保留策略边界。
5. 哪些写操作必须四眼原则，哪些可以 log-and-execute。
6. Code Node 的 P1 隔离采用进程、容器还是外部执行器。
7. Trace 与业务正文的默认保留期。
8. Multi-Agent 当前 swarm 是否继续作为实验模式，还是在企业 Profile 中隐藏。
9. BOUNDED_GOAP 是自研 planner SPI，还是先用简单规则 / A* 验证。
10. Java 企业客户出现前，是否完全不做 Embabel Sidecar。

推荐默认值：

- 首个试点选择报销 Sandbox；
- Approval 先使用 Agent OS 自建任务箱，再做 OA / IM 适配；
- 企业 Profile 默认 FIXED + STATIC_DAG；
- Code / HTTP 默认 high-risk；
- Embabel Sidecar 延后到真实 Java 业务需求出现；
- Choreography 暂不进入产品路线。

## 26. 产品决策记录

| 决策 | 结论 |
| --- | --- |
| ADPS 定位 | 设计分类法、编译规范、发布治理门，不是运行时依赖 |
| Embabel 定位 | 借鉴 typed planning 与 process model，不替换现有框架 |
| 技术主栈 | 保持 Python + LangGraph + 现有数据库 |
| 生产默认规划 | STATIC_DAG / FIXED |
| 动态规划 | 只在认证 Action 集内的受限规划岛 |
| 写操作 | PREPARE → APPROVE → EXECUTE → VERIFY，必要时 COMPENSATE |
| 机械状态 | 只从结构化输入、程序状态与 Tool Receipt 产生 |
| HITL | 持久等待、可恢复、审批后重校验 |
| 成功判断 | Goal + Outcome + External Acceptance，而非模型自报 |
| Trace | 结构化决策与证据，不记录隐藏思维链 |
| 能力发布 | DRAFT → CANDIDATE → ACTIVE，依赖变化失效 |
| Multi-Agent | 单 Agent 基线达标后再扩大，交接只传 HandoffPacket |
| C6 Choreography | 暂不做 |
| 本轮范围 | 仅规划文档，无代码、数据库或 UI 修改 |

## 27. 最终建议

本项目最值得吸收的不是某个单独的 Agent 算法，而是一套职责分离：

~~~text
模型：
  理解目标
  生成候选计划
  处理语义与内容
  在受限集合内做判断

程序：
  保存精确状态
  验证依赖和权限
  控制审批与执行
  保证幂等和恢复
  生成收据
  验证外部结果
  记录审计
~~~

只有完成这层分离，Agent OS 才能从“会工作”走向“企业愿意让它工作”。

本 PRD 建议作为 ADPS / Embabel 融合方向的唯一主规划。后续每个里程碑分别派生实现 Spec、数据迁移、测试矩阵与安全评审，不把未实现能力回写成当前能力。
