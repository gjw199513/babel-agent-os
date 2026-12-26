# AgentOS LangChain/LangGraph/DeepAgents 协议能力落地待办

> 2026-07-17 核查：`[x]` `create_agent`、持久化 checkpointer、`SummarizationMiddleware`、可注入 middleware、`messages/updates` 流；`[~]` 扩展参数已有入口但完整产品契约未闭环；`[ ]` custom/interrupt、Store、HITL 恢复、终端和共享状态保留。详见 [核查归档](20260717-To-do与代码核查归档.md)。

## 目标

充分复用 LangChain、LangGraph 和 DeepAgents 的底层能力，把 Babel AgentOS 的产品能力建立在官方运行时协议之上，减少自研 Agent 引擎和重复维护成本，同时保留 Hermes、OpenClaw 等产品形态之外的审核、统计、可编辑记忆、渠道协议和企业持久化能力。

本待办只覆盖对话式 Agent 运行时及其上下游协议。节点式 Workflow 继续使用 LangGraph `StateGraph`；DeepAgents 继续使用 `create_deep_agent`，不为了统一名称而强行改成 `create_agent`。

## 当前已完成

- [x] 对话式 Agent 统一通过 `AgentRuntime` 调用 LangChain `create_agent`。
- [x] Web、Assistant、OpenAPI、微信、对话调试和多 Agent 对话节点统一接入 `AgentRuntime`。
- [x] AgentRuntime 支持 LangChain middleware 扩展。
- [x] LangGraph checkpointer 支持 SQLite、PostgreSQL、Redis，生产环境不默认使用 InMemorySaver。
- [x] `AgentConfig.create_agent_kwargs` 支持向 `create_agent` 透传扩展参数。
- [x] 流式协议切换到 LangGraph V2，当前兼容 `messages` 和 `updates` 两类事件。
- [x] 保留现有 `AgentThought`、SSE、AgentSeek、审核、停止、超时和数据库落库协议。
- [x] 当前长期记忆继续使用可编辑的 `Conversation.summary` 过渡方案。

## P0：协议完整接入

### 1. V2 流式事件协议完善

- [ ] 将 V2 的 `custom` 事件映射到 AgentOS SSE，用于工具进度、终端输出、阶段状态和自定义业务事件。
- [ ] 将 V2 的 `interrupt` 事件映射为明确的 AgentOS 中断事件，定义暂停、恢复、拒绝、编辑和批准的数据结构。
- [ ] 为 `ns` 字段建立子图/子 Agent 来源映射，支持未来多 Agent 事件追踪而不修改基础 SSE 协议。
- [ ] 评估是否统一使用 V2 `StreamPart` 作为内部事件对象，再向前端投影现有 `AgentThought`。

验收条件：同一次 Agent 执行可以同时输出 token、工具调用、工具结果、custom 进度和 interrupt；旧前端在只消费现有事件时仍保持兼容。

### 2. `create_agent` 返回能力

- [ ] 为 `response_format` 定义 AgentOS 的结构化结果承载字段，不把结构化结果丢失在 `AgentThought.message` 中。
- [ ] 为 `state_schema` 定义产品侧扩展状态白名单，避免任意业务字段进入持久化状态。
- [ ] 为 `debug`、`cache`、`name` 等运行参数建立配置来源、权限和审计规则。
- [ ] 明确 `create_agent_kwargs` 中运行时保留字段（model/tools/middleware/context_schema/checkpointer）不可被业务配置覆盖。

验收条件：结构化输出可以通过同步返回、流式结束事件和数据库记录三种路径读取；无效 schema 或不允许的参数会在 Agent 启动前失败。

### 3. Middleware 能力目录

- [ ] 将审核、AgentSeek、事件投影、长期记忆提示注入、工具错误处理拆分成可独立启停的 middleware/adapter。
- [ ] 评估 LangChain 内置 `SummarizationMiddleware`、`HumanInTheLoopMiddleware`、`PIIMiddleware`、Retry middleware 的适用范围。
- [ ] Babel 业务审核规则继续支持关键词拦截、预设回复和输出脱敏，不因替换为通用 Guardrail 而改变现有行为。
- [ ] 建立 middleware 顺序、异常传播、流式事件和持久化影响的测试矩阵。

