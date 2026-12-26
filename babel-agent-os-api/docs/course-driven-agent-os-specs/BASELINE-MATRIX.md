# Babel Agent OS 当前代码证据基线

> 快照日期：2026-08-22。结论来自只读静态审计；本轮没有启动服务、运行测试或执行用户业务流。下表不能替代当前环境 E3/E4/E5 验收。

## 1. 总体判断

Babel 已具备 Agent Runtime、Workflow、Spec-to-Graph、Code-first、RAG、Memory、Skill、多 Agent 与 Trace 的产品骨架；课程所要求的模式坐标、统一执行契约、证据链、持久恢复、治理边界和经验回放尚未统一成一层可验证的 Agent OS 内核。

必须长期保留四条证明边界：

1. 类、路由、按钮或配置存在，只能证明静态入口。
2. 历史测试文档只能证明当时记录，不能替代本轮重跑。
3. 工具/节点返回成功不等于外部业务结果完成。
4. 当前工作区含用户未提交改动，尤其 Workflow 草稿边界与 UI 文件；未提交行为不能写成稳定发布契约。

## 2. 逐讲矩阵

| 讲次 | 当前基线 | 主要代码/文档证据 | 关键缺口或不可外推结论 |
| --- | --- | --- | --- |
| 01 Harness | partial | `internal/core/agent/agents/agent_runtime.py`、`internal/core/workflow/workflow.py`、Agent event、Workflow model | Runtime/Workflow/Tool/Trace 未统一为一个最小 Harness 契约；`review_config` 不是治理 |
| 02 双轴 | documented-only | 课程第 02 讲；企业执行增强 PRD 的 7×6 矩阵 | 未找到认知功能/拓扑的一等字段、注册表或 Trace |
| 03 选型卡 | documented-only | 课程第 03 讲；Spec-to-Graph 的预检/Validator 是相邻能力 | 未找到 Pattern Selection Card、Rejected Pattern 或 Compound Error 评审产物 |
| 04 逆向五步法 | documented-only | 外部源码参考、网站研究、研究报告 | 未形成 Detect/Classify/Filter/Map/Verify 产品化审计对象 |
| 05 Harness 地图 | partial | `AgentRuntime._build_middleware()`、AgentQueueManager、WorkflowRunTrace、ToolService | 普通 Workflow 无完整跨进程等待/恢复；主循环与治理不统一 |
| 06 感知契约 | partial | `_ContextPromptMiddleware`、`_prepare_messages()`、Memory/Skill/Dataset context | 无 ContextItem/PerceptionTrace，无法完整解释选择与丢弃 |
| 07 上下文分诊 | partial | `ChatServiceMemoryService.runtime_context()`、AGENTS/MEMORY、Skill index、Dataset retrieval | 无统一优先级、handle、目标/风险/预算动态装配 |
| 08 语义压缩 | partial / conflict-to-review | `SummarizationMiddleware`、MarkdownMemoryBackend 受限读取/截断 | 无 anchor、lineage、原文 handle、Compaction Trace；尾部截断可能丢事实 |
| 09 渐进发现 | partial | `RetrievalService.search_in_datasets()`、Spec-to-Graph 工具发现 | 无广扫→聚焦→深挖状态、信息增益与停止条件 |
| 10 多模态融合 | partial | 文件上传、Document Extractor、OCR/RAG entities、SourceDocument/KnowledgeNode/RetrievalHit | 无统一 Artifact + Provenance 与跨模态冲突契约 |
| 11 记忆面 | partial | ChatServiceMemoryService/Backend、MarkdownMemoryBackend、checkpointer | 无统一 Memory Type、Memory Trace 与召回/采用理由 |
| 12 分层保留 | partial | ChatServiceMemoryMetadata 的 version/hash/backup/source/importance/confidence | 无跨作用域覆盖和晋级/降级/过期/撤销状态机 |
| 13 证据型检索 | partial | RetrievalService、IndexingService、IndexManifest、全文/语义检索 | 缺位置、版本、权限、时效、反证、决策绑定与 RetrievalTrace；Milvus 仍有未实现边界 |
| 14 进度追踪 | partial | SpecToGraphTask、WorkflowRunTrace、SolutionAssetVersion | Spec-to-Graph 持久任务不能外推到普通 Workflow；无统一 Goal/Plan/StateRef/Resume/Receipt |
| 15 失败日记 | partial（局部） | agentic_projects JobStore、security_guardian 证据/建议/验证产物 | 无通用 Failure Journal、根因验证、召回触发与回归关联 |
| 16 推理契约 | partial | AgentRuntime 模型循环、ModelCallLimitMiddleware、AgentThought/工具事件 | 无 ReasoningRequest/Decision/EvidenceRef/VerificationResult |
| 17 可验证路径 | partial | 消息、工具调用、工具结果、最终结果与 Workflow Trace | 不记录 hidden CoT 是正确边界；仍无结构化可检查命题链 |
| 18 复杂度路由 | partial | Spec-to-Graph preflight、RequirementExtraction、QuestionClassifier/IfElse | 无统一 RouteDecision，未按证据、机械就绪和风险路由 |
| 19 并行探索 | partial | Workflow 分支、多 Agent、WorkflowModelComparison | 无路径隔离、预算/权限/副作用与分歧聚合契约 |
| 20 假设验证 | partial | revise/regenerate/retry、Code-first feedback/quality gate | 这些是返工入口，不等于 Hypothesis/Experiment/Evidence/Verdict |
| 21 行动契约 | partial | Workflow Tool/HTTP/CLI/Code/Agent Runtime、WorkflowResult/DebugRecord | 无统一 Action Runtime、State/Action Ledger 与 Receipt |
| 22 工具调度 | partial | ToolService、API/MCP/CLI provider、运行前绑定校验 | 无风险/效果/状态/审批/幂等/补偿/并行安全元数据；选择与准入未完全分离 |
| 23 规划执行 | partial | Spec-to-Graph preflight/preview/confirm、Task、SolutionAssetVersion | 不是通用版本化运行 Plan；缺局部 Patch、持久恢复、幂等和业务验收 |
| 24 提示链 | partial | PromptVersion、Workflow LLM 节点、Spec-to-Graph 阶段 | 主要仍是自由文本/JSON，无通用 ArtifactContract 与四层闸门 |
| 25 护栏三明治 | partial / conflict-to-review | review_config、ToolErrorMiddleware、凭据脱敏、安全案例、Code-first acceptance | review_config 不能替代审批；不同协议风险控制不一致；无完整补偿状态机 |
| 26 反思契约 | partial | Code-first contract/quality/system acceptance、Spec-to-Graph validator | 生成与验证多在同一服务，无独立 verifier 和治理合同 |
| 27 生成评审 | partial | WorkflowModelComparison、Skill scan、Code-first quality gate | 无通用 ReviewReport/AcceptancePolicy、版本绑定与复审凭据 |
| 28 技能包 | partial（资产首期已实现） | SkillService/Skill/SkillVersion、扫描、版本、Diff、导出、默认版本、运行时绑定 | 缺 Golden Cases、资格、依赖重验、失效/撤销/退休与真实增益 |
| 29 经验回放 | absent | Memory/Skill 是潜在来源；课程知识架构只有候选项 | 无轨迹蒸馏、召回、采用、归因、效果更新与经验退休 |
| 30 自愈循环 | not-assessed | 课程只预告，正文未发布 | 不评估、不推测、不把 retry/repair/replan 改名 |

