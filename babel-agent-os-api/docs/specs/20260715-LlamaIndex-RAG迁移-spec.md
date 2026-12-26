# Babel Agent OS LlamaIndex RAG 迁移 - 规范说明书

> 基于当前 `babel-agent-os-api` 后端代码、`docs/todos/20260706-知识库向量与文档OCR待办.md` 以及本轮架构讨论生成
> 生成时间：2026-07-15 20:08 CST
> 文档类型：技术迁移与功能等价规格
> 当前状态：已定稿（首批功能等价迁移；高级 RAG 能力另行规划）

## 1. 背景与目标

当前 Babel Agent OS 的 Agent 主链已使用 LangChain v1 `create_agent`，知识库通过 LangChain Tool 暴露给 Agent；但知识库内部的文档对象、切分器、检索器、混合检索、Embedding 缓存及 Qdrant/Weaviate 适配仍依赖 LangChain、LangChain Classic 与对应集成包。

本次迁移的目标是：

- 保留 LangChain 作为 Agent 与 Tool Calling 框架。
- 将用户知识库 RAG 的解析后处理、节点构建、向量索引、语义检索、全文检索融合和检索结果编排迁移到 LlamaIndex 为核心的实现。
- 保持现有用户界面、REST API、Agent Tool、Workflow 知识库节点和主要数据库业务概念稳定。
- 首批先实现当前已有功能的完整等价替换，不在本批次提前实现 Rerank、多模态、复杂表格理解、父子节点检索或 RAG 评测。
- 为后续高级 LlamaIndex 能力预留稳定边界，避免业务层直接依赖 LlamaIndex Node、Retriever、VectorStore 等框架类型。
- 迁移完成后，LangChain RAG 不作为用户可选 Backend 长期保留；普通用户不感知底层 RAG 框架。

## 2. 范围

### 2.1 本次范围内

- 用户知识库的文档解析接入、清洗、切分、片段持久化与索引构建。
- 启动初始化阶段准备的本地 Embedding 优先；需要外部模型时支持 Ollama 和 OpenAI-compatible Embedding 服务。
- Qdrant Local 与 Weaviate 两种现有向量数据库 Provider。
- Semantic、Full Text、Hybrid 三种现有检索策略。
- 现有 Jieba 关键词提取与 `KeywordTable` 中文全文检索能力。
- Dataset、Document、Segment 的启用、禁用、内容更新与删除。
- Dataset 权限过滤、Document/Segment 状态过滤。
- 查询日志 `DatasetQuery` 与 Segment 命中次数。
- Chat、Web Chat、OpenAPI、微信、Workflow 的知识库调用链。
- Embedding 缓存命名空间隔离、索引版本标识和安全重建能力。
- 旧知识库数据的一次性破坏式清理与 LlamaIndex 全量重建能力；不实现旧索引兼容迁移。
- LangChain Classic RAG 依赖的清理。

### 2.2 本次范围外

- Agent 主链从 LangChain `create_agent` 迁移到其他框架。
- DeepAgent、LangGraph、Workflow 主执行引擎调整。
- Assistant Agent 独立 FAISS 索引迁移；该路径与用户知识库分开评估。
- 多模态图片向量、音频向量、视频向量。
- LlamaParse、视觉模型、复杂表格结构恢复等高级解析能力。
- Cross Encoder、ColBERT、Jina、Cohere 等 Reranker。
- 查询改写、HyDE、Sub Question、Router Retriever、Auto Merging 等高级检索策略。
- RAG 自动评测、数据集生成、AI Judge 与线上 A/B 实验。
- 面向用户开放 RAG Backend 选择。

## 3. 当前代码基线

### 3.1 Agent 与知识库边界

- `internal/core/agent/agents/agent_runtime.py` 使用 LangChain v1 `create_agent`。
- `RetrievalService.create_langchain_tool_from_search()` 将知识库检索包装成 LangChain `BaseTool`。
- Tool 输入保持单一 `query: str`，输出保持知识库上下文字符串。
- Chat、Web Chat、OpenAPI、微信和 Workflow Dataset Retrieval Node 均复用该 Tool 或其底层检索服务。