验收条件：新增一个 middleware 不需要修改 AgentRuntime 主循环；启停某个 middleware 不改变其他已有能力。

## P1：记忆、持久化与终端能力

### 4. LangGraph Store 预留与接入评估

- [ ] 为 `AgentRuntime` 增加应用级 Store 注入和生命周期管理，支持与 checkpointer 同时存在。
- [ ] 明确 checkpointer（线程级短期状态）与 Store（跨线程长期数据）的边界。
- [ ] 在当前 `Conversation.summary` 过渡记忆之外，设计 Store 的用户、Agent、工作区和权限命名空间。
- [ ] 未经产品记忆方案确认，不替换现有可编辑长期记忆。

验收条件：Store 可以在不影响当前对话历史和 summary 编辑能力的前提下以可选方式启用；SQLite/PostgreSQL/Redis 的持久化策略有明确映射。

### 5. OpenClaw 风格长文件记忆方案

- [ ] 定义长期记忆文件的格式、目录、版本、并发写入和回滚规则。
- [ ] 设计记忆提取、合并、冲突解决、用户手工修改和 Agent 读取的工具/middleware 边界。
- [ ] 明确长文件记忆与 LangGraph Store、Conversation.summary、知识库的职责差异。
- [ ] 支持从当前 summary 过渡迁移，但不在迁移前删除旧数据。

验收条件：用户可以查看、修改、回滚长期记忆；进程重启、并发 Agent 和异常中断不会破坏记忆文件。

### 6. 终端与人机协作

- [ ] 将 `custom` stream 统一接入 Web、OpenAPI 和终端/CLI 传输层。
- [ ] 设计 Human-in-the-Loop 的暂停、恢复、批准、编辑、拒绝 API。
- [ ] 将 interrupt 状态写入持久化记录，支持进程重启后继续执行。
- [ ] 评估文件写入、外部 API、数据库变更等高风险工具的默认审核策略。

验收条件：Agent 可以安全暂停和恢复；终端能够显示 token、工具进度和待审批动作；审核决策可审计。

## P2：平台化扩展

### 7. LangChain/LangGraph/DeepAgents 能力对照表

- [ ] 持续维护官方能力与 Babel 能力的映射：Agent、Middleware、Store、Checkpointer、Streaming、HITL、Structured Output、DeepAgents、Subagents。
- [ ] 每次升级 LangChain/LangGraph/DeepAgents 版本时，执行 API 签名、事件格式、持久化兼容性和行为回归。
- [ ] 对 Hermes/OpenClaw 的优秀交互形态做产品层适配，不复制其底层 Agent 引擎。

### 8. 多 Agent 协作能力

- [ ] 评估 `create_agent` 作为 StateGraph 子图、SubAgent middleware 和 DeepAgents 子 Agent 的组合边界。
- [ ] 设计共享文件、统一文档输出、共享 Store 和并发锁，不把并行协作误实现为简单字符串拼接。
- [ ] 为每个子 Agent 的 `ns`、工具调用、token、费用和最终汇总建立统一追踪。

## 明确不做

- 不把节点式 Workflow 的 LLM 节点、参数提取、问题分类改成 `create_agent`。
- 不把 DeepAgents 的 `create_deep_agent` 改成普通 `create_agent`。
- 不因为 LangChain 提供通用 Store 就立即替换当前可编辑的 `Conversation.summary`。
- 不让 `AgentRuntime` 重新实现 LangChain 的 Agent 推理循环。

## 官方能力参考

- LangChain Agents：<https://docs.langchain.com/oss/python/langchain/agents>
- LangChain Middleware：<https://docs.langchain.com/oss/python/langchain/middleware/overview>
- LangChain Streaming：<https://docs.langchain.com/oss/python/langchain/streaming>
- LangGraph Persistence：<https://docs.langchain.com/oss/python/langgraph/persistence>
- LangChain Guardrails：<https://docs.langchain.com/oss/python/langchain/guardrails>
- LangChain Runtime：<https://docs.langchain.com/oss/python/langchain/runtime>
