# Babel AgentOS 已实现功能页面端到端测试用例

> 基线时间：2026-07-28 16:18 CST
> 用例状态：**已执行，详见 [最终执行报告](execution/20260728-164818/final-report.md)**
> 执行结果：2026-07-28 通过浏览器完成 4 轮回归；每轮均复测当时的全量可达页面，并对修改功能的上下游链路做回归。第四轮全量路由 47 条，页面错误 0 条。
> 测试对象：当前工作区的 Vue 页面、路由、页面调用的现有服务与已落地 Spec 主链路。
> 不包含：代码改动、接口单测替代、未路由页面、Spec 明确仍未实现的未来能力。

本套文档共包含 **247 条唯一的页面端到端用例**，分为 11 个功能模块文档；执行过程和每轮结果见 [最终执行报告](execution/20260728-164818/final-report.md)。

## 1. 使用说明与质量口径

本套用例是“页面连条型”用例：每条均从用户可见的页面、入口和操作开始，验证页面状态、请求后的结果、跨页状态和可观察错误；接口仅作为页面行为的可追踪边界，而不是脱离页面单独测试。

用例字段采用 ISO/IEC/IEEE 29119-3 的测试文档可复用模板思想，并结合 ISTQB CTFL v4.0.1 的测试设计、测试数据、风险优先级、进入/退出准则和缺陷可复现信息：