结论：Agent 与 RAG 已存在可利用的工具边界。迁移不得让 LlamaIndex 类型穿透到 Agent 层。

### 3.2 当前索引链路

```text
UploadFile
  -> FileExtractor
  -> LangChain Document
  -> RecursiveCharacterTextSplitter
  -> Segment / KeywordTable
  -> LangChain VectorStore.add_documents
  -> Qdrant 或 Weaviate
```

### 3.3 当前检索链路

```text
query
  -> SemanticRetriever
  -> FullTextRetriever(Jieba + KeywordTable)
  -> EnsembleRetriever(0.5 / 0.5)
  -> LangChain Document[]
  -> DatasetQuery / Segment.hit_count
  -> combine_documents
  -> LangChain Tool
```

### 3.4 当前主要耦合点

- `FileExtractor` 输出 LangChain `Document`，同时被知识库以外的 Workflow 文档提取、Spec-to-Graph、文件上传文本提取和附件处理复用。
- `ProcessRuleService` 直接返回 LangChain TextSplitter。
- `SemanticRetriever`、`FullTextRetriever` 继承 LangChain `BaseRetriever`。
- Hybrid 使用 `langchain_classic.retrievers.EnsembleRetriever`。
- `EmbeddingsService` 实现 LangChain `Embeddings`，并使用 `CacheBackedEmbeddings`。
- Qdrant/Weaviate Adapter 直接暴露 LangChain `VectorStore`。
- Qdrant 使用固定 Collection `Dataset`，payload 为 `page_content + metadata`。
- Embedding 缓存 namespace 固定为 `embeddings`，无法隔离不同模型、维度和索引版本。

## 4. 需求 (Requirements)

### 4.1 功能需求

#### FR-1：统一 RAG Backend

- 用户知识库正式运行路径必须只使用 LlamaIndex RAG Backend。
- 不向普通用户暴露 LangChain/LlamaIndex Backend 选择。
- 旧 LangChain RAG 不作为迁移期生产读取、双读或回滚 Backend 保留。
- 迁移验收完成后，应删除用户知识库正式路径中的 LangChain Classic Retriever 和 LangChain VectorStore 依赖。

#### FR-2：稳定业务契约

- Handler、Schema、Service 的对外调用层级保持现有 Flask 结构。
- 保持现有 Dataset、Document、Segment、ProcessRule、DatasetQuery 主要业务语义。
- `search_in_datasets()` 的调用参数保持兼容。
- 检索结果必须继续提供正文、account_id、dataset_id、document_id、segment_id、node_id 和 score。
- Agent 知识库 Tool 名称、输入 Schema、空结果提示和字符串输出方式保持兼容。

#### FR-3：项目自有领域对象

- RAG Service 不得把 LlamaIndex `Document`、`TextNode`、`NodeWithScore` 直接返回给业务调用者。
- 建立项目自有的最小领域对象：
  - `SourceDocument`：规范化后的原始文档。
  - `KnowledgeNode`：可持久化和索引的知识片段。
  - `RetrievalRequest`：统一检索输入。
  - `RetrievalHit`：统一检索输出。
  - `IndexManifest`：索引构建所用 Backend、解析、切分、Embedding、向量库和版本信息。
- LlamaIndex 对象只允许存在于 LlamaIndex Adapter 内部。

#### FR-4：文档解析与切分

