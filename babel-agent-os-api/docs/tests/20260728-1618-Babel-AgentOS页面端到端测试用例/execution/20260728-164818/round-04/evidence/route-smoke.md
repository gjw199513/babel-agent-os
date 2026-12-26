# 第四轮全量路由回归

- 浏览器地址：http://127.0.0.1:52300
- 路由总数：47（拆分为 4 个短批次以保留每个页面的实际观察结果）
- 错误：0
- 结果：所有路由均到达预期页面或预期错误页；/space/workflows/spec-to-graph 按用例预期回到工作流列表。

| 路由 | 最终 URL | 页面关键标题 |
|---|---|---|
| /auth/login | /auth/login | — |
| /auth/register | /auth/login | — |
| /auth/authorize/github | /auth/login | — |
| /errors/403 | /errors/403 | — |
| /errors/404 | /errors/404 | — |
| /home | /home | 把常用工作，放在手边、我的项目、E2E-R01-项目-工作台联动、Claude Code｜隔离多文件重构沙箱 |
| /home/projects/019fa7ec-22c6-74b5-9ecc-b0c39a14ffc9 | /home/projects/019fa7ec-22c6-74b5-9ecc-b0c39a14ffc9 | E2E-R01-项目-工作台联动、全部资产 |
| /space/chat-services | /space/chat-services | 对话式服务 |
| /space/chat-services/019fa7ed-9b4e-7a88-80df-a0f7b842f204 | /space/chat-services/019fa7ed-9b4e-7a88-80df-a0f7b842f204 | Agent 设定、长期记忆 |
| /space/chat-services/019fa7ed-9b4e-7a88-80df-a0f7b842f204/published | /space/chat-services/019fa7ed-9b4e-7a88-80df-a0f7b842f204/published | — |
| /space/chat-services/019fa7ed-9b4e-7a88-80df-a0f7b842f204/analysis | /space/chat-services/019fa7ed-9b4e-7a88-80df-a0f7b842f204/analysis | — |
| /web-chat-services/aIcrI35FEgxQCEfy | /web-chat-services/aIcrI35FEgxQCEfy | — |
| /space/workflows | /space/workflows | 工作流 |
| /space/workflows/019fa814-f46a-7f52-ab22-0799a00a9f1c | /space/workflows/019fa814-f46a-7f52-ab22-0799a00a9f1c | — |
| /space/workflows/spec-to-graph | /space/workflows | 工作流 |
| /space/workflows/graph-copilot | /space/workflows/graph-copilot | Graph Copilot、Graph Copilot、改图意图、Graph Patch 预览 |
| /space/workflows/multi-agent | /space/workflows/multi-agent | 多 Agent 编排 |
| /space/agent-orchestration/019fa845-1837-705e-893a-9179fca5b794 | /space/agent-orchestration/019fa845-1837-705e-893a-9179fca5b794 | — |
| /space/datasets | /space/datasets | 知识库 |
| /space/datasets/019fa81a-55db-7c32-98f6-25489031be60/documents | /space/datasets/019fa81a-55db-7c32-98f6-25489031be60/documents | E2E-R03-知识库-文档检索 的文档 |
| /space/datasets/019fa81a-55db-7c32-98f6-25489031be60/documents/019fa81b-f15b-798c-8990-a9361ee70758/segments | /space/datasets/019fa81a-55db-7c32-98f6-25489031be60/documents/019fa81b-f15b-798c-8990-a9361ee70758/segments | E2E-R03-知识库文档.md 的片段 |
| /documents | /documents | — |
| /documents/create | /documents/create | — |
| /segments | /segments | — |
| /space/data-assets | /space/data-assets | 数据资产 |
| /space/data-assets/019f6886-5363-72af-aa08-001d87bcf1fc | /space/data-assets/019f6886-5363-72af-aa08-001d87bcf1fc | 数据资产 |
| /space/tools | /space/tools | 工具 |
| /runtime-configs | /runtime-configs | 配置中心、AWS S3 Storage 配置、Azure Blob 存储 配置、Bright Data Web Scraper 配置 |
| /space/structured-services | /space/structured-services | 结构化服务 |
| /space/structured-services/019fa825-4ea1-7a14-9ae3-164df681cab3 | /space/structured-services/019fa825-4ea1-7a14-9ae3-164df681cab3 | E2E-R03-结构化服务-工作流提交 |
| /space/structured-services/019fa825-4ea1-7a14-9ae3-164df681cab3 | /space/structured-services/019fa825-4ea1-7a14-9ae3-164df681cab3 | — |
| /space/structured-services/019fa825-4ea1-7a14-9ae3-164df681cab3/published | /space/structured-services/019fa825-4ea1-7a14-9ae3-164df681cab3/published | E2E-R03-结构化服务-工作流提交、执行结果、历史记录 |
| /space/structured-services/019fa825-4ea1-7a14-9ae3-164df681cab3/analysis | /space/structured-services/019fa825-4ea1-7a14-9ae3-164df681cab3/analysis | E2E-R03-结构化服务-工作流提交 - 使用统计、总执行次数、成功率、平均执行时间 |
| /prompts | /prompts | 提示词管理 |
| /prompts/019fa7f0-572f-74fa-b53e-26b5ada97cd9 | /prompts/019fa7f0-572f-74fa-b53e-26b5ada97cd9 | — |
| /skills | /skills | Skill 资产管理 |
| /skills/019fa840-8c9e-73d9-a442-a0616f692cc5 | /skills/019fa840-8c9e-73d9-a442-a0616f692cc5 | — |
| /space/assets | /space/assets | 模板与方案 |
| /space/assets/019fa834-955c-7e40-8aac-d02bfe5e2680 | /space/assets/019fa834-955c-7e40-8aac-d02bfe5e2680 | E2E-R03-CodeFirst-平均值-回归2 |
| /space/templates-solutions | /space/templates-solutions | 模板与方案 |
| /store/tools | /store/tools | 工具广场 |
| /store/chat-services | /store/chat-services | 对话式服务广场 |
| /store/workflows | /store/workflows | 工作流广场 |
| /store/multi-agent | /store/multi-agent | 多 Agent 模板广场 |
| /openapi | /openapi | 开放API、概览、准备工作、基础使用 |
| /openapi/api-keys | /openapi/api-keys | 开放API |
| /packages/redeem | /packages/redeem | 官方资源 |
