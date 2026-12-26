# AgentOS 运行监控协议与外部 Agent 接入待办

> 2026-07-17 核查：`[x]` 当前 Workflow/多 Agent/对话服务已有 AgentSeek 风格本地事件适配；`[~]` 这不是 OTel/OTLP 或外部 Agent 平台接入；`[ ]` RunEvent、轨迹 UI、外部编码 Agent、企业插件和监控中心保留。详见 [核查归档](20260717-To-do与代码核查归档.md)。

> 状态：后续增强，不阻塞当前 Graph 版本管理、Graph Copilot 和多 Agent MVP 实现

## 背景

AgentOS 后续需要监控工作流、Agent、工具调用和外部编码 Agent 的中间过程。目标不是直接引入一个完整监控平台，而是基于统一采集协议和本地事件存储，生成 AgentOS 自己的监控页面。

监控页面应服务于产品语义：运行历史、节点状态、Agent 步骤、工具调用、模型调用、成本、耗时、错误、偏航判断、Graph Patch 调试上下文和历史回放。外部平台只能作为采集源、调试工具或企业端可选插件，不应成为 AgentOS 页面和运行历史的唯一事实源。

## 当前判断

- OpenTelemetry / OTLP 可以作为 AgentOS 的统一采集协议，而不是最终产品模型。
- AgentOS 应定义自己的 RunEvent 产品事件模型，再把 OTel、SDK stream、hooks 和各类平台事件转换进来。
- Codex 和 Claude Code 已经具备 OTel 导出能力，后续可以作为首批外部 Agent 监控接入对象。
- Claude Code SDK 还可以通过 message stream、hooks 和 SDK 层事件做更细粒度采集。
- AgentSeek 支持该方向，但支持点主要在模板生成的 LangChain 应用进程中，而不是 AgentSeek / Bub gateway 核心层统一导出全量 OTel。
- 当前阶段暂不实现完整监控抽象层，但实现工作流与 Agent 监控时必须保持抽象意识：采集、转换、存储、展示、偏航判断应拆成清晰函数和模块，避免把 AgentSeek、LangChain、Workflow 运行逻辑和页面展示混在一起。
- 第一版直接使用 AgentSeek 作为 Workflow / LangGraph 监控的规范和采集实现，避免只靠自研零散埋点导致后续扩展困难。
- 当前不封装多平台工厂，也不做多监控平台 adapter 体系；代码只需要围绕 AgentSeek 模式做清晰模块拆分，为后续扩展留下边界。
- 第一版监控先只解决 LangGraph / Workflow 这部分运行轨迹，不扩展到完整多 Agent 监控、外部编码 Agent 监控或企业级调试平台。
- 多 Agent 监控结构方向是可用的，但放到下一版本更新，不进入当前第一版监控范围。
- Graph Copilot 调试、偏航定位、自动修复建议和 Graph Patch 联动先列入后续待办；更完整的调试分析能力可以作为企业版能力保留。
- IndexedDB 应作为前端本地缓存和本地体验增强层使用，不作为运行监控的事实源；监控历史、节点轨迹和需要跨浏览器/跨设备查看的数据仍必须进入 AgentOS 后端数据库。

## 第一版范围

第一版只做 Workflow / LangGraph 运行过程监控：

- 查看一次 workflow run 的整体状态、开始时间、结束时间、耗时和最终结果。
- 查看节点级运行轨迹，包括节点顺序、节点状态、输入输出摘要、耗时和错误。
- 查看 LangGraph / Workflow 内部必要的 step / edge / transition 信息，用于理解流程实际怎么跑。
- 保存运行历史，允许用户在执行完成后回看本次运行过程。
- 页面以“运行轨迹可见”为主，不做复杂调试判断和自动修复。
- 本地版默认完整保存节点输入、输出、模型返回、工具结果和错误信息，页面默认折叠，只在用户展开时查看详情。
- 运行轨迹展示不要做成火焰图。首版应尽量采用树形流程、流程看板或节点摘要列表，让普通用户能直观看懂执行顺序、节点状态和耗时分布。
- 每个节点优先展示摘要信息：节点名称、状态、耗时、输入输出摘要、错误摘要；展开后再展示完整输入输出、模型调用、工具调用和更细的耗时信息。
- 首版监控入口优先放在 Workflow 调试 / 运行结果页，让用户执行完即可看到本次运行轨迹。
- 同时保留轻量运行历史入口，用于查看过去执行记录，但首版不做完整独立监控中心。
- 运行历史主存储放在 AgentOS 自己的本地数据库中，单独设计合理的监控表结构。
- AgentSeek 作为首版采集和规范化实现，采集结果转换并落到 AgentOS 本地监控表；第一版监控页面仍以 AgentOS 本地表为事实源。
- 第一版本地运行不引入 OceanBase、PostgreSQL 或额外外部存储依赖，避免给本地用户增加安装和运维负担。
- 但数据库设计和迁移必须保持 PostgreSQL 兼容：本地默认 SQLite 可以直接使用，企业端切回 PostgreSQL 时不应重做表模型；OceanBase 是否使用留到后续企业版评估。