- 用户知识库索引链路不得继续依赖 LangChain `Document`。
- 本批次应以项目自有 `DocumentParser` 接口接收 UploadFile，并输出 `SourceDocument`。
- 首批解析结果和现有行为保持等价：保留当前支持的纯文本、Markdown、Office、PDF、代码等类型。
- 知识库解析不得直接替换共享 `FileExtractor` 的非 RAG 调用；非 RAG 调用应保持原行为，后续可单独迁移。
- `ProcessRule.rule` 中已有预处理、chunk_size、chunk_overlap、separators 配置继续生效。
- 现有知识库创建、文档处理、检索策略、Top-K、score threshold、Hybrid 权重和 Provider 参数保持不变；本批次不得因为更换框架而改名、删减或改变默认语义。
- LlamaIndex Node Parser 必须通过项目 `Chunker` Adapter 使用，不直接散落在 Service 中。
- 生成的 `KnowledgeNode.id` 必须稳定映射现有 `Segment.node_id`。

#### FR-5：Embedding

- 默认优先复用启动初始化准备好的本地 Embedding 模型，不因存在 API Key 而隐式切换到远程服务。
- 外部 Embedding 优先通过 Ollama 或其他 OpenAI-compatible 服务配置；本地 HuggingFace/ModelScope 下载仅允许通过显式配置开启，不得作为运行时默认行为。
- 通过 LlamaIndex Embedding 接口适配现有运行配置，不让业务 Service 依赖具体 Provider。
- 索引和查询必须使用同一个 Embedding Profile。
- Embedding 维度、模型或 Provider 变化时不得继续写入旧索引。
- 用户仍可按现有运行配置方式替换 Embedding 模型；替换后必须提示该变更会影响 RAG 结果，并要求重新建立相关索引。
- 已完成索引的知识库必须绑定其实际使用的 Embedding 配置指纹；在新索引完成前，不能用新模型查询旧向量。
- Embedding 配置变更不得静默造成新旧模型混用：已有知识库应标记为待重建，继续使用旧索引配置，或在无法保证旧配置可用时明确阻止检索并提示重建。
- 重建流程沿用现有文档/索引构建流程，不新增用户需要理解的独立 RAG 参数。
- 禁止使用 LlamaIndex 全局 `Settings` 保存多租户或运行时变化的模型配置；应显式注入到索引和 Retriever。

#### FR-6：缓存隔离

- 新缓存键必须至少包含：pipeline_version、parser_profile、chunker_profile、embedding_provider、embedding_model、embedding_dimension、content_hash。
- 新缓存不得复用固定 namespace `embeddings` 中无法证明兼容的旧条目。
- 模型、维度、切分规则、解析规则或 Pipeline 版本变化后必须产生独立缓存空间。
- 缓存失败不得污染 SQL 状态或造成已完成文档指向不存在的向量。

#### FR-7：向量数据库

- 保持 Qdrant Local 与 Weaviate Provider 支持。
- 项目 Service 只依赖自有 `VectorIndex` 接口，不依赖 LlamaIndex Qdrant/Weaviate 类型。
- 新索引使用版本化 Collection/Index 名称，禁止原地覆盖当前 LangChain `Dataset` Collection。
- 每个向量节点必须持久化 account_id、dataset_id、document_id、segment_id、node_id、document_enabled、segment_enabled 和索引版本。
- 向量库过滤必须同时执行账户、知识库、文档启用和片段启用约束。
- Qdrant Local 关闭并重新打开后必须保持索引可检索。

#### FR-8：语义检索

- Semantic 策略继续支持 dataset_ids、k、score threshold。
- 返回结果统一转换为 `RetrievalHit`。
- score 的内部含义允许因框架变化重新归一化，但 API 字段和阈值能力必须保留。
- 默认阈值需要通过现有数据回归重新校准，不要求与 LangChain 数值逐点相同。

#### FR-9：全文检索

- 本批次必须保留当前 Jieba 中文关键词提取与 `KeywordTable` 召回行为。
- 不得直接使用默认英文 BM25 替代当前实现。
- 全文结果应转换为统一 `RetrievalHit`，并保留稳定排序。
- 全文检索只返回处于 completed/enabled 状态的 Document 和 Segment。

#### FR-10：混合检索

- Hybrid 策略继续并行组合语义检索和全文检索。
- 首批默认权重保持 semantic=0.5、full_text=0.5。
- 使用 LlamaIndex Fusion 能力或项目自有 Fusion Adapter 替代 LangChain Classic `EnsembleRetriever`。
- 必须对相同 segment_id 去重并保留可解释的来源分数。
- 首批不增加 Rerank；Fusion 输出即为最终排序结果。

