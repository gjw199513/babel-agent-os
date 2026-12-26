# Agentic AI 第 12–20 节：对话服务与双 Workflow 本次验收记录

> 运行编号：`20260718-162400`  
> 原始过程保存在本目录的 JSON、子目录中的原始产物和命令 stdout/stderr 中；本文件只提供人工审核索引。

## 结论先看

- 8 个案例的本地业务基线/夹具路线已按同一 SOP 样例重新执行，原始返回已保留。
- 现阶段不能把它们写成“可在对话窗口完成端到端执行”：本账号没有可解析的聊天模型配置，且 8 个 `worker/local_fixture` 工具在通用对话运行时尚未被实例化。
- 对于第 19、20 节，SpecToGraph 控制候选缺少必要安全节点，结果明确为 `not_qualified`；这是有效测试发现，不是成功。

## 逐案例矩阵

| 案例 | 本地业务路线 | SpecToGraph 结论 | 对话运行时 | 阻塞原因 |
|---|---|---|---|---|
| 小红书图文自动发布 | succeeded | needs_human_review | blocked | chat_service_not_published, worker_local_fixture_not_dispatched_by_chat_runtime |
| 财务票据自动化 | succeeded | needs_human_review | blocked | chat_service_not_published, worker_local_fixture_not_dispatched_by_chat_runtime |
| 多平台智能早报 | succeeded | needs_human_review | blocked | chat_service_not_published, worker_local_fixture_not_dispatched_by_chat_runtime |
| CRM Assistant｜会议资产沉淀 | succeeded / succeeded | partial_todo | blocked | chat_service_not_published, worker_local_fixture_not_dispatched_by_chat_runtime |
| Claude Code｜隔离多文件重构沙箱 | succeeded / succeeded | partial_todo | blocked | chat_service_not_published, worker_local_fixture_not_dispatched_by_chat_runtime |
| AI Quant CLI｜本地量化投研 | succeeded / succeeded | partial_todo | blocked | chat_service_not_published, worker_local_fixture_not_dispatched_by_chat_runtime |
| GitHub 密钥巡检与自愈 | passed | not_qualified | blocked | chat_service_not_published, worker_local_fixture_not_dispatched_by_chat_runtime, some_bound_workflows_not_published_or_not_runtime_buildable |
| Security Guardian | passed | not_qualified | blocked | chat_service_not_published, worker_local_fixture_not_dispatched_by_chat_runtime, some_bound_workflows_not_published_or_not_runtime_buildable |

## 如何审核原始过程

- `00-inputs-and-source-contracts.json`：8 个源文件位置与本次验收口径。
- `01-business-lessons12-14.json`：小红书、票据、早报的共同输入、原始规则断言和候选图对比。
- `02-business-lessons15-18/`：CRM、隔离重构、量化投研的每条路线 `attempt-NN`，包含命令、stdout/stderr 和产物清单。
- `03-business-lessons19-20.json`：密钥巡检与安全治理的脱敏夹具结果、治理状态和节点缺口。
- `04-chat-runtime-preflight.json`：每个实际对话服务记录在同一运行时装配步骤里的模型、工具、Workflow 返回与阻塞原因。

## 本轮没有越过的边界

- 未登录或发布小红书，未调用飞书/邮件/新闻外部生态。
- 未访问真实 GitHub 仓库、未修改用户工作树、未 commit/push/PR。
- 未修改生产配置；安全案例仅使用一次性本地夹具和脱敏证据。
- 未在模型未配置的情况下伪造一条对话结果；运行时预检会保留真实阻塞响应。

## 后续解除条件

1. 为当前账号配置并验证一个聊天模型，再重跑 `04-chat-runtime-preflight.json`。
2. 为 `worker/local_fixture` 实现受控 LangChain 工具适配/调度，要求返回真实 tool-call 事件和结构化证据。
3. 将通过运行时验证的工作流发布，并用同一输入在调试对话中回归。
4. 第 19、20 节先补齐缺失的安全节点，再允许将 SpecToGraph 路线标为合格。
