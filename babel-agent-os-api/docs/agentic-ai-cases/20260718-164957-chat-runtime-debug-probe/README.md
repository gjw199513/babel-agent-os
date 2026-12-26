# Agentic AI 对话服务：真实调试调用记录

> 运行编号：`20260718-164957`  
> 已关联的完整本地业务验收：[README.md](/Users/guojingwei/develop/ai-project/babel-agent-os/babel-agent-os-api/docs/agentic-ai-cases/20260718-162459-chat-service-acceptance/README.md)。本次只测真实对话入口，避免重复执行已保留的 CRM/重构/量化业务链路。

## 真实调用结果

| 对话服务 | 调用状态 | SSE 事件数 | 配置 Workflow | 已发布 Workflow | 可运行 Workflow 工具 | 案例工具事件 | 异常 |
|---|---|---:|---:|---:|---:|---|---|
| 小红书图文自动发布 | failed | 4 | 2 | 0 | 0 | 无 | TimeoutError |
| 财务票据自动化 | succeeded | 123 | 2 | 0 | 0 | 无 | 无 |
| 多平台智能早报 | succeeded | 342 | 2 | 0 | 0 | 无 | 无 |
| CRM Assistant｜会议资产沉淀 | succeeded | 95 | 2 | 0 | 0 | 无 | 无 |
| Claude Code｜隔离多文件重构沙箱 | succeeded | 120 | 2 | 0 | 0 | 无 | 无 |
| AI Quant CLI｜本地量化投研 | succeeded | 148 | 2 | 0 | 0 | 无 | 无 |
| GitHub 密钥巡检与自愈 | succeeded | 133 | 2 | 1 | 0 | 无 | 无 |
| Security Guardian | succeeded | 169 | 2 | 1 | 0 | 无 | 无 |

每个 `.sse` 文件都保留了完整返回；若发生超时或运行时异常，`05-debug-chat-results.json` 保存异常类型、消息和调用栈。

## 配置保持与运行时可用性

- `配置 Workflow` 是对话服务草稿配置中实际保存的两条候选路线；此数字用于发现配置读取时被意外删写的问题。
- `已发布 Workflow` 是通用运行时允许进入执行阶段的路线数。草稿 Workflow 会保留在资产配置中，但不会直接执行。
- `可运行 Workflow 工具` 还要求 Workflow 图可构建；它为 0 时，SSE 只能证明模型可响应，不能证明流程被调用。

## 判定规则

- 有 SSE 文本不等于案例可用；必须同时看到案例工具或 Workflow 的调用事件，才能宣称对话服务驱动了案例流程。
- 当前 `worker/local_fixture` 未被通用运行时实例化时，正常预期是没有案例工具事件；这必须保留为平台 TODO。
- 单个调用上限为 45 秒，超时会作为真实失败证据保存，其他案例继续运行。

## 运行时观察（不阻断主 SSE）

首轮探针（`20260718-163404`）中，Security Guardian 调用结束后，后台对话标题生成器期望模型返回 JSON，但模型返回了普通文本，产生 `OutputParserException`。主 SSE 已完整返回，因此这不是调用成功依据或失败掩盖；影响是会话标题可能没有更新。后续应为标题生成增加纯文本降级逻辑，并把该异常纳入运行时回归。