#### FR-11：知识库生命周期

- 保持 Document 构建状态：waiting、parsing、splitting、indexing、completed、error 等现有语义。
- Document/Segment 启用和禁用必须同步影响检索结果。
- Segment 内容修改后必须重新计算 Embedding 并更新向量节点。
- 删除 Segment、Document、Dataset 时必须同步删除向量数据和关键词数据。
- 任何索引失败都应记录 error/stopped_at，禁止将不完整索引标记为 completed。
- 全量清理后的重建失败必须记录明确错误并允许重新执行，但不回退到 LangChain RAG。

#### FR-12：查询业务行为

- 有命中结果时继续按命中的唯一 Dataset 写入 `DatasetQuery`。
- 每次命中的 Segment 继续增加 `hit_count`。
- 无命中时不得创建虚假命中记录。
- 权限校验和 account_id 过滤必须在检索前执行。

#### FR-13：Agent 与多入口兼容

- Chat Service、Web Chat、OpenAPI、微信和 Workflow Dataset Retrieval Node 无需感知 LlamaIndex。
- LangChain `@tool` 只作为 Agent Tool 协议 Adapter 保留。
- Tool 返回上下文文本的拼接顺序和空结果文案保持现有行为。
- 迁移不得修改 Agent v1 `create_agent` 主路径。

#### FR-14：依赖清理

- `langchain-classic` 在所有 RAG 引用清理并通过全量测试后移除。
- `langchain-qdrant`、`langchain-weaviate` 在无非 RAG 使用者后移除。
- `langchain-community` 不因本批次强制删除；非 RAG Loader 与其他工具仍可能使用。
- LlamaIndex 只安装明确使用的拆分包并锁定版本，不默认引入完整 umbrella 包。
- 依赖清理前必须执行 repo-wide import 扫描，禁止误删 Agent、Tool 或共享 Loader 所需依赖。

#### FR-15：Embedding 变更提示

- 用户修改 Embedding Provider、模型或维度时，系统必须识别受影响的已建索引知识库。
- UI/API 必须给出明确但不绑定固定文案的提示，表达“Embedding 已变更，会影响 RAG 结果，需要重新建立索引”。
- 用户确认重建后，按现有文档批量构建和状态轮询流程重建；重建完成前不得把新模型的查询向量发送到旧模型索引。
- 用户未发起重建时，不得自动删除原索引之外的业务数据，也不得静默替换旧索引。

### 4.2 用户故事

- 作为知识库用户，我希望迁移后仍能上传并索引当前支持的文档，不需要了解底层框架变化。
- 作为 AI 应用构建者，我希望现有应用绑定的知识库继续被 Agent 调用，Tool 参数和返回行为不变。
- 作为 Workflow 构建者，我希望 Dataset Retrieval Node 的输入输出和检索策略保持不变。
- 作为本地部署用户，我希望 SQLite + Qdrant Local 在服务重启后仍能检索已有知识库。
- 作为平台维护者，我希望 LangChain Agent 与 LlamaIndex RAG 职责清晰，后续升级 RAG 不影响 Agent 主链。
- 作为后续高级 RAG 开发者，我希望能够在不改业务 API 的情况下加入 Parser、Reranker、多模态 Node 和评测组件。

### 4.3 验收标准

#### 功能等价验收

- 可创建 Dataset，上传文档并完成 parsing、splitting、indexing、completed 全流程。
- 索引完成后 SQL Segment、KeywordTable 与向量节点数量一致或可解释。
- Semantic、Full Text、Hybrid 三种策略均可检索。
- 中文关键词检索结果不因替换默认 tokenizer 明显退化。
- k 和 score threshold 按现有 API 参数生效。
- Document/Segment 禁用后不再被召回，重新启用后恢复召回。
- 修改 Segment 正文后，旧内容不再被语义召回，新内容可以被召回。
- 删除 Segment、Document、Dataset 后，对应向量与关键词记录被清理。
- DatasetQuery 和 hit_count 行为保持正确。