第一版暂不做：

- 多 Agent 专用监控看板。
- Agent 决策解释、移交原因分析和协作质量评估。
- 独立统一监控中心。
- Graph Copilot 自动诊断、偏航判断和 Patch 建议。
- Codex / Claude Code / Claude SDK / GitHub Copilot 等外部编码 Agent 接入。
- 企业级实时监控、权限审计、合规留痕、跨团队指标和第三方观测平台插件。

## AgentSeek 选择理由

AgentSeek 作为当前本地监控方向的首版实现选择，但选择理由不是“它已经比 Langfuse / LangSmith 更成熟”，而是它更符合当前阶段的产品、生态和合作目标：

- AgentSeek 虽然是新框架，但用户可接受该风险；框架较新不构成阻塞，因为当前只需要本地可用、够用、可快速验证的 Workflow / LangGraph 过程监控。
- AgentSeek 主要兼容 LangChain、LangGraph、DeepAgents 等 LangChain 生态，而 AgentOS 当前重点监控对象也主要是 Workflow / LangGraph 这条线。
- AgentSeek 的作者和相关课程作者在 LangChain 中文生态中有背书和影响力，使用该框架有助于后续建立合作、获得指导和形成推广机会。
- AgentSeek 与 Harness 课程和相关开源规范组织存在生态连接，使用该框架有助于 AgentOS 进入更明确的 LangChain / Agent Harness 讨论语境。
- 提前引入 AgentSeek 可以建立团队编码规范，减少后续开发忘记埋点或各自写一套监控逻辑的问题。
- 引入 AgentSeek 的安装成本主要是 Python 包级别，不应与 OceanBase 这类额外基础设施依赖混为一谈。
- 当前本地版不追求完整企业级监控能力；第一版只需要覆盖 Workflow / LangGraph 相关运行过程，多 Agent 协同监控放到下一版本。
- 更复杂的实时监控、跨团队治理、深度成本分析、合规审计和企业观测平台集成应保留为后续企业版价值。
- 因此 AgentSeek 是首版 Workflow 监控的直接实现路径，但仍不是 AgentOS 监控协议本身。
- 即使 AgentSeek 推荐或支持 OceanBase / seekdb 等存储，AgentOS 第一版也不跟随引入；本地版只做轻量监控，优先复用现有本地数据库。

当前原则：

```text
AgentSeek = 第一版 Workflow / LangGraph 监控的规范化采集实现
AgentOS RunEvent = AgentOS 自己的产品事件模型
OTel / SDK stream / hooks / tapestore = 可插拔输入源
AgentOS DB = 首版监控页面事实源
```

## IndexedDB / 本地缓存边界

IndexedDB 的定位是本地浏览器缓存，用来承载“只对当前浏览器有意义、丢失也不影响平台事实记录”的数据。它可以减少后端表的杂质，也能提升本地调试和重复操作体验。

适合放入 IndexedDB 的数据：

- Pin / 盯住类本地状态：例如用户在本浏览器盯住过哪些运行结果、节点或调试输入，下次打开时提示“已盯住 N 条，是否取消或继续使用”。
- Workflow 调试草稿：节点调试输入、临时参数、最近一次表单填写内容、未提交的本地编辑状态。
- 页面交互状态：监控面板展开/折叠状态、最近查看的 trace、节点详情展开状态、筛选条件、排序方式。
- 轻量运行快照缓存：最近查看过的 run trace 摘要或详情缓存，用于页面快速回显；真实历史仍以后端数据库为准。
- 一次性或短周期缓存：导入过程的临时解析结果、Spec-to-Graph 草稿预览、前端生成的中间态数据。

不适合只放 IndexedDB 的数据：

- Workflow 运行监控历史、节点执行轨迹、模型调用、工具调用、错误详情和耗时统计。
- 需要跨浏览器、跨设备、跨服务器或团队共享查看的数据。
- 企业端审计、合规留痕、权限相关、成本结算和长期分析数据。
- 任何需要作为后端 API 事实源、可回放、可导出或可被 Agent / Copilot 读取的数据。

降级策略：

- 首选 IndexedDB，适合较多本地缓存和结构化对象。
- 如果 IndexedDB 不可用，可降级到 LocalStorage 保存少量状态和索引；LocalStorage 只适合小数据，不保存大 JSON、完整 trace 或大量历史。
- 如果 LocalStorage 也不可写，再降级到 SessionStorage，作为当前浏览器会话内的最低保底体验。