## 3. 高价值横切主线

### 3.1 Enterprise Execution Kernel

聚合 14、21–27 的共同执行内核：Goal、Acceptance、Mechanical StateRef、Execution Plan、Action Contract、Approval、Receipt、Durable Run、Trace 和 Failure Journal。已有最完整文档入口是 `docs/specs/20260808-1048-Babel-Agent-OS-ADPS-Embabel企业级执行增强PRD-spec.md`，但仍属于 E1 规划证据。

### 3.2 Context Compiler 与 Perception Trace

聚合 06–10 及面试 01–03、11–17：ContextItem、priority、handle、budget、compaction version、anchor、discovery plan 和 provenance。现有多源上下文与摘要是基础，不等于统一 Compiler 已存在。

### 3.3 分层记忆、失败日记与经验回放

聚合 11–15、29：事实、候选诊断、失败经验、已验证 Skill、用户偏好、项目状态和会话上下文必须分别治理。Memory 文件不等于经验回放，Skill 资产化不等于能力认证。

### 3.4 Tool Broker 与统一护栏

聚合 22、25：统一 API/MCP/CLI/HTTP/Code/Channel 的效果、风险、权限、状态、超时、配额、幂等、补偿和外部验证。候选选择与执行准入必须是两个阶段。

### 3.5 Multi-Agent V2（等待协作课程校准）

现有多 Agent MVP 可作为代码基线，但后续重点应是任务—工件—验证—返工—最终交付，而不是继续增加模板。课程协作正文未发布前，不创建同名课程模式结论。

## 4. 工作区未提交边界

`babel-agent-os-api/internal/service/workflow_service.py` 与 `test/api/test_workflow_default_boundaries_api.py` 当前存在用户未提交变化，涉及“草稿允许不完整、运行/调试前再完整校验”的边界。这些变化对课程 23–25 很有参考价值，但在提交和测试完成前只能作为工作区 E2 快照，不能进入稳定产品声明。