#### 接口兼容验收

- 现有前端调用的 Dataset/Document/Segment API 响应结构不变，除非 Spec 明确新增可选字段。
- Chat、Web Chat、OpenAPI、微信均可通过现有知识库 Tool 获取结果。
- Workflow Dataset Retrieval Node 无需迁移用户 Graph 数据即可运行。
- Agent Tool 名称、输入 Schema 和输出类型不变。

#### 存储与隔离验收

- Qdrant Local 完成写入、查询、关闭、重开、再次查询。
- Weaviate 完成同等的写入、过滤、更新、删除和查询。
- 不同 account_id 之间不可互相召回数据。
- 不同 Dataset 之间的过滤准确。
- 新 LlamaIndex 索引不覆盖旧 LangChain Collection。
- 不同 Embedding 模型或维度不得共享错误缓存或写入不兼容索引。

#### 回归与质量门禁

- 为 IndexingService 等价行为增加单元测试。
- 为 Semantic、Full Text、Hybrid 增加固定数据回归测试。
- 为启停、更新、删除增加向量与 SQL 一致性测试。
- 为 Agent Tool 增加输入输出契约测试。
- 保留并通过现有 Qdrant Local 持久化测试。
- 先运行 RAG 相关 pytest，再运行后端全量 pytest。
- 使用静态类型/LSP 校验确认无残留错误导入。
- repo-wide 扫描确认用户知识库 RAG 正式路径不再引用 LangChain Classic Retriever、LangChain Document 和 LangChain VectorStore。

## 5. 约束 (Constraints)

### 5.1 架构约束

- 保持 route -> handler -> service -> model/schema 分层。
- 业务 Service 依赖项目接口，不直接依赖具体向量数据库或 LlamaIndex 集成包。
- Backend 创建与配置通过依赖注入或受控 Factory 完成。
- 不在 Handler、Schema 或 Agent 层增加 LlamaIndex Provider 分支。
- 不使用长期双 Backend 维护模式。

### 5.2 兼容性约束

- Python 3.12。
- 保留 LangChain Agent v1。
- 保留 Qdrant Local 与 Weaviate。
- 保留 OpenAI 与本地 Embedding。
- 保留当前检索策略枚举及默认参数。
- 非 RAG 的 `FileExtractor`、LangChain Tool、LangChain Community 工具不因本批次被破坏。

### 5.3 数据安全约束

- 本次采用破坏式全量重建，不实现旧 LangChain Collection 的兼容读取、双写、双读或回滚。
- 清理范围只允许覆盖知识库业务域及其索引、缓存和知识库专属源文件；账户、运行配置、Agent、Workflow、工具和其他业务数据不得被误删。
- 本次将知识库域视为全新初始化：Dataset、Document、Segment、ProcessRule、KeywordTable、DatasetQuery、知识库绑定关系、知识库专属 UploadFile、旧向量 Collection 和旧 Embedding 缓存均可清除，不要求保留任何旧知识库内容。
- 清理命令必须显式列出待删除的 SQL 表数据、向量 Collection、缓存目录/namespace 和文件范围，并在执行前输出摘要。
- 全量清理后使用 LlamaIndex 新 Collection/Index 重建；失败时保留错误和可重试入口，不恢复 LangChain RAG。
- 所有检索必须执行 account_id 权限边界。

### 5.4 性能约束

- 首批迁移不得引入每次查询同时执行 LangChain 与 LlamaIndex 的生产双读。
- Hybrid 允许语义和全文并行执行，但不得无界扩大候选集。
- 默认 Top-K、权重和阈值先保持现状，性能优化后续单独评估。
- Embedding 和文档转换应可缓存，重复重建同一内容不得无条件重复消耗模型调用。

### 5.5 可维护性约束