实现原则：

- IndexedDB key 应至少包含 account、workspace、workflow、version 或 graph 标识，避免不同用户、空间和工作流之间串数据。
- 本地缓存需要 schema version、TTL 和清理策略，用户退出登录或切换本地账号时应清理敏感缓存。
- IndexedDB 中的监控快照只作为 UI 加速缓存，刷新或冲突时以后端数据库返回结果覆盖。
- 不因为 IndexedDB 存在而减少后端监控表的数据完整性；它解决的是本地体验和数据库减负，不解决监控事实存储。

当前已落地：

- 通用 `localCache` 前端封装，提供 IndexedDB 优先、LocalStorage / SessionStorage 兜底的 CRUD 接口。
- Workflow 运行监控面板状态：抽屉打开状态、最近选择的 trace、展开节点。
- Workflow 节点调试盯住状态：盯住关系本地化，后端仍保存调试历史事实。
- Workflow 调试输入草稿：打开调试面板时恢复本浏览器上次输入。
- Workflow 画布视图状态：缩放、位置、选中节点和右侧配置面板打开状态。
- 模型对比临时条件：选中节点、候选模型、输入上下文、温度、最大输出和全屏状态。
- 模型对比盯住状态：对比结果本身仍在后端，盯住关系本地化。

后续可继续迁移到 IndexedDB 的候选项：

- 节点配置面板未保存草稿，但需要先梳理与自动保存、Graph 版本和节点 Info 组件提交时机的关系。
- Spec-to-Graph / Graph Copilot 生成中间态，包括 Mermaid 草稿、节点摘要、问答草稿和用户未确认的改图建议。
- 导入/上传过程临时解析结果，但文件本体和需要复用的资产仍应进入后端或对象存储。

## AgentSeek 兼容性核对

本轮源码和文档核对结论：

- AgentSeek `docs/guides/observability-tracing.md` 将 trace target 分为 LangSmith cloud、AgentSeek console 和 Phoenix。
- AgentSeek 明确说明 `langchain/default` 模板包含本地 OpenTelemetry export to Phoenix。
- 该模板使用 `AGENTSEEK_OTEL_ENABLED`、`AGENTSEEK_OTEL_SERVICE_NAME`、`AGENTSEEK_OTEL_PROJECT_NAME`、`AGENTSEEK_OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` 等变量。
- 模板生成的 `observability.py` 使用 `openinference.instrumentation.langchain.LangChainInstrumentor`、`opentelemetry.sdk.trace.TracerProvider` 和 `OTLPSpanExporter`。
- 文档说明 Bub 和 gateway 只转发消息，tracing 注册在 LangChain application process 内。
- AgentSeek upstream CI 会启动 Phoenix + OceanBase seekdb，发送多个 OpenTelemetry root spans，并验证 trace marker 持久化到 Phoenix schema。

因此，AgentSeek 可以作为 AgentOS 首版 Workflow 监控的直接实现选择，但不能假设它已经提供“对所有 AgentSeek/Bub runtime 的统一 OTel 切面”。后续接入应验证能否把 AgentSeek 的 template-level OTel、AG-UI stream events、tapestore 数据和 AgentOS RunEvent 模型稳定映射起来。

## 建议架构

```text
Codex OTel
Claude Code OTel
Claude Code SDK stream/hooks
AgentSeek template OTel / AG-UI events / tapestore
AgentOS Workflow hooks
        |
        v
AgentSeek-based Telemetry Adapter
        |
        +--> AgentOS RunEvent / RunStep / ToolCall / ModelCall / DeviationCheck tables
        +--> optional OTLP Collector
        +--> optional Laminar / Phoenix / Langfuse / enterprise observability backend
```

## 暂缓待办

### AgentOS RunEvent 模型

- 定义统一事件类型：workflow run、node run、agent step、model call、tool call、handoff、permission decision、deviation check、error、cost usage。
- 定义事件层级：trace/run、span/step、event/detail。
- 定义事件与 WorkflowResult、Pin Run、Graph Version、Graph Patch 的关联字段。
- 定义输入输出内容的脱敏、截断和本地保留策略。
- 第一版 RunEvent 模型先以 workflow run、node run、edge transition、model call、tool call、error、cost usage 为核心；agent step、handoff、permission decision、deviation check 先预留概念，不要求完整实现。
- 第一版需要单独建监控相关表，建议至少拆分 workflow run、node run / step、event detail、model/tool usage 这几类数据，避免把所有 JSON 混在一张大表里。
- 本地版表结构应便于后续迁移到 PostgreSQL、OceanBase 或企业观测插件；其中 PostgreSQL 是企业端优先兼容目标，OceanBase 只是后续可选项，当前不提前引入这些外部依赖。
- 本地版默认保存完整输入输出，便于用户调试和回看；摘要字段用于列表和节点卡展示，完整字段用于展开详情。
- 企业版再补充更细的脱敏规则、权限控制、保留周期、敏感字段过滤和审计策略。

