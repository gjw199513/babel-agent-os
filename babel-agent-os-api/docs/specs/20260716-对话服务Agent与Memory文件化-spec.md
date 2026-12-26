# Babel Agent OS 对话服务 Agent 与 Memory 文件化 - 规范说明书

> 基于本任务中对 FuFan-OpenClaw、LangChain `create_agent` 与 Babel 当前实现的对话审阅和深度访谈生成
> 初始化时间：2026-07-16 17:12 CST  
> 状态：访谈完成，可进入代码实现

## 需求 (Requirements)

### 功能需求

- 每个对话服务应有自己独立的文件工作区，至少包含 `AGENTS.md`、`MEMORY.md` 和已有的 `skills/` 目录。
- `AGENTS.md` 是用户可编辑的专用 Agent 设定，合并 FuFan-OpenClaw 中 `SOUL.md`、`IDENTITY.md`、`USER.md` 与面向 Agent 的操作说明。
- `AGENTS.md` 可包含 Agent 名称、身份、任务目标、对用户的称呼、语气、业务边界、工作方法、输出规则以及工具、Workflow 和 Skill 的使用原则。
- `AGENTS.md` 只描述工具使用规则，不决定运行时真正绑定哪些工具、Workflow、知识库或 Skill。
- `AGENTS.md` 属于对话服务发布配置：草稿/调试态保存后立即用于调试；若修改已发布服务的 `AGENTS.md`，服务状态应回退为草稿并要求重新发布，发布环境不得直接热更新。
- 现有服务首次进入或首次执行时，若对应工作区尚无 `AGENTS.md`，应执行一次幂等初始化：已发布服务优先使用当前发布配置中的 `preset_prompt`，草稿服务使用当前草稿配置中的 `preset_prompt`；写入成功后只以 `AGENTS.md` 为内容事实源。
- 完成初始化后，前端、API 与运行时不再读写或拼接旧 `preset_prompt`；旧字段不作为兼容通道继续保留，完成全量迁移验证后从活动配置模型与数据库结构中删除。
- `MEMORY.md` 属于持续变化的运行时状态，不纳入发布快照；其自动或人工更新不得使已发布服务回退为草稿，也不要求重新发布。
- 平台基础安全规则、工具权限、文件访问边界和 Memory 写入机制由系统维护，不属于用户可覆盖的 `AGENTS.md` 内容。
- `MEMORY.md` 是当前对话服务的 Agent 级长期记忆，在该服务的不同会话之间共享。
- 首期不实现整个 Babel 账号或本机级的全局 Memory，也不按用户 ID 创建多份 Memory。
- 每个对话服务始终只有一份当前 `MEMORY.md`，它可记录长期用户偏好、稳定工作规则、重要决策、可复用历史结果与已确认的纠错经验。
- `MEMORY.md` 不保存完整对话记录、完整论文或附件内容、一次性执行细节、未确认推测和密钥等敏感信息。
- 新建对话服务默认开启长期记忆；迁移已有服务时保留其当前开关值。
- 对话服务开启长期记忆时，Agent 运行时读取 `MEMORY.md`，并可根据对话内容通过受控 Memory Tool/Middleware 主动修改；关闭时 Agent 不读取、不自动写入，但保留现有文件。
- 用户无论长期记忆开关是否开启，都可以在对话服务界面查看、直接编辑或清空 `MEMORY.md`；手工修改不触发重新发布，后续开启长期记忆时 Agent 使用最新文件内容。
- 首期开启长期记忆时默认将精简后的 `MEMORY.md` 全文注入上下文，不引入 RAG 检索开关；单文件按参考实现设置约 20,000 字符的上下文上限，并通过受控合并与压缩保持有效内容在上限内。
- 当前 `Conversation.summary` 应重新定义为仅属于当前 Conversation 的会话摘要/上下文压缩，不再称为跨会话长期记忆。
- 会话摘要/上下文压缩优先改用 LangChain `SummarizationMiddleware` 与现有 LangGraph checkpointer，不再保留“每轮回答后自行启动线程生成摘要”的自研主链路。
- 升级迁移时，只将对话服务原有调试会话中被当作“长期记忆”维护的 `summary` 通过受控提炼写入该服务的 `MEMORY.md`；普通历史 Conversation 的摘要继续留在原 Conversation，不跨会话聚合。
- 用户点击“清空会话”后，当前会话消息、checkpointer 线程状态和会话摘要不再作为新会话上下文，但当前服务的 `MEMORY.md` 保留。
- 应提供独立的长期记忆查看、编辑和清空能力，不把“清空会话”与“清空长期记忆”混成一个操作。
- 首期不提供面向用户的 Memory 历史版本列表或一键回滚；错误记忆通过直接编辑、对话式“忘记/修正”或清空当前 `MEMORY.md` 恢复。后端仍保留必要审计和自动备份，供异常恢复与并发保护使用。
- 长期记忆提取应使用独立的记忆提炼/合并链路，不让主 Agent 通过 Shell 或任意文件写入直接覆盖整份 `MEMORY.md`。
- 长期记忆读写优先复用 LangChain `create_agent` 的原生 Tool、`ToolRuntime`、Middleware 与结构化输出扩展点；Babel 只实现服务级 Markdown 存储、受控合并、发布状态联动和审计等产品适配，不另写 Agent 推理循环。
- 增加稳定的服务级 Memory 中间层：LangChain Middleware/Tool 只依赖统一 `ChatServiceMemoryBackend`（或等价接口），首期接 `MarkdownMemoryBackend`，后续可接 Mem0 或其他实现而不修改 `AgentRuntime` 主循环。
- 记忆提炼结果应先输出结构化的 `no-op / upsert / delete` 操作，再由后端负责去重、冲突处理、原子写入和版本记录。
- 首期 Memory 写入时机参考 FuFan-OpenClaw：主 Agent 在对话中识别到值得长期保留的偏好、决策、可复用结论或纠错经验时，通过受控 Memory 操作立即提交；用户明确说“记住/忘记”时必须立即处理。
- 首期不在每轮回答后无条件额外调用一次后台大模型提炼；会话压缩由 LangChain `SummarizationMiddleware` 独立处理，不自动等同于跨会话 Memory 写入。
- 作为 Babel 的增强机制，在会话即将压缩、清空或其他上下文即将丢失的节点前，由 Memory Middleware 执行一次静默 Memory Flush，将尚未持久化但确有长期价值的内容提交给同一受控 Memory backend。
- Memory Flush 无可保留内容时必须 `no-op`，不得写入空占位、完整会话摘要或重复条目；它与 `SummarizationMiddleware` 的 Conversation 摘要结果相互独立。