- LlamaIndex 包版本必须精确锁定。
- 禁止将业务状态只保存在 LlamaIndex Docstore 或向量 payload；SQL 继续作为 Dataset/Document/Segment 生命周期事实来源。
- IndexManifest 必须能解释一个知识库由什么解析、切分、Embedding 和索引版本构建。
- 高级 RAG 能力通过后续独立 Spec 增加，不与本次功能等价迁移混杂。

## 6. 决策 (Decisions)

### 6.1 技术决策

| 决策点 | 选择 | 理由 |
|---|---|---|
| Agent 框架 | 保留 LangChain v1 `create_agent` | 当前 Agent 主链已完成新版迁移，RAG 通过 Tool 与其解耦 |
| RAG 主框架 | LlamaIndex | 数据摄取、Node、Retriever、Fusion 与后续高级 RAG 扩展更匹配 |
| 用户 Backend 选择 | 不提供 | 用户关心知识库能力和效果，不关心框架实现 |
| LangChain RAG | 迁移完成后删除正式运行实现 | 避免双索引、双测试和长期功能对齐成本 |
| 框架隔离 | 保留项目自有领域对象与接口 | 防止 LlamaIndex 类型再次渗透全部业务代码 |
| 中文全文检索 | 保留 Jieba + KeywordTable | 当前实现是项目能力，不应退化为默认英文 BM25 |
| Hybrid | LlamaIndex Fusion 或项目 Fusion Adapter | 替换 LangChain Classic EnsembleRetriever，同时保留统一结果契约 |
| SQL 与向量库关系 | SQL 为业务事实源，向量库为可重建索引 | 有利于安全重建、状态管理和数据恢复 |
| 新索引位置 | 使用版本化新 Collection/Index | LlamaIndex 与当前 LangChain payload/向量格式不保证兼容 |
| 索引兼容信息 | 沿用现有 Dataset/Document/ProcessRule/运行配置模式，仅补充必要的内部 Embedding 配置指纹 | 不改变用户可见结构和现有 RAG 参数，同时避免新旧模型混用 |
| Embedding 切换 | 用户可以切换；已建索引标记待重建并提示 RAG 结果会受影响 | 保留用户配置自由，同时保证查询向量与索引向量兼容 |
| 现有 RAG 参数 | 全部保持：处理规则、Semantic/Full Text/Hybrid、Top-K、score threshold、Hybrid 权重和 Provider | 本次只改变底层框架，不改变 RAG 思维和业务行为 |
| LlamaIndex 配置 | 显式依赖注入，不使用全局 Settings | 适配通用产品、多运行配置和后续多租户需求 |
| 高级能力 | 后续独立批次 | 当前先证明功能等价，控制迁移范围 |

### 6.2 建议模块边界

```text
internal/core/rag/
  entities.py              # SourceDocument / KnowledgeNode / RetrievalHit / IndexManifest
  interfaces.py            # Parser / Chunker / Embedding / VectorIndex / Retriever / Fusion
  ingestion/
  retrieval/
  backends/llamaindex/
  parsers/
  vector_stores/

internal/service/
  indexing_service.py      # 编排业务状态，不直接操作 LlamaIndex 类型
  retrieval_service.py     # 权限、日志、命中统计与 Tool Adapter
  segment_service.py       # 生命周期与索引同步
```

目录名称可在实现时根据现有模块约定微调，但业务层与框架 Adapter 的依赖方向不得反转。

### 6.3 目标处理链路

```text
UploadFile
  -> DocumentParser
  -> SourceDocument
  -> Preprocessor
  -> Chunker(LlamaIndex adapter)
  -> KnowledgeNode
  -> Segment / KeywordTable
  -> LlamaIndex VectorStore adapter
  -> Qdrant / Weaviate
```

### 6.4 目标检索链路

```text
RetrievalRequest
  -> Semantic Retriever(LlamaIndex)
  -> Full Text Retriever(Jieba project adapter)
  -> Fusion(LlamaIndex/project adapter)
  -> RetrievalHit[]
  -> 权限复核 / DatasetQuery / hit_count
  -> Context Assembler
  -> LangChain Tool
  -> Agent
```