- [ISO/IEC/IEEE 29119-3:2021 — Software testing — Test documentation](https://www.iso.org/standard/79429.html)
- [ISTQB CTFL v4.0.1 Syllabus](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf)

每一行用例包含以下信息：

| 字段 | 含义与执行要求 |
| --- | --- |
| 编号 | 唯一、稳定的用例 ID；缺陷、截图、日志和回归记录均引用它。 |
| 优先级 | P0：核心数据/执行/权限链路；P1：主要功能与可恢复异常；P2：体验、边界与低频状态。P0 应先执行。 |
| 前置/数据 | 明确登录态、对象状态和准备数据；不使用真实密钥、真实业务文件或生产账号。 |
| 页面连条操作 | 按用户可执行的顺序描述。一个步骤只表达一个动作或一个可观察状态变化。 |
| 预期结果与风险 | 同时给出成功断言、失败时不能出现的副作用，以及重点观察的潜在问题。 |

通用设计技术：输入必填/非法值采用等价类与边界值；启用、发布、草稿、取消、删除、运行等状态采用状态转换覆盖；异步加载、分页、SSE、刷新和新标签页采用恢复与一致性覆盖；密钥、上传、跨对象引用和外部工具采用安全/数据完整性覆盖。

## 2. 固定前置条件与测试数据

| ID | 数据/环境 | 说明 |
| --- | --- | --- |
| ENV-01 | 本地 UI 与 API 可访问 | UI 默认 `127.0.0.1:52300`，API 默认 `127.0.0.1:52301`；本轮不要求由测试人员启动服务。 |
| U-ADMIN | 已完成首个本地管理员注册的普通测试账号 | 不在本文档或截图中记录密码、Token、Provider Key。 |
| U-ANON | 无 Token 的浏览器会话 | 用于登录拦截、公开 Web Chat 和过期会话验证。 |
| RC-OK / RC-BAD | 一条可用 / 一条故意不可用的运行时或模型配置 | RC-BAD 只用于验证页面提示和数据不被误写，不主张真实供应商连通。 |
| CS-DRAFT / CS-PUB | 草稿对话服务 / 已发布对话服务 | CS-PUB 需要允许生成 Web Chat 链接；发布渠道只准备可脱敏的测试凭据。 |
| WF-BASE / WF-CONTROL / WF-FILE | 基础 Start→LLM→End、含分支/循环、含文件处理的测试工作流 | 工作流名称、输入和输出可复用本地虚构数据。 |
| KB-01 | 含 TXT/Markdown 等小型脱敏文档的知识库 | 另备一个无法解析或格式不支持文件，用于失败路径。 |
| DA-01 | 至少两种字段类型、两行记录的数据资产 | 一行带 `_version` 的正常更新，另一行用于并发版本冲突。 |
| TOOL-API / TOOL-MCP / TOOL-CLI | 一个有效和一个故意无效的 OpenAPI、MCP、CLI 样本 | CLI 样本仅使用测试目录和最小权限，严禁选择用户家目录或生产目录。 |
| PROMPT-01 / SKILL-01 | 至少两个版本的 Prompt；一个单 `SKILL.md`、一个 ZIP/目录 Skill | 文件内容均为无敏感信息的测试文本。 |
| SS-01 | 已绑定 WF-BASE 的结构化服务 | 用于表单配置、发布后提交和执行历史。 |
| PKG-OK / PKG-BAD | 当前工作区官方包页面的合法测试包/无效文件或兑换码 | 仅验证现有“导入、兑换、已安装列表”界面，不推断会员或支付规则。 |

所有会改变数据的用例须在执行记录中写明“创建对象 ID、清理动作、保留理由”；删除测试只删除本轮创建的对象，不能使用用户现存的项目、资产、服务、文档或配置。

## 3. 文档索引与模块覆盖

| 模块 | 用例文档 | 已覆盖的页面主链 | 用例前缀 |
| --- | --- | --- | --- |
| 认证、账户与全局导航 | [01-认证、账户与全局导航.md](01-认证、账户与全局导航.md) | 注册、登录、认证回调、设置、侧栏、403/404 | AUTH / NAV / SET / ERR |
| 工作台、项目、分类与收藏 | [02-工作台、项目、分类与收藏.md](02-工作台、项目、分类与收藏.md) | 首页、项目详情、共享资产分类与收藏 | WB / CAT |
| 对话服务、发布与 Web Chat | [03-对话服务、发布与Web聊天.md](03-对话服务、发布与Web聊天.md) | 服务列表/详情、能力配置、调试、发布、渠道、公开会话、分析 | CHAT / PUB / WEB |
| 工作流编辑、调试与版本 | [04-工作流编辑、调试与版本.md](04-工作流编辑、调试与版本.md) | 列表、YAML、画布、节点、调试、Trace、模型对比、发布 | WF |
| 代码项目、图谱助手与多 Agent | [05-代码项目、图谱助手与多Agent.md](05-代码项目、图谱助手与多Agent.md) | Code First、Graph Copilot、多 Agent 列表/详情/版本/运行 | CP / GC / MA |
| 知识库、文档与数据资产 | [06-知识库、文档与数据资产.md](06-知识库、文档与数据资产.md) | 知识库、文档、分段、召回测试、RAG Flow、数据资产 | KB / DOC / SEG / DA |
| 工具、运行配置与 CLI 权限 | [07-工具、运行配置与CLI权限.md](07-工具、运行配置与CLI权限.md) | API/MCP/CLI 工具、运行时配置、用户配置 Profile、权限边界 | TOOL / RUN |
| 结构化服务 | [08-结构化服务.md](08-结构化服务.md) | 服务管理、表单配置/预览、发布页、执行历史、分析 | SS |
| Prompt 与 Skill 资产 | [09-Prompt与Skill资产.md](09-Prompt与Skill资产.md) | Prompt/版本/Diff，Skill 导入/文件树/扫描/版本/回退 | PROMPT / SKILL |
| 资产目录、内置商店、OpenAPI 与 API Key | [10-资产目录、内置商店、OpenAPI与API-Key.md](10-资产目录、内置商店、OpenAPI与API-Key.md) | 方案资产、内置目录、OpenAPI、API Key | ASSET / STORE / OAPI / KEY |
| 官方资源包兑换（当前工作区） | [11-官方资源包兑换（当前工作区）.md](11-官方资源包兑换（当前工作区）.md) | 兑换码、包文件导入、已安装列表 | PKG |

### 路由追踪表

| 当前路由/页面 | 归属文档 | 说明 |
| --- | --- | --- |
| `/auth/login`、`/auth/register`、`/auth/authorize/:provider_name`、`/errors/403`、`/errors/404` | 01 | 注册是否可用由本地 Bootstrap 状态决定。 |
| `/home`、`/home/projects/:project_id` | 02 | 项目、收藏、项目资产；共享分类行为也在本模块定义。 |
| `/space/chat-services`、`/space/chat-services/:id`、`/published`、`/analysis`、`/web-chat-services/:token` | 03 | 服务工作台与已发布的公开会话。 |
| `/space/workflows`、`/space/workflows/:workflow_id` | 04 | 工作流资产、编辑画布、调试、运行轨迹、模型对比。 |
| `/space/workflows/spec-to-graph`、`/space/workflows/graph-copilot`、`/space/workflows/multi-agent`、`/space/agent-orchestration/:id` | 05 | 实际路由分别指向 Code First、Graph Copilot、多 Agent 页面。 |
| `/space/datasets`、`/documents`、`/documents/create`、`/segments`、`/space/data-assets`、`/space/data-assets/:id` | 06 | 知识库与数据资产两条已落地的数据链。 |
| `/space/tools`、`/runtime-configs` | 07 | 工具统一入口、运行时/用户配置及 CLI 安全范围。 |
| `/space/structured-services`、`/:id`、`/published`、`/analysis` | 08 | 结构化服务配置与提交执行。 |
| `/prompts`、`/prompts/:id`、`/skills`、`/skills/:id` | 09 | 两种独立资产入口。 |
| `/space/assets`、`/space/assets/:id`、`/store/*`、`/openapi`、`/openapi/api-keys` | 10 | 资产详情、内置目录和开放 API 管理。 |
| `/packages/redeem` | 11 | 当前未提交工作区页面；范围受限，见该文档。 |

## 4. 明确不纳入本轮的内容

1. `SpecToGraphView.vue` 与 `SopImportView.vue` 虽存在源文件，但当前 `src/router/index.ts` 没有可达路由或导航引用；它们不属于“当前页面可执行”范围。
2. `/mermaid-test` 是开发验证页，不是现有产品模块。
3. 仅在服务层存在、无当前页面入口的能力（例如独立 Assistant Agent、音频 API）不以“页面用例”名义补写。
4. Spec 已明确未完成的能力不写成期望结果：通用受限 Coding Agent/项目恢复、Spec-to-Graph 的完整权限和资产命中、多 Agent V2 的任务—产物—返工状态机、RAG 的 Milvus/OCR/PDF 产品化、数据资产跨库/查询聚合/批量幂等、Memory Flush 可验证闭环、非微信公众号的真实收发。
5. 本套文档不要求、也不声称执行了浏览器、API、构建、性能、安全扫描或真实第三方平台测试。

## 5. 执行记录与缺陷记录模板

执行时请在测试管理工具或本目录旁的独立执行记录中保留以下信息；不要把真实密钥、完整 Token、个人文件或生产数据贴入记录：

| 字段 | 填写内容 |
| --- | --- |
| 用例 ID / 执行人 / 时间 | 例如 `WF-021 / 张三 / 2026-07-xx`。 |
| 构建与环境 | UI/API 版本或提交、浏览器版本、运行 Profile、测试数据 ID。 |
| 实际结果 | 与步骤逐项对应，记录可观察页面状态、请求错误码/SSE 终止事件（若可见）。 |
| 结果状态 | 通过 / 失败 / 阻塞 / 不适用；“未执行”不能标为通过。 |
| 证据 | 截图、脱敏网络摘要、控制台错误、运行 Trace、相关对象 ID。 |
| 缺陷 | 缺陷号、严重度、复现步骤、预期与实际、回归用例 ID。 |

建议退出准则：P0 已全部执行且无未接受的阻断/严重缺陷；P1 的失败均有评审结论；数据清理完成；所有“阻塞”均写明外部原因和残余风险。测试时间或环境不足只能作为风险接受记录，不能替代通过结论。