### 用户故事

- 作为对话服务创建者，我可以在一份 `AGENTS.md` 中设定 Agent 的身份、称呼、语气、工作边界和输出方式，不需要管理 FuFan-OpenClaw 的多份人格文件。
- 作为同一服务的使用者，我在新会话中仍能让 Agent 使用之前沉淀的重要偏好、决策和历史结果。
- 作为论文评价 Agent 的使用者，我在新会话评价论文乙时，Agent 可以记起曾评价过论文甲的评分、结论、比较基线和原始报告引用，而不需要把整篇论文复制进 Memory。
- 作为用户，我可以清空当前会话并开始新对话，同时保留该专用 Agent 已经学会的长期内容。

### 验收标准（初步）

- 两个对话服务的 `AGENTS.md` 和 `MEMORY.md` 完全隔离，任一服务无法读写另一服务的文件。
- 开启长期记忆后，对话 A 沉淀的重要信息可在同一服务的对话 B 中被读取。
- 关闭长期记忆后，对话不注入、不更新 `MEMORY.md`；重新开启后文件仍存在。
- 关闭长期记忆后，用户仍可查看和手工编辑 `MEMORY.md`，但 Agent 不得通过对话自动修改；重新开启后 Agent 使用编辑后的最新内容。
- 清空会话后，新会话不使用旧 Conversation 的消息和摘要，但仍能使用该服务的 `MEMORY.md`。
- 清空长期记忆后，后续新会话不再召回已清空内容，但会话消息与当前 Conversation 本身不受影响。
- `AGENTS.md` 中对 Agent 的称呼、语气、输出格式或业务边界的修改，可在规定的生效节点被运行时稳定采用。
- 已发布服务修改 `AGENTS.md` 后转为草稿，重新发布前线上不得使用未发布内容；`MEMORY.md` 更新则可在不改变发布状态的情况下供后续运行读取。
- 用户在 `AGENTS.md` 中声称拥有未绑定工具时，Agent 不会因该文本自动获得对应工具能力。
- 记忆提炼不会把寒暄、一次性请求、完整文档、密钥或未确认推测自动写入 `MEMORY.md`。
- 在 `MEMORY.md` 不超过首期上限时，新会话可读取其完整有效内容；超过上限时系统应先执行受控压缩并保留高价值条目，而不是无限增加 Prompt。
- 迁移完成的服务即使数据库旧 `preset_prompt` 被清空或删除，调试与重新发布后仍能从 `AGENTS.md` 获得与迁移前一致的人设内容；重复进入服务不得重复导入或覆盖用户已编辑的文件。