### 6.5 权衡取舍

- 不保留永久或迁移期生产 LangChain RAG Backend，降低长期维护成本；现阶段用户和知识库数量较少，接受一次破坏式全量重建。
- 对外接口尽量不变，降低用户和前端迁移成本；内部向量格式允许改变，以获得干净的 LlamaIndex 架构。
- 保留当前 Jieba 关键词检索，优先保证中文功能等价；更高级 Sparse/BM25 方案后续通过评测决定。
- 本批次不实现 Rerank 与多模态，减少迁移变量；相关接口必须可扩展，但不得写入未验证的空实现。
- 非 RAG 的 LangChain Community Loader 暂不强制迁移，避免扩大影响面；知识库路径必须先停止传递 LangChain Document。

## 7. 实施顺序

### Phase 0：基线与保护

- 固化现有 API、Tool、检索策略、状态机和数据操作行为。
- 为现有 Semantic、Full Text、Hybrid、启停、更新、删除补回归测试。
- 记录当前 LangChain Collection、payload、Embedding 模型、维度和缓存路径。
- 准备可重复的小型中文知识库 Fixture。

### Phase 1：领域契约与文档管线解耦

- 增加项目自有领域对象和接口。
- 为现有 UploadFile 解析能力建立 `DocumentParser` Adapter。
- 将知识库索引编排从 LangChain Document/TextSplitter 解耦。
- 保持非 RAG `FileExtractor` 调用不变。

### Phase 2：LlamaIndex Embedding 与向量索引

- 接入最小 LlamaIndex Core 与 Qdrant/Weaviate 集成包。
- 实现 OpenAI 与本地 Embedding Adapter。
- 实现版本化缓存和 IndexManifest。
- 使用新 Collection 完成新增、过滤、更新、启停和删除。

### Phase 3：检索等价迁移

- 实现 LlamaIndex Semantic Retriever。
- 将现有 Jieba Full Text 结果转换为统一 RetrievalHit/NodeWithScore Adapter。
- 实现 Hybrid Fusion、去重和分数归一。
- 保持 DatasetQuery、hit_count 与 Context Assembler 行为。

### Phase 4：入口回归与切换

- 验证 Chat、Web Chat、OpenAPI、微信和 Workflow。
- 将正式用户知识库调用切换至 LlamaIndex。
- 按确认范围清理现有知识库 SQL 数据、旧向量索引和旧 Embedding 缓存，并使用 LlamaIndex 全量重建。
- 切换后保留可观测错误和可重试入口，不保留 LangChain RAG 回滚路径。

### Phase 5：清理

- repo-wide 扫描并删除用户知识库中的 LangChain Retriever、Document、VectorStore 依赖。
- 删除 `langchain-classic`，前提是没有其他有效引用。
- 删除无需保留的 langchain-qdrant/langchain-weaviate 依赖。
- 确认旧 LangChain Collection 和不可复用的旧 Embedding 缓存已经完成清理。
- 更新知识库与 OCR 待办，移出本次已经解决的事项。

## 8. 风险与控制

| 风险 | 影响 | 控制措施 |
|---|---|---|
| 新旧 payload 不兼容 | 旧向量无法直接读取 | 新建版本化 Collection，从原始文档重建 |
| Embedding 缓存污染 | 召回错误或维度冲突 | 新 namespace 包含模型、维度和 Pipeline 版本 |
| Hybrid 排序变化 | 用户感知结果变化 | 固定 Fixture 回归、保留权重、归一化分数 |
| 中文检索退化 | Full Text/Hybrid 质量下降 | 保留 Jieba + KeywordTable，不直接换默认 BM25 |
| FileExtractor 共享影响 | Workflow/附件功能回归 | 只迁移知识库路径，非 RAG 调用暂时保持 |
| SQL/向量写入不一致 | completed 文档不可检索 | 构建完成门禁、失败状态、补偿与一致性测试 |
| 依赖误删 | Agent 或工具无法启动 | 逐包 import 扫描和后端全量测试 |
| LlamaIndex 版本变化 | 升级破坏业务 | 最小依赖、精确锁版本、框架隔离 Adapter |