### 运行轨迹 UI

- 首版避免火焰图，降低普通用户理解成本。
- 优先采用树形流程、流程看板或按执行顺序排列的节点摘要卡。
- 节点卡默认展示摘要：状态、耗时、输入输出摘要、错误摘要。
- 节点详情展开后展示完整输入输出、模型返回、工具调用、错误堆栈或错误详情。
- 耗时展示应直观说明“总耗时”和“具体慢在哪里”，可以用简化进度条、耗时标签或节点内局部耗时列表，不做复杂性能剖析图。

### OTel / OTLP 接入

- 设计本地 OTLP receiver 或 lightweight adapter。
- 验证 Codex OTel 事件到 AgentOS RunEvent 的字段映射。
- 验证 Claude Code OTel metrics/logs/traces 到 AgentOS RunEvent 的字段映射。
- 决定是否在本地开发环境引入 OpenTelemetry Collector，或先由 AgentOS API 直接接收 OTLP / webhook。
- 评估 OpenInference 语义字段是否作为 AgentOS 内部标准映射参考。

### AgentSeek 首版接入

- 用 `langchain/default` 模板生成一个最小项目，开启 `AGENTSEEK_OTEL_ENABLED=true`。
- 将 `AGENTSEEK_OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` 指向 AgentOS 本地 adapter 或临时 OTel Collector。
- 验证 LangChain agent、tool call、model call、usage 是否能完整进入 trace。
- 验证 AG-UI stream events 中的 `text`、`tool_call`、`tool_result`、`usage`、`error` 是否能补齐 OTel 不覆盖的产品事件。
- 验证 tapestore / SQLAlchemy 存储是否能作为历史回放或审计补充，而不是替代 AgentOS 自己的运行历史表。
- POC 不要求安装 OceanBase / seekdb；如需验证持久化，优先使用 AgentOS 本地数据库或轻量 SQLite 路径。
- 验证 AgentSeek 是否能在不污染 AgentOS Workflow 运行逻辑的前提下作为独立 adapter 接入。
- 验证 AgentSeek 带来的展示、推广和生态合作价值是否足以覆盖新框架引入风险。
- 首版优先实现 LangGraph / Workflow 路径，不优先验证多 Agent 专用能力。
- 不需要封装工厂函数或多平台切换层；当前只有 AgentSeek 一个监控实现，只要求采集、转换、存储、展示模块边界清楚。

### 外部编码 Agent 监控

- Codex：验证 OTel log/metrics 能否覆盖 conversation、API request、SSE event、tool decision、tool result。
- Claude Code CLI：验证 OTel metrics/logs/traces、hooks 和 traceparent 传播。
- Claude Code SDK：验证 Python / TypeScript SDK message stream、hooks 和 custom tool handler 的可采集字段。
- GitHub Copilot / 其他编码 Agent：后续只接入已支持 OTel / OTLP 或具备稳定 hooks / event stream 的对象。

### 企业端插件策略

- 本地版默认使用 AgentOS DB + 本地监控页面。
- 企业端可以增加 OTLP exporter，将同一批 RunEvent 导出到客户已有观测平台。
- 企业版可以再讨论 PostgreSQL、OceanBase、OpenSearch、ClickHouse 或客户已有观测存储，不影响本地版轻量方案。
- 外部平台优先作为插件接入，例如 Laminar、Phoenix、Langfuse、Datadog、New Relic、Grafana、SigNoz、Jaeger。
- 插件只影响采集和导出，不应改变 AgentOS 内部运行历史和页面模型。

### 统一监控中心

- 首版不单独建设统一监控中心，避免在还没有多 Agent 监控结构前过度抽象。
- 当后续 Agent 调试、多 Agent 协同轨迹和 Agent 决策解释成熟后，再把 Workflow 监控、多 Agent 监控和外部 Agent 监控统一成独立监控模块。
- 多 Agent 监控是后续重点热点方向，应保留独立演进空间。

## 建议优先级

1. Workflow / LangGraph 运行轨迹的 RunEvent 最小模型。
2. AgentSeek 在 LangGraph / Workflow 路径下的首版接入。
3. Workflow run、node run、edge transition、model call、tool call 的历史保存和页面展示。
4. Workflow 调试 / 运行结果页中的本次运行轨迹入口，以及轻量运行历史入口。
5. 多 Agent 监控结构和 Agent 决策解释，放到下一版本。
6. Graph Copilot 调试、偏航判断、Patch 建议和企业端观测插件，放到后续或企业版。