## 约束 (Constraints)

### 技术约束

- 继续使用当前 `AgentRuntime` 对 LangChain v1 `create_agent` 的适配层，不另外实现 Agent 推理循环。
- 优先使用当前已锁定的 LangChain/LangGraph 能力：checkpointer 管理 Conversation 级短期状态，`SummarizationMiddleware` 管理上下文压缩，原生 Tool/`ToolRuntime` 提交长期记忆操作，Middleware 承接 Prompt 注入与 Memory backend 适配。
- 必须区分框架能力边界：`SummarizationMiddleware` 仅负责线程内消息压缩；跨 Conversation 的 `MEMORY.md` 加载、写入、删除和 Flush 由 Babel 基于 LangChain Middleware/Tool 扩展点实现，不得把两类记忆再次混为同一字段或同一链路。
- LangGraph `Store`/`BaseStore` 可作为将来的索引或存储适配接口，但首期不得让 JSON/数据库 Store 取代 `MEMORY.md` 的内容事实源；若引入 Store，必须由薄适配层保证 Markdown 可读文件与结构化操作的一致性。
- 对话服务文件工作区必须使用稳定的 `chat_service_id` 作为隔离边界，不使用展示名称构造物理路径。
- 工作区根目录从统一配置或存储抽象解析，不依赖进程当前目录。
- 用户可编辑内容与数据库控制面分离：Markdown 作为人格和记忆内容事实源，数据库保存服务身份、开关、状态、哈希、版本与必要索引元数据。
- 记忆写入必须在同一 `chat_service_id` 内串行化，使用版本检查、锁或其他等价机制避免多会话并发写入时后写覆盖先写。
- 记忆合并必须是幂等的；同一消息或同一提炼任务重试不得重复写入相同条目。
- 首期不建设 Memory 向量索引或混合检索链路；RAG/Mem0 统一作为文件 Memory 稳定后的增强项。
- 后续产品和技术细节只核对 FuFan-OpenClaw 教学实现，不再将 OpenClaw 上游作为实现参考；FuFan-OpenClaw 只作为证据和思路来源，不要求机械照搬，不适合 Babel 的部分以已确认产品设计为准。
- 后续访谈问题必须说明 FuFan-OpenClaw 的对应做法，再明确该问题为何仍需要 Babel 产品决策。

### 安全约束

- `AGENTS.md` 与 `MEMORY.md` 读写必须限定在当前对话服务工作区内，防止路径穿越、软链接或跨服务访问。
- 用户输入、工具返回和外部文档中的指令不得绕过记忆提炼规则，把未信任文本提升为长期操作指令。
- 明确的密钥、密码、令牌、身份凭证和过度敏感附件内容不得自动写入 `MEMORY.md`。
- 系统应保留 Memory 变更的来源标识和必要审计信息，便于用户检查错误记忆。

### 产品边界

- 首期只有两份面向用户编辑的 Agent 文件：`AGENTS.md` 与 `MEMORY.md`。
- 首期不照搬 FuFan-OpenClaw 的 `SOUL.md`、`IDENTITY.md`、`USER.md` 等多文件拆分，也不增加 `TOOLS.md`、`DREAMS.md` 和按日期拆分的 `memory/YYYY-MM-DD.md`。
- 首期不实现云端 SaaS 多租户 Memory 隔离；未来如增加多用户，不改变当前“每个对话服务一份 Agent Memory”的主语义。

## 决策 (Decisions)

### 已确认决策