## 9. 待定项 (Open Questions)

| 编号 | 问题 | 上下文 | 优先级 | 状态 |
|---|---|---|---|---|
| OQ-1 | 已有知识库采用哪种迁移与回滚策略 | 采用破坏式全量清理与重建，不保留旧索引兼容、双读或回滚 | 高 | 已确认 |
| OQ-2 | 索引版本元数据写入 Dataset、Document，还是新增 IndexManifest 表 | 沿用之前模式，仅增加必要的内部 Embedding 配置指纹，不新增用户可见索引配置 | 高 | 已确认 |
| OQ-3 | 首批 Hybrid 是否严格模拟当前 EnsembleRetriever 的 RRF 行为，还是采用 LlamaIndex 相对分数融合 | 保持当前 Hybrid 业务参数和 0.5/0.5 默认语义；底层融合实现可用 LlamaIndex Adapter 承载 | 高 | 已确认 |
| OQ-4 | Weaviate 是否仍属于首批必须验收的正式 Provider | 按之前功能保持，Qdrant Local 与 Weaviate 都保留 | 中 | 已确认 |
| OQ-5 | 旧 Embedding 缓存何时清理 | 随破坏式迁移一并清理；具体目录和 namespace 纳入清理清单 | 中 | 已确认 |
| OQ-6 | Assistant Agent 的独立 FAISS 路径何时迁移 | 不属于用户知识库；确认放入后续独立批次，不阻塞本次迁移 | 中 | 已确认，后续批次 |
| OQ-7 | “全部清除”的精确数据边界 | 知识库域全部初始化；删除知识库业务记录、绑定、专属源文件、向量索引与缓存，其他业务域不动 | 高 | 已确认 |

## 10. 访谈记录

<details>
<summary>完整问答记录</summary>

### 已确认背景

**A**：用户要求彻底将原有 LangChain 用户知识库 RAG 替换为 LlamaIndex RAG。首批先复现原有全部功能，后续再提供更加高级的 LlamaIndex 使用方式。LangChain Agent 不在本次替换范围；用户不需要感知 RAG Backend。

### Q1：已有知识库的数据迁移与回滚策略

**A**：采用直接全量清理和全量重建。当前用户很少，主要由用户本人使用，现有知识库数量也不多，因此不保留旧 LangChain 索引兼容、生产双读或逐库蓝绿迁移；迁移后统一使用 LlamaIndex RAG。

### Q2：“全部清除”的精确数据边界

**A**：将知识库相关内容视为全部初始化。Dataset、Document、Segment、ProcessRule、KeywordTable、DatasetQuery、知识库绑定关系、知识库专属上传文件、旧向量索引和 Embedding 缓存都可以清除；只删除知识库相关数据，账户、Agent、Workflow、工具、运行配置及其他业务数据不得删除。

### Q3：Embedding 模型替换与既有 RAG 参数

**A**：沿用之前的 RAG 处理方式和全部参数，只有底层框架从 LangChain 改为 LlamaIndex。用户仍然可以替换 Embedding 模型；但对已经建立索引的知识库，切换模型后必须提示会影响 RAG 结果，需要重新建立索引。现有处理规则、检索策略、Top-K、score、Hybrid 权重和 Provider 行为都不改。

### 语义完备性检测

#### Round 1

**结果**：COMPLETE。迁移目标、破坏式清理边界、Agent/RAG 职责边界、现有功能等价范围、Embedding 变更提示与重建规则均已明确。

#### Round 2

**结果**：COMPLETE。剩余的 Assistant FAISS 路径已明确为后续独立批次；本 Spec 没有阻塞首批 LlamaIndex 用户知识库 RAG 实施的关键缺口。

</details>
