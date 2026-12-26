# AI 运行时核心模块

`internal/core/` 保存 Babel AgentOS 的模型、Agent、工作流、工具、检索、记忆和文件处理实现。HTTP 接口与业务编排分别位于 `internal/handler/` 和 `internal/service/`。

## 模块索引

| 目录 | 内容 |
| --- | --- |
| `agent/` | LangChain `create_agent`、Function Calling、流式事件和 Agent 状态 |
| `agentos/` | Spec-to-Graph、代码项目等 AgentOS 能力 |
| `app/` | 应用运行时与监控适配 |
| `builtin_chat_services/` | 内置对话服务目录与配置 |
| `builtin_workflows/` | 内置工作流目录与配置 |
| `embeddings/` | Embedding 模型加载与适配 |
| `file_extractor/` | PDF、Office、文本和结构化文件提取 |
| `language_model/` | 模型实体、供应商适配和调用参数 |
| `memory/` | 基于 Token 的短期会话记忆 |
| `retrievers/` | 语义、全文与混合检索 |
| `tools/` | 内置工具、API 工具和 MCP 工具 |
| `unstructured/` | 文档解析所需的本地资源 |
| `vector_store/` | 向量数据库适配 |
| `workflow/` | 工作流图、节点、变量和执行状态 |

## 上下文管理

模型请求的上下文由以下内容共同占用：

- 系统 Prompt 与应用预设
- 短期会话历史
- 长期记忆召回
- 当前用户输入与附件内容
- 知识库检索结果
- 工具调用、工具结果和工作流中间结果
- 预留的模型输出空间

短期记忆通过 `memory/token_buffer_memory.py` 按 Token 数和消息数裁剪，当前默认 Token 上限为 `2000`。模型上下文窗口和最大输出长度来自模型元数据与运行参数，不在本目录中使用统一固定值。

修改上下文组装逻辑时，需要同时验证普通对话、Web Chat、OpenAPI、微信渠道和助手 Agent 等调用路径。

## 实现边界

- 核心模块不直接解析 HTTP 请求。
- 业务服务通过稳定接口调用模型、存储、向量库和任务执行后端。
- 运行数据、下载模型、缓存和生成文件写入配置指定的运行时目录，不写入源码包。
- Provider 配置、YAML 元数据、图标、分类与位置文件需要保持一致。