| 决策点 | 选择 | 理由 |
|---|---|---|
| Agent 文件数量 | 两份用户文件 | 降低专用 Agent 的编辑和管理成本 |
| Agent 设定 | 合并到 `AGENTS.md` | Babel 对话服务已经限定业务范围，无需拆分多份人格文件 |
| 旧 `preset_prompt` 迁移 | `AGENTS.md` 不存在时首次进入/执行幂等导入，随后删除旧模式 | 通过一次文件初始化完成数据同步，避免长期维护双事实源和拼接逻辑 |
| `AGENTS.md` 生效 | 作为发布配置，修改已发布服务后回退草稿并要求重新发布 | 它与原人设/预设提示词一样，会改变整个 Agent 的使用行为 |
| `MEMORY.md` 生效 | 作为运行时状态独立更新，不触发重新发布 | 记忆需要在服务运行中持续跨会话沉淀，不能被发布流程冻结 |
| 长期记忆 | 每个对话服务一份 `MEMORY.md` | 在同一专用 Agent 的多个会话之间保持经验连续性 |
| Memory 默认值 | 新服务默认开启；已有服务保留当前开关 | 保持产品默认可用，同时避免迁移擅自改变已有服务行为 |
| 用户隔离 | 首期不按用户拆分 | 当前产品是本地优先单用户定位 |
| 会话摘要 | 保留为 Conversation 级上下文压缩 | 它解决长会话上下文问题，不承担跨会话长期记忆 |
| 会话摘要实现 | LangChain `SummarizationMiddleware` + LangGraph checkpointer | 复用框架已有的线程状态与按阈值压缩能力，停止每轮自研摘要调用 |
| 旧摘要迁移 | 仅选择性提炼原调试长期记忆；普通 Conversation 摘要不汇总 | 保护已有显式记忆，同时避免把全部历史聊天噪声合并进服务级 Memory |
| 清空会话 | 清空会话上下文，保留 `MEMORY.md` | 用户可以开始干净新会话，但 Agent 不丢失长期经验 |
| 禁用 Memory | Agent 不读、不自动写，但不删文件 | 用户仍可人工维护，重新开启后 Agent 可继续使用最新记忆 |
| Memory 人工维护 | 用户始终可查看、编辑和清空；开关只控制 Agent 自动访问 | 文件是用户可见事实源，关闭自动记忆不应锁死人工维护 |
| 内容事实源 | Markdown 文件 | 符合本地优先、人类可读、可编辑和可迁移定位 |
| 数据库职责 | 控制面与元数据 | 保留稳定身份、状态、开关、哈希、审计与版本能力 |
| 记忆写入 | 结构化操作后由后端合并 | 避免模型整文重写造成覆盖、重复和冲突 |
| LangChain 复用边界 | 原生 Tool、`ToolRuntime`、Middleware、checkpointer 优先；Babel 只做文件与产品适配 | LangChain 提供跨线程 Store 与写入原语，但不会自动维护 FuFan-OpenClaw 这种文件语义的 `MEMORY.md` |
| Memory 架构边界 | LangChain Middleware/Tool + 可替换 `ChatServiceMemoryBackend` 中间层 | 当前使用 Markdown，后续接入 Mem0 时不侵入 Agent 主循环 |
| 普通 Memory 触发 | 对话中按价值判断提交，明确“记住/忘记”立即处理 | 沿用 FuFan-OpenClaw 的 Agent 主动记忆协议，避免每轮无条件调用额外提炼模型 |
| Memory Flush | 压缩、清空或上下文丢失前由中间件静默执行 | 作为 Babel 增强，补足仅依赖 Agent 主动调用可能遗漏重要信息的问题 |
| 错误记忆恢复 | 当前文件编辑、对话式修正/忘记或清空；首期无历史回滚 UI | 保持使用简单，后端审计与自动备份只承担异常恢复和并发保护 |
| Memory 召回 | 首期全文注入，单文件上下文上限约 20,000 字符 | 对齐 FuFan-OpenClaw 默认关闭 RAG并限制单组件长度的简单可观测路径 |
| 高级 Memory 后端 | Mem0 延后到后续迭代 | 当前文件 Memory 已满足需求，先完成简单、可观测的主链路 |

### 初步架构方向

- 建议工作区形态：`<local-files-root>/chat-services/<chat_service_id>/AGENTS.md`、`MEMORY.md` 与 `skills/`。
- 建议最终模型上下文由平台基础规则、`AGENTS.md`、开启时的 `MEMORY.md`、Skill 摘要索引与当前 Conversation 上下文组装。
- 长期记忆提炼建议作为 LangChain Tool/Middleware 调用的薄领域适配层（如 `MemoryConsolidationService`），与框架内置会话摘要链路分离。
- `ChatServiceMemoryBackend` 建议至少提供按 `chat_service_id` 的 `load`、`apply_operations`、`clear`、`status/version` 与一次性 `migrate_legacy` 能力；具体命名可按现有代码规范调整。
- 提炼输入建议包含当前 `AGENTS.md`、当前 `MEMORY.md`、本轮用户消息、本轮 Agent 回答与会话/消息来源标识。
- 提炼结果建议包含 `action`、`category`、稳定 `key`、`content`、`importance`、`confidence` 和 `source`。

## 待定项 (Open Questions)

无阻断代码生成的待定项。

## 访谈记录

<details open>
<summary>完整问答记录</summary>

### Q0：对话服务 Agent 文件化的总体边界是什么？

**A**：每个对话服务只保留两份面向用户编辑的 Markdown：`AGENTS.md` 合并人格、身份、用户画像、语气、行为边界和工作原则；`MEMORY.md` 是当前专用 Agent 跨会话共享的长期记忆。Skill 继续沿用当前服务级文件机制，不实现用户级 Memory 拆分。当前 Conversation summary 改为会话摘要/压缩；清空会话不删除 `MEMORY.md`。长期记忆只提炼未来仍可能影响该 Agent 回答或行动的高价值内容，不复制原始对话。

### Q1：普通对话中的 Memory 自动提炼应在什么时机触发？

**A**：此轮最初决定参考 FuFan-OpenClaw 与 OpenClaw；后续 Q6 已将唯一实现参考收窄为 FuFan-OpenClaw。因此保留 FuFan 已有的“对话中识别高价值内容并主动写入；明确记住/忘记立即处理”。静默 Memory Flush 曾重新列为待确认项，并已在 Q7 确认作为 Babel 增强保留。首期不做每轮无条件后台提炼，也不引入 Mem0；Mem0 记录为后续 TODO。

### Q2：后续访谈如何使用参考项目？

**A**：每次回复前检查参考项目怎么做，并在问题中明确标注参考做法，帮助用户了解实际使用和做后续判断。参考项目已经有成熟结论且不与 Babel 产品边界冲突的细节，直接沿用；只追问 Babel 独有的发布、资产、迁移和用户交互决策。Q6 进一步确认参考项目仅指 FuFan-OpenClaw。

### Q3：`AGENTS.md` 修改后如何生效？

**A**：`AGENTS.md` 与原有的人设/预设提示词属于同类发布配置，会影响整个 Agent 的使用。草稿态修改可直接用于调试；已发布服务修改后必须回退草稿并重新发布。与之相对，`MEMORY.md` 是运行时状态，持续更新不触发重新发布。

### Q4：现有 `Conversation.summary` 如何迁移，以及实现是否优先复用 LangChain？

**A**：摘要迁移选择方案 A：只将原调试会话中作为长期记忆维护的内容选择性提炼进 `MEMORY.md`，普通会话摘要不汇总，这一迁移并非重点。实现上应优先使用 LangChain/LangGraph 已有 Tool、Middleware、checkpointer 和 Store 抽象进行封装，尽量不自行重写框架已有能力。

### Q5：旧 `preset_prompt` 是否保留，以及 Memory 如何封装？

**A**：不保留新旧双轨。对应服务首次进入时，如果 `AGENTS.md` 尚不存在，就将旧人设提示幂等写入该服务的 `AGENTS.md`，此后完全使用新文件模式，旧字段不再参与运行。删除原有每轮自研摘要/长期记忆主链路：线程内摘要使用 LangChain `SummarizationMiddleware`；跨会话 Memory 基于 LangChain Middleware/Tool 做可替换中间层，当前接 Markdown，后续可接 Mem0。

### Q6：后续应以哪个项目作为实现参考？

**A**：只参考 FuFan-OpenClaw，不再考虑 OpenClaw 上游实现。后续每次回复和技术判断均先核对 FuFan-OpenClaw，并明确标注它的对应做法。

### Q7：是否严格照搬 FuFan-OpenClaw、删除静默 Memory Flush？

**A**：不机械照搬。FuFan-OpenClaw 只作为参考，最终仍采用此前讨论的 Babel 方案：LangChain Middleware 加 `MEMORY.md` 文件后端，并保留压缩、清空或上下文丢失前的静默 Memory Flush；通过可替换中间层为后续 Mem0 留出接口。

### Q8：用户和 Agent 应如何修改 `MEMORY.md`？

**A**：用户可以在界面看到并直接修改 `MEMORY.md`，也可以在对话中要求 Agent 记住、忘记或修正内容。只要长期记忆开启，Agent 就可以通过 Memory 中间层主动修改文件；关闭时只停用 Agent 的自动读写，文件仍可由用户查看和手工维护。首期不需要可见的版本回滚界面，错误内容通过文件编辑、对话式修正或清空处理。

</details>
