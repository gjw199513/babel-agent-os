# AgentOS Spec-to-Graph 功能规格

> 状态：代码生成主链路重新收敛访谈中；当前迭代先做到 80% 可用的代码生成、测试与修复闭环，工具发现、向量匹配和工具调用统一延后。
> 关联测试文档：`babel-agent-os-api/docs/tests/20260709-Spec-to-Graph控制变量测试.md`
> 后续待办：`babel-agent-os-api/docs/todos/20260709-Spec-to-Graph后续实现待办.md`

## 背景

Spec-to-Graph 是 AgentOS 第一阶段的核心入口。它的目标不是把一段文字包装成 Mermaid 图，而是把用户的 Skill、SOP、长文本想法或文档，编译成可以进入 Workflow 画布、逐步调试、可版本化、可回滚的解决方案资产。

本文档是 Spec-to-Graph 唯一主规格。此前散落在长期 AgentOS PRD、旧规范转工作流 TODO 和控制变量测试文档中的功能规划、架构决策、阶段图与实现顺序，已经收敛到本文档。长期 PRD 只保留产品背景，测试文档只验证本文档行为，所有未完成事项统一进入唯一主 TODO。

## 目标

- 用户可以从一段混沌自然语言、SOP、Markdown 文档或纯文本 Skill 描述开始，不需要先填写完整结构化表单。
- 系统先抽取 Spec 草稿，展示“已理解什么、缺什么、哪里不确定”，再通过步骤式对话补齐关键内容。
- 系统必须判断真实能力承载，包括工具、MCP、子 Workflow、Agent 能力、代码节点、文档提取能力、人工确认和评估节点。
- 系统生成新 Workflow 前必须先检索已有 Spec-to-Graph Solution Asset，再检索工具、Workflow 和 Agent 能力，优先复用经过权限、输入输出和可用性校验的资产，避免同类 Workflow 重复爆炸。普通 Code Node 不作为跨 Workflow 可复用能力参与检索。
- 能力检索必须使用独立的内部能力索引，不与用户可创建、可管理、可检索的业务知识库混用；内部索引只保存检索卡片、向量和资产引用，不复制用户业务知识正文。
- 系统生成 Graph Preview 时，不只展示 Mermaid，还要展示结构化节点摘要、能力计划、真实代码/工具绑定和 Graph Validator 结果。
- 用户确认后，系统创建 Workflow 草稿、初始 Graph 版本和解决方案资产，保存原文、访谈、Spec、能力计划、图结构和验证报告。

### 当前迭代收敛目标（2026-07-12）

- 当前迭代只解决“把规范需求编译成真实、经过测试、可以进入 Workflow 运行的代码”这一件事。
- 不建设工具向量库、Tool Catalog 语义发现、工具匹配、MCP 绑定、已有 Workflow/Agent 能力复用和 Code Node 转工具；这些能力保留在 TODO，不进入本轮完成标准。
- 允许 DeepAgent 使用代码生产所必需的受限本地工具，例如读取任务上下文、写代码文件、读取代码、安装锁定依赖、执行静态检查、运行测试和读取测试结果；这里的“工具”是代码 Agent 的执行手脚，不是产品侧业务工具发现与调用。
- 本轮成功标准不是覆盖任意需求，而是让常见、规范、输入输出明确的 Python 数据处理与文件处理需求达到约 80% 可用，并在失败时提供真实代码、错误、测试结果和可定点重试入口。

## 非目标

- 第一版不承诺任意 Skill 包一键执行。Skill 只作为需求输入或少量领域知识，不承担主流程固定化。
- Graph Preview 不允许把 `needs_*`、TODO、伪代码、空工具/知识库绑定伪装为可运行节点。某个 Code Node 生成或测试失败时，可以保留带真实错误记录的 `failed` 节点并继续生成其他有效部分，但整张图必须标记为 `needs_repair`，不能运行或发布，直到失败节点修复并重新验证。
- DeepAgent 是用户进入 Spec-to-Graph 后的主入口和总调度者，但不能绕过硬门槛、用户确认、Graph Validator 和资产提交边界。
- Mermaid 不是源数据。Mermaid 是展示层，结构化节点摘要和 Graph Candidate 才是后续生成、调试和版本化的主要对象。
- Skill 不承担主流程固定化。Skill 只用于补充少量领域知识、术语和可复用操作说明，不能代替功能子 Agent、状态契约和验证规则。
- 不把 Word 转 Markdown 或其他示例固化成绕过能力发现的产品专用分支。确定性实现首先只是当前 Workflow 的完整 Code Node；只有用户明确执行“转化为工具”后，才成为可检索、可复用的工具。
- 不把复用实现为“相似文本直接返回旧结果”的黑盒响应缓存。旧 Workflow、工具或 Agent 能力只有通过当前权限、schema、依赖、版本、健康状态和副作用校验后才能复用；普通 Code Node 不单独复用。
- 当前迭代不做产品侧工具发现、工具向量匹配、工具调用编排、MCP 绑定、已有 Workflow/Agent 能力复用和 Code Node 转工具；不因为这些能力缺失阻断代码生成主链路。

## 已确认决策

### 最新执行裁决（2026-07-12，覆盖此前与本节冲突的实现）

- **用户可用聊天模型存在时，Spec-to-Graph 的需求访谈必须由 `DeepAgent -> InterviewSubAgent` 实际调用模型完成。** 不允许以固定题库、关键词分支、预写问句或“把上一轮答案拼进模板”冒充模型访谈。
- InterviewSubAgent 每轮只返回当前最重要的一个问题；它必须根据原始需求、已确认事实、待定项和上一轮回答动态选择追问内容。**首轮由模型在第一问规划 5–15 问的 `target_question_count`：简单需求 5–6，普通需求通常 7–10，复杂需求 11–15；后续轮次沿用该预算，不能固定写死为 5。** 问题采用 `Spec From Doc` 形式：已理解内容、当前缺口、追问原因、2-4 个引导选项、自由回答入口。
- 模型每轮必须输出结构化 Interview Plan：`recognized`（已确认目标/输入/输出/关键步骤）、`open_questions`、`question`、`rationale`、`options`、`complexity`、`target_question_count`、`complete`、`assumptions`。模型不能把假设写成确认事实；规则层只校验字段、限制问题数量、识别“跳过/待定”与执行硬门槛。
- 前端只展示真实、可审计的阶段事件，例如“正在理解初始需求”“正在检查已确认信息”“正在形成下一轮问题”、模型名称、耗时和降级原因；**不展示或伪造模型隐式思维链**。同步请求期间也必须显示真实进行中的阶段状态，不能瞬间渲染一段伪装成思考结果的固定长文。
- 每一条澄清问题必须携带本轮 `mode`、模型名和耗时，旧版固定题库会话标记为 `legacy_static`；重复提交不得重复渲染同一问题。输入框 Enter 发送，Shift+Enter 换行。
- 代码生成与固定 HTML 试运行的默认运行时是 **Python 3.12**。InterviewSubAgent 不得把语言、Node.js、操作系统或部署环境当作常规澄清问题；只有用户明确指定其他环境，或 Python 无法实现已确认需求时，才允许提出运行时替换建议。
- 没有可用模型或模型调用失败时，允许规则型访谈兜底，但必须在项目状态、对话与资产 trace 中明确标记为 `rule_based_fallback` 和具体原因；不得静默降级，更不得将它作为正常验收样例的默认路径。
- CodeImplementationSubAgent 同样必须记录真实模型、受限工具调用摘要、测试与修复阶段；确定性基线只用于显式故障降级，不能替代用户项目的正常模型执行。

| 决策点 | 结论 | 理由 |
| --- | --- | --- |
| 首版智能编译引擎 | DeepAgent 为首版必选依赖，不再以受控 LangChain Planner 作为过渡主路径 | 当前模型能力已经适合承担更强的自主规划；继续围绕大量手写 Chain 拼接主流程，容易让复杂任务停留在脆弱的线性调用中 |
| 总体运行结构 | DeepAgent 主入口 + 计划驱动的 ReAct Loop + LangChain/LangGraph 受限功能子 Agent | DeepAgent 负责理解目标、生成计划、选择和调用子 Agent、综合结果与推进任务；具体功能由受限分支稳定执行 |
| LangChain / LangGraph 职责 | 将需求抽取、能力规划、工具发现、图编译、图校验等功能封装为受限子 Agent 或编译子图 | 固定的是功能契约、输入输出和必要门禁，不是把整个任务写成一条僵硬长 Chain |
| DeepAgent 权限边界 | DeepAgent 可以自主执行，但必须先有可见计划，并且只能通过已注册工具和功能子 Agent 推进关键阶段 | 防止完全自由执行跑偏，同时保留模型对复杂任务的拆解、选择和迭代能力 |
| 首版失败恢复 | 携带校验反馈自动重试一次；第二次仍失败则保存当前状态并暂停，不静默回退旧长 Chain | 主流程先形成简单、可观测、可恢复的失败语义，middleware、模型切换和预算细节后续再增强 |
| 单个代码节点失败 | 保留成功部分并生成 `needs_repair` 预览；失败节点显示错误，可单独重新生成，多次失败提示切换模型 | 局部失败不应推倒整张图，但也不能伪装成可运行；运行和发布必须等所有阻断节点修复后再开放 |
| Skill 使用边界 | 少用 Skill 固定主流程 | Skill 只补充领域知识和复用说明；流程固定化由受限功能子 Agent、状态 schema、验证器和系统门禁承担 |
| 功能子 Agent 分工 | 沿用现有控制变量测试文档中的阶段图，收敛为 5 个受限功能子 Agent | 已有 Mermaid、Prompt 阶段和服务方法已经形成稳定业务边界，不再重新设计一套 4 个或 6 个分组 |
| 首版能力发现范围 | 内置/API/MCP 工具、已有 Workflow、平台 Agent/AI 应用能力 | 只有具备正式调用契约的对象才能跨 Workflow 复用；普通 Code Node 和代码模板不进入能力索引，Skill 不作为首版能力发现主索引 |
| 复用与缓存语义 | 建立内部能力目录并执行“精确命中 -> 语义召回 -> 兼容性验证 -> 复用/改造/新建”，不缓存最终回答 | 防止相同 Workflow 重复生成，同时避免仅凭语义相似度误复用有权限、schema 或副作用差异的资产 |
| 统一相似对象决策原则 | 系统只提示命中、相似度、关键差异和影响，由用户选择当前对象类型支持的处理动作 | 检索结果是决策依据，不是自动操作授权；资产可复用/编辑/新建，Code Node 转工具只复用/新建，Workflow 更新走 Graph Patch，不强行套用同一组动作 |
| Token 控制 | 元数据和内容指纹先行，向量检索只召回紧凑能力卡片，只有歧义候选才进入小规模模型裁决 | 大多数重复或明显不兼容场景不消耗 LLM token；DeepAgent 不读取整个 Workflow 仓库 |
| 代码能力补齐 | `CodeImplementationSubAgent` 作为 `CapabilitySubAgent` 内部的受限专职分支，负责为当前 Workflow 生成完整 Code Node、安装锁定依赖并执行测试 | 新代码默认只服务当前流程，不自动登记为工具或可复用能力；避免能力规划 Agent 在同一上下文中自由写代码 |
| Code Node 复用边界 | 代码本身不能跨 Workflow 复用；用户认为有复用价值时，在代码节点上主动点击“转化为工具” | 是否具备通用价值需要人判断；转换成功后获得正式工具契约、依赖锁、Catalog 登记和语义索引，后续才按工具复用 |
| 转换后工具归类与索引 | 归类为用户私有 `user_created` 自定义工具；先写受管工具包和 SQL `ToolCatalog`，再异步向量化名称与描述 | 与用户主动创建的本地工具共用登记、权限和索引链路；向量化失败不影响直接调用，只暂时影响 Spec-to-Graph 语义发现 |
| 转换后的节点处理 | 由用户选择“只创建工具”或“创建并替换当前节点”；替换由系统一键完成 | Code Node 与转换后工具原则上保持相同输入输出契约，系统应原子迁移位置、连线和参数映射，不能要求用户手工断线重连 |
| 工具名称与描述确认 | 优先使用用户为 Code Node 编写的名称和描述；缺失、默认、泛化或不准确时由 AI 给出建议，但最终内容必须由用户编辑并确认 | 名称和描述决定工具展示及向量发现质量，不能由系统静默决定，更不能在用户确认前创建工具或替换节点 |
| 转换时已有工具命中 | 仅在用户主动点击某个 Code Node 的“转化为工具”时检查；可靠一致则建议复用，只有相似则展示差异，用户也可创建新工具 | 当前不提供用 Code Node 覆盖已有工具，也不后台扫描或主动推送其他 Workflow 的重构建议 |
| Code Node 与工具一致性 | 只有规范化代码、输入输出 schema、`requirements.lock` 和 Python 运行时指纹全部一致，才标记为可靠一致 | 代码文本不同但目标相似时无法证明行为等价，只能作为相似候选交给用户判断，不能自动替换 |
| 首版生成代码语言 | 只支持 Python；不接入 QuickJS，也不提供 JavaScript/Node.js/npm 运行时 | 生成出来的 Code Node 必须能够安装真实依赖、读写任务文件并执行测试；QuickJS 只有内存 JavaScript，不能安装任务依赖，无法满足这条主链路 |
| Python 依赖安装与锁定 | 允许从项目配置的 Python 包索引安装所需依赖；每个生成 Code Node 必须携带独立 `requirements.lock`，转为自定义工具时原样继承 | 代码和工具运行结果都可能受依赖版本变化影响，必须让生成、测试、转换和后续执行使用同一份可复现依赖集合 |
| 依赖更新策略 | Code Node 与自定义工具依赖完全锁死，系统不检查、不提示也不自动升级依赖版本 | 包索引出现新版本不代表已验证实现需要变化，未经用户明确修改不得破坏稳定执行结果 |
| 稳定运行时版本策略 | Python、`uv`、代码/工具依赖、解析结果和安装脚本使用的下载目标全部固定；不使用 `latest`、浮动范围或自动升级 | 产品目标是已经验证的稳定执行，不是持续追新；任何运行时更新都必须由用户明确发起并重新安装、校验和回归测试 |
| 宿主机系统依赖 | 首版不自动安装 `ffmpeg`、LibreOffice、Pandoc 等系统软件；缺失时暂停并给用户简短安装手册 | 系统级安装需要宿主机权限，Windows/macOS 差异和失败面较大；平台只自动管理 Python 依赖，不扩大本地执行权限 |
| 重复需求判断依据 | 只用 Spec-to-Graph `SolutionAsset` 当前保存的输入与中间过程快照判断需求是否相同或相似，不用当前 Workflow Graph 反推需求 | Workflow 是最终可执行产物，可能已被用户手工修改；资产中的原始输入、访谈、需求状态、能力计划和初始图才保存生成语义 |
| 已有资产命中交互 | 告知用户命中结果与差异，由用户选择复用现有项目、继续编辑本人项目，或创建新的独立项目 | Workflow 资产是可持续编辑的代码项目；继续编辑产生线性项目版本，新建仍获得独立 Asset ID，不自动合并或建立分支 |
| 当前资产更新模型 | 复用时直接进入现有资产；覆盖/编辑时回到本人原资产继续修改；重新创建时生成新 Asset ID 且不保留版本/分支关系 | 用户明确选择后再执行，既避免系统误判，也允许用户在业务细节不同或确有需要时保留多个独立方案 |
| 版本管理边界 | 每次用户确认并生成 Workflow 都创建一个新的线性版本，旧版本不被覆盖且默认永久保留 | 用户可以无限次修改同一 Workflow 项目；版本只有用户主动删除，删除前必须提示影响，删除后仍保留版本存在与删除审计记录 |
| 项目过程记录 | 采用类似聊天记录的全局项目时间线，跨多次编辑会话持续追加 | 需求补充、Agent 计划、代码修改、测试、HTML 反馈、用户确认、版本创建和删除都能按时间追溯；结果代码和 Workflow 另做版本快照 |
| 重复提醒阈值 | 精确匹配要求用户明确选择后继续；语义相似提供非阻断提醒和同样的可选动作 | 系统不因匹配结果自动决定；精确命中防止无意识重复，语义相似避免误报打断，但用户始终可以复用、覆盖或重新创建 |
| 原资产修改后的 Workflow 处理 | 重新生成 Graph Preview 后再次由用户选择：通过 Graph Patch 更新关联 Workflow，或创建新 Workflow | 未确认前不影响旧 Workflow；系统不得因用户编辑了原资产就自动覆盖后来可能已被人工修改的执行结果 |
| 代码执行基础设施 | 使用项目内本地受限执行器，不接远程 Sandbox Provider，也不引入 Docker/容器沙箱 | 通过独立任务目录、独立 `uv/venv`、参数化工具、最小环境、超时和进程终止实现简单可控的本地执行；首版不追求强安全沙箱 |
| 内部能力向量存储 | 复用当前配置的向量数据库 Provider，但使用独立系统 Collection/索引，不进入用户 Dataset | 不增加新的数据库和配置成本，同时在逻辑、权限、数据模型和检索接口上与用户知识库完全隔离 |
| 工具注册控制面 | 工具目录中的 Python/YAML 是实现来源，SQL Tool Catalog 是登记、权限、启停和运行时可用性的唯一门禁，向量 Collection 只负责语义发现 | 仅把文件同步成数据库副本不能阻止绕过；执行层必须拒绝加载未登记、未启用或无权限的工具 |
| 启动同步 | 每次服务启动扫描受管工具清单并幂等同步 SQL 与内部向量索引；内容哈希未变化时不重复生成 embedding | 确保代码、目录、权限和检索索引一致，同时控制启动耗时和 embedding 成本 |
| 工具增量同步 | 工具通过受控服务写入或修改 SQL 后，立即触发对应向量 upsert/delete；启动同步只承担校验和修复 | 新工具无需等待重启即可被检索，同时使用启动 reconcile 修复事务中断、手工 SQL 变更和向量同步失败 |
| 工具信任模型 | 安装即信任，不设置人工审批或 `pending_review/approved` 流程 | 工具来源只有平台提供、用户自己创建或用户主动安装；安装动作本身即代表信任，但仍必须通过 Manifest/schema/入口等技术校验并遵守所有权和调用权限 |
| 启动等待边界 | 系统自带工具的 SQL reconcile 属于启动门禁；向量化始终后台异步，不阻塞服务启动或页面操作 | SQL 决定工具是否存在和可用，必须先一致；Embedding 较慢且只影响语义发现，应以轻量状态提示而不是全局转圈等待 |
| 向量失败恢复 | 工具继续可直接使用，后台只增量检查到期的 `pending/failed` 记录并重试，不周期性全量扫描 | 向量化只服务 Spec-to-Graph 语义发现；失败不应禁用工具，也不应通过全量任务浪费 embedding 和扫描成本 |
| 工具向量卡片 | 参与 embedding 的正文只包含工具名称和描述 | 向量化只回答“该工具是否可能适合当前 Spec”；分类、参数、schema、代码和文档会增加噪声，命中后再从 SQL 读取真实调用契约 |
| 能力目录权限模型 | 采用平台公共、企业/租户受控、用户私有三级隔离；当前本地版先实现用户私有域并保留未来作用域字段 | 平台或企业发布的能力可供授权用户调用，但底层 Solution Asset、Spec、访谈、代码和构建记录仍按所有者权限隔离 |
| 企业发布语义 | 创建者或管理员可以把最终 Workflow/能力外壳发布为企业只读能力；普通员工可调用但不可修改，也不可查看其私有研发资产 | 区分“可以使用策划手册产物”和“可以查看、修改策划手册研制准则”，避免能力共享等同于资产泄露 |
| 本地优先 | 首版所有资产、索引、向量、Code Node 实现快照和自定义工具默认落在本地用户域；未来远程/企业模式沿用同一作用域与权限契约扩展 | 不为了未来多租户提前牺牲本地可控性，同时避免以后重新设计资产 ID、所有权和可见性模型 |
| 文档治理 | 一份主 Spec + 一份主 TODO + 独立测试目录 | 规格只保留规划和已确认决策，TODO 只保留未完成事项，测试文档只保留测试步骤与断言，避免同一结论在多份文件中漂移 |
| 当前迭代主目标 | 代码生成优先，先达到常见规范需求约 80% 可用 | 当前失败根因不是缺少更多业务工具，而是代码没有经过真实的“生成、落盘、执行、测试、修复、复验”闭环 |
| 代码与 Workflow 的主从关系 | 可运行代码是第一源产物；服务端 HTML 试用通过并经用户确认后，才重构拆分并转化为 Workflow | 不再为了预设 Workflow 节点向内填充实现；先以最短路径验证真实功能，再承担代码工程化和 Graph 转换成本 |
| 首轮代码质量边界 | 优先正确、可运行和便于调试，允许单文件或较长的过程式实现 | 首轮不强制设计模式、完美分层或提前拆模块，只要求基本可读性、输入校验、错误反馈和可测试性；用户确认功能后再重构 |
| 用户验收方式 | 首版只提供一套固定、可控且基本美观的通用 HTML 测试页，根据输入输出 schema 渲染字段和结果 | 多数任务只是简单表单，不让 Coding Agent 额外生成前端；复杂专用页面生成延后到 TODO，自动测试通过仍不能代替用户确认 |
| 当前代码模型 | 不绑定、不猜测任何具体模型名称 | 用户存在一个可用聊天模型时直接使用；存在多个时先选取一个可用模型，不评价能力优劣，模型教育和推荐延后 |
| 首版模型选择 | 只解决“有模型可用”，不解决“哪个模型更好” | 当前先把代码生成和 HTML 验收主链跑通，模型能力画像、评测、推荐和精细路由整体延后 |
| HTML 与 Agent 边界 | HTML 只负责收集输入、调用当前任务代码并展示结果，不提供代码或页面编辑能力 | 测试页面是上下文隔离的运行壳；问题反馈回到主 DeepAgent，由它修改任务工作区、重新测试并重新渲染页面 |
| 任务上下文与记忆 | 每个代码生成任务拥有独立工作区和可长期恢复的项目记忆 | DeepAgent 在同一项目内持续读取需求、计划、代码、测试、用户反馈和修复历史；只销毁可重建的运行临时内容，不删除有意义的项目上下文 |
| Workflow 项目持久化 | 数据库作为项目内容和版本的主存储，文件系统作为可重建的编辑/运行工作区 | 复用 `SolutionAsset`、`SolutionAssetVersion`、`SpecToGraphTask` 和 `WorkflowGraphVersion`；不以散落的本地 JSON 作为唯一真相源 |
| 产品侧工具能力 | 工具发现、向量匹配、MCP/API/内置工具绑定和已有能力复用全部进入 TODO | 工具描述质量、向量召回和 schema 兼容会引入独立复杂度，当前不让它们干扰代码生成主链路 |
| 代码 Agent 执行工具 | 保留少量受限本地代码工具 | `write_code/read_code/install_locked_dependencies/run_validation/run_tests` 是代码生成闭环的必要执行接口，不属于本轮延后的业务工具调用能力 |

## 当前代码生成主链路

当前迭代采用 coding-agent-first，而不是 capability-discovery-first：

```mermaid
flowchart TD
    A[用户输入与访谈确认] --> B[Requirement / Code Contract]
    B --> C[DeepAgent Code Planner]
    C --> D[生成最短可运行代码与测试]
    D --> E[安装锁定依赖]
    E --> F[静态检查与真实测试]
    F --> G{是否通过}
    G -->|否| H[携带真实错误定点修复]
    H --> D
    G -->|是| I[服务端发布任务 HTML 测试页]
    I --> J[用户真实操作与测试]
    J -->|有问题| K[记录反馈并修复代码]
    K --> D
    J -->|确认可用| L[重构与拆分代码]
    L --> M[回归测试]
    M --> N[Graph Compiler 组装 Workflow DSL]
    N --> O[Graph Validator 端到端运行]
    O --> P[Graph Preview 与最终确认]
```

工具发现、向量召回、已有能力复用和工具节点绑定不出现在这条当前主链路中。它们未来只能作为 Code Planner 之前的可选优化层接回，不能再次成为代码生成的前置阻断条件。

架构可概括为：**先用最简单代码跑通真实功能，再通过 HTML 完成人工验收，最后工程化并转成 LangGraph**。DeepAgent 首轮可以生成单文件、长函数或过程式实现，不要求提前采用设计模式，也不要求内部计划对应 Workflow 节点。首轮只守住正确性、基本可读性、输入校验、错误可见和可测试性。用户在服务端 HTML 测试页确认功能可用后，系统才进入第二阶段：提取稳定边界、拆分模块、执行回归测试，然后生成 Workflow DSL。用户确认、Graph Validator 通过和资产提交仍是不可绕过的系统门禁。

## 模型选择边界与长期能力画像

当前 `UserRuntimeConfig` 已有 `config_type`、`model_name` 和可扩展的 `extra`，但聊天模型配置还没有产品化的任务能力画像。当前迭代不建设这套能力画像和自动路由：若用户只有一个可用聊天模型，所有 Spec-to-Graph 模型阶段直接使用该模型；若存在多个，首版只需选取一个可用模型，不根据模型名称猜测能力，也不评价代码、长程任务、检索或摘要能力。规格和实现不得写死任何具体模型名称。

模型能力画像保留为长期 TODO。未来必须先建立模型评测集和可解释的测试结果，平台才有依据建议用户如何选择，不能仅靠模型名称或主观标签自动分类。

首批能力角色至少包括：

| 能力角色 | 典型任务 | 关键要求 |
| --- | --- | --- |
| `coding` | 代码计划、生成、测试错误修复和重构 | 代码质量、指令遵循、工具调用、根据运行错误持续修复 |
| `long_horizon_agent` | 长程任务规划、多轮执行、状态恢复和子任务协调 | 长上下文、稳定规划、工具调用、持续任务一致性 |
| `retrieval_helper` | 查询改写、候选理解、轻量相关性判断和检索结果整理 | 低延迟、结构化输出、语义理解；不等同于 Embedding 模型 |
| `summarization` | 文档压缩、运行记录摘要、变更摘要和上下文压缩 | 长文本理解、事实保真、低成本 |

以上角色不进入当前迭代的数据模型、页面和路由逻辑。未来实现时，一个模型可以拥有多个角色；角色是任务适配标签，不是互斥的模型类型。Embedding、OCR、PDF 等现有 `config_type` 继续表示服务形态，不能与聊天模型内部的能力角色混为一层。

## 任务工作区、记忆与 HTML 隔离

DeepAgent 的连续修改能力来自任务上下文，而不是 HTML 页面。每次 Spec-to-Graph 代码任务创建独立工作区，至少保存：

- `requirement.md`：本次已确认需求和 Code Contract。
- `plan.md`：当前实现计划、已完成项和下一步。
- `AGENTS.md`：本任务的固定编码规则、边界和验收要求。
- `feedback.md`：HTML 每轮真实输入、输出、错误和用户反馈。
- 源代码、测试、依赖锁、运行日志、diff 和构建状态。

这些文件属于任务级持久上下文。主 DeepAgent 每次修复都重新进入同一个任务工作区，通过文件恢复上下文，不依赖把全部历史对话重新塞进模型上下文。不同 Workflow 项目之间默认隔离；任务确认并转换为 Workflow 后，需求、对话、计划、代码、中间产物、测试、反馈和版本映射继续保留，支持以后重新打开并修改。只删除可以安全重建的虚拟环境、包缓存、`__pycache__`、临时上传副本、预览缓存和进程临时文件。

HTML 测试页是无状态或轻状态的执行界面，只读取公开的 schema 和任务运行接口。它负责提交输入、上传文件、触发执行、展示输出/错误和提交自然语言反馈，不读取 Agent 记忆，不修改代码，不直接调用写文件工具。用户提交问题后，服务端把本轮测试证据追加到 `feedback.md` 并唤起主 DeepAgent；DeepAgent 修改任务代码、测试和必要的 schema，自动复验通过后由同一固定 HTML 模板重新渲染，用户继续测试。这里的“修改后重新渲染 HTML”不代表 Agent 直接编辑固定页面模板。

该结构参考 Open SWE 和 Deep Agents 的上下文工程方式：[Open SWE](https://github.com/langchain-ai/open-swe) 为每个任务创建独立 sandbox，并在同一 thread 的后续消息中复用；上下文由仓库 `AGENTS.md` 与 issue/thread 原文组成。Deep Agents 的 [Memory and Skills](https://docs.langchain.com/oss/python/deepagents/code/memory-and-skills) 使用 `AGENTS.md` 和文件化记忆保存稳定规则，而 [FilesystemMiddleware](https://github.com/langchain-ai/deepagents/blob/master/libs/deepagents/deepagents/middleware/filesystem.py) 支持临时状态、持久存储的组合，并把过大的工具结果卸载到文件，降低上下文窗口压力。本项目采用任务级本地工作区，不照搬其云 sandbox 和全局自动记忆。

### Workflow 项目存储映射

当前优先复用已有数据库表，不新增独立 JSON 状态仓库：

| 数据对象 | 当前职责 | 本轮扩展 |
| --- | --- | --- |
| `SolutionAsset` | 解决方案资产及 Workflow 关联 | 作为稳定的 Workflow 项目根，保存项目名称、状态、当前版本和关联 Workflow |
| `SolutionAssetVersion` | 资产快照 | 保存每次用户确认后的完整线性项目版本，包括原始需求、对话、Code Contract、计划、代码文件、中间产物索引、测试、反馈摘要、重构结果和 Graph 映射 |
| `SpecToGraphTask` | 生成任务与 checkpoint | 作为一次创建或继续编辑会话；增加 `asset_id`、`workflow_id`、`base_version_id` 和 `task_mode` 关联，并持续保存未确认的工作状态 |
| `WorkflowGraphVersion` | 可执行 Graph 版本 | 保存每次项目确认后生成的 Workflow Graph 版本，并通过 `related_context` 指回对应项目版本和代码快照 |
| `WorkflowProjectEvent`（新增） | 项目级追加式事件时间线 | 记录用户对话、Agent 摘要、代码修改、测试、HTML 反馈、确认、版本创建、版本删除和恢复等事件；删除结果版本不能删除对应历史事件 |

数据库是项目内容的主存储。考虑到多数项目代码规模较小，首版可以把源代码文件集合、对话、计划、反馈和测试证据存入 `SolutionAssetVersion.snapshot`，无需先拆出复杂的制品表。文件系统工作区从数据库快照物化，用于 DeepAgent 编辑、安装依赖和运行测试；本地工作区丢失时必须能够从数据库恢复，不能只在数据库里保存一个可能失效的路径。

项目时间线与结果版本分层保存：`WorkflowProjectEvent` 是不可覆盖的过程记录，按 `asset_id` 聚合所有创建和编辑会话；`SolutionAssetVersion` 与 `WorkflowGraphVersion` 是用户确认后的结果快照。用户可以删除某个结果版本，但不能因此抹掉项目时间线中的版本创建、使用和删除事件。首版不建设分支树，所有版本按同一项目内递增版本号线性排列。

### 继续编辑与升级流程

1. 用户从 Workflow 或 Solution Asset 点击“继续编辑 / AI 修改”。
2. 系统读取当前 `SolutionAssetVersion`，创建新的 `SpecToGraphTask(task_mode=edit)`，并物化独立工作区。
3. 主 DeepAgent 恢复需求、对话、代码、测试和历史反馈；用户补充新要求后继续修改。
4. 自动测试通过后仍使用固定 HTML 页面验收；未确认前不改变当前运行中的 Workflow。
5. 用户确认后执行必要重构和回归测试，始终生成新的 `SolutionAssetVersion` 与 `WorkflowGraphVersion`；旧版本不覆盖、不自动删除。
6. 整个过程不从现有 Graph 反向猜代码；始终以项目保存的源代码和上下文为修改源。
7. 创建、继续编辑、测试、确认、版本生成和用户删除动作全部追加到项目时间线，支持从 Workflow 项目页连续查看。

### 版本删除规则

- 版本只能由用户主动删除，系统和 DeepAgent 不得自动清理历史 Workflow 版本。
- 删除前展示版本号、创建时间、当前/发布状态、关联代码快照、可能受影响的调用方以及删除后是否还能恢复。
- 当前正在生效、被其他服务引用或作为项目恢复基线的版本，必须给出更强提醒；存在硬引用且无法安全解绑时阻止删除。
- 删除动作必须写入项目时间线和审计字段，至少记录版本 ID、原版本号、操作者、时间和删除原因。
- 用户删除后，系统仍知道该版本曾经存在；版本号不回收，下一次生成继续递增，不能把新版本伪装成被删除的旧版本。
- 删除某个结果版本不删除全局项目对话、Agent 修改过程和其他版本，也不影响用户继续生成后续版本。

这里的“LangChain 子 Agent”是产品层概念，工程上可以实现为 LangChain Runnable、LangGraph 编译子图或 DeepAgent `CompiledSubAgent`。关键不是类名，而是它必须拥有稳定的功能职责和受限契约，不能退化成另一个无边界的通用 Agent。

每个功能子 Agent 至少定义：

- `name` 与业务职责。
- 调用条件和在总计划中的位置。
- 结构化输入与结构化输出。
- 可调用工具白名单。
- 最大迭代次数、超时和 token 预算。
- 成功、缺信息、能力缺失、执行失败等标准状态。
- 是否属于生成 Graph 前不可跳过的必经门禁。

## 沿用已有编排与代码基线

本轮不重新发明子 Agent 分工。此前控制变量测试文档中的阶段图已经合并到本文档；现有 `SpecToGraphService`、`DEEPAGENT_COMPILER_PLAN`、`SPEC_TO_GRAPH_LONG_CHAIN_PROMPTS` 也已经按相近边界组织代码与 Prompt。迁移后的控制变量测试文档只保留用例、步骤和断言，不再承载架构决策。

在不改变原阶段语义的前提下，子 Agent 分配固定为：

| 功能子 Agent | 承接既有阶段 | 现有代码基线 | 迁移目标 |
| --- | --- | --- | --- |
| `InterviewSubAgent` | `requirement_interpreter`、`core_gap_interview`、`interview_loop` | SOP 会话的 `deepagent_interview` 分支、结构化访谈计划和对话记忆 | 由 DeepAgent 自主理解混沌输入、识别未确认事实、动态生成最多 5 个追问；只能返回 Interview Plan，不能编译图或提交资产 |
| `RequirementSubAgent` | `requirement_normalize` | `_prepare_preflight_state`、`_finalize_preflight_state`，以及 `preflight_extract`、`answer_merge`、`spec` Prompt | 将 Interview Plan 和已确认回答规范化为硬门槛字段；规则只做字段白名单、待定事实和安全校验，不替代模型理解 |
| `CapabilitySubAgent` | `capability_planner`、`capability_discovery`、`capability_implementation` | `_build_capability_plan` 与 `DEEPAGENT_COMPILER_PLAN` | 负责拆真实能力、匹配已有绑定或生成代码；单个代码实现失败时保留错误节点和成功部分，允许定点重新生成 |
| `ExecutionDetailSubAgent` | `execution_detail_interview` | `_build_preflight_questions` 与 `EXECUTION_DETAIL_QUESTION_LABELS` | 根据能力计划动态追问执行参数，不再只覆盖 Word 转 Markdown 的固定问题 |
| `GraphCompilerSubAgent` | `graph_compiler` | `build_preview`、`_build_node_summaries`、`_build_mermaid`，以及 `node_plan`、`graph_preview` Prompt | 把 Spec、能力计划、工具绑定和执行细节编译为结构化 Graph Candidate；Mermaid 只由候选图派生 |
| `GraphValidatorSubAgent` | `graph_validator` | 文档已有规则，当前服务尚无独立 Validator 实现 | 独立检查硬门槛、能力覆盖、输入输出闭合、缺口显式化和静默假完成；不能与 Graph Compiler 合并 |

以下阶段不做成可自主发挥的子 Agent：

- `session_init`：由 DeepAgent Supervisor 和状态存储初始化目标、计划、对话记忆与恢复点。
- `asset_commit`：由系统服务在用户确认且 Validator 通过后执行，继续复用 `confirm_preview` 及现有 Workflow、Solution Asset、Graph Version 写入逻辑。
- 用户确认：属于产品硬门禁，不允许 DeepAgent 或任一功能子 Agent 代替用户完成。

当前后端主流程首版已经接入 `deepagents.create_deep_agent`。SOP 入口带模型配置时先运行受限 `InterviewSubAgent`，再进入 5 个图编译/校验 `CompiledSubAgent` 阶段；没有模型配置时才使用低成本确定性兜底。现有 `preflight -> preview -> confirm` API、结构化访谈计划、规则安全闸、节点摘要、Mermaid 和资产提交契约继续保留；独立 Graph Validator、`validation_report`、一次重试/二次暂停、阶段检查点和资产快照已经落地。任何“未决定/待定”表述都不能被模型推测直接放行。Word 转 Markdown 已生成真实 `python-docx` 解析、页眉页脚处理和 Markdown 渲染代码；通用文档抽取和 JSON 清洗也生成完整代码。预览任务、执行进度、图修订和结果均持久化，页面刷新后通过任务 ID 恢复，中断后从最后完成的功能子 Agent 继续。统一能力 registry、节点内细粒度 LangGraph 持久化、子 Agent 预算/超时仍按 TODO 继续实现。

## 用户体验

Spec-to-Graph 应采用“自由输入 + 结构化抽取 + 进度式确认 + Graph 预览”的混合交互。

推荐步骤页：

1. **输入内容**：用户粘贴 SOP、长文本、Markdown、纯文本 Skill 或部分流程设想。
2. **预检抽取**：系统抽取目标、输入来源、期望输出、关键步骤、约束、风险和不确定点。
3. **核心补齐**：缺少硬门槛时阻断，把全部核心缺口总结成一段话，用户用一次自由描述补充。
4. **能力规划**：系统拆出真实执行能力，判断哪些步骤需要工具、代码、文档解析、知识库、人工确认、子流程或 Agent。
5. **资产/能力发现**：系统先以当前用户可检索的 Solution Asset 快照执行重复需求检测，再查精确指纹、结构化元数据和独立内部 RAG，查找内置/API/MCP 工具、可调用的已发布 Workflow、AI 应用和其他正式能力资产；不检索普通 Code Node。
   - 精确匹配已有资产时暂停后续生成，弹出资产选择窗；用户明确选择复用、覆盖/编辑或重新创建后继续。
   - 只有语义相似但没有达到精确匹配时，显示“发现相似资产”非阻断提醒和差异摘要；用户可以复用、在有权限时覆盖/编辑、继续创建新对象或忽略提醒。
   - 弹窗至少展示资产名称、匹配原因、关键相同点、关键差异和关联 Workflow，不展示资产版本号。
   - 用户必须主动选择“复用现有资产”“覆盖/编辑原资产”或“创建新的独立资产”后，DeepAgent 才能继续精确命中分支；用户也可以取消。无编辑权限时不提供覆盖动作。
6. **执行细节访谈**：系统最多追问 5 个真正影响流程的参数，例如标题映射、转换库、保存路径、输出格式、权限和人工确认条件；未回答前不生成图。
7. **Graph Preview**：展示 Mermaid、节点摘要、能力计划、缺口、验证报告和变更说明。
8. **对话改图**：用户在 Mermaid 旁描述并行、串行等调整，系统修改结构化候选图、重新编译并校验，修订记录写入持久任务。
9. **二次确认资产化**：系统再次提示用户确认流程图；只有用户明确确认后才创建 Workflow 草稿、解决方案资产和初始 Graph 版本。

对话区不得因为硬门槛已满足而消失。信息不足时展示定向追问；信息完整时展示“可直接生成，也可继续补充”的自由对话入口。

### 人工确认节点边界与运行语义

人工确认不是对纯计算结果的二次确认，而是 Workflow 中一个可选的副作用安全闸：

- 适用场景：发送、发布、写入外部系统、删除外部数据、支付、提交外部系统等不可逆或有外部影响的动作之前。
- 不适用场景：普通代码转换、字段提取、格式化、排序、汇总等已经由确定性图定义好的纯计算步骤。
- 运行时进入 `waiting` 状态，向前端返回 `human_pending` 请求；这不是失败，也不能被标记为成功。
- 用户点击“确认并继续”后，系统通过带原始输入和决定的恢复接口继续执行；点击“取消”后安全结束在结束边界，后续副作用节点不执行。
- 原始等待轨迹和恢复轨迹都保留，便于审计；同一等待轨迹不能重复提交决定。
- 循环体/迭代体首期不允许放置人工确认节点，避免局部子图暂停造成不可控的嵌套恢复状态。

### 长任务进度与恢复

- 图预览生成通过 `SpecToGraphTask` 落库，HTTP 请求只负责创建任务并返回 `task_id`。
- 页面展示 Requirement、Capability、Execution Detail、Graph Compiler、Graph Validator 五个真实执行阶段，不用单一转圈代替进度。
- 每个阶段开始和完成时保存当前步骤、已完成步骤、阶段结果和 trace；恢复时不重复已完成阶段。
- 前端将 `task_id` 写入 URL，刷新后重新读取任务。完成任务直接恢复 Preview；运行任务继续轮询；超过租约时间无更新的任务标记为 `interrupted` 并续跑。
- confirm 可以只提交 `preview_task_id`，后端从已完成任务读取预览并重新执行 Graph Validator，不依赖前端长时间保留大对象。

### Graph Preview 修改方式

- 用户不直接编辑 Mermaid，而是通过自然语言描述要新增、删除、修改的节点或连线。
- 对话式改图以结构化 `graph_candidate` 和 `node_summaries` 为源数据，Mermaid 每次由结构化图重新生成。
- 每次修改后展示简短变更摘要，至少说明新增、删除、修改的节点、连线、注释和待补能力。
- 用户确认资产化之前，修改仍属于当前生成会话；确认之后的结构变化必须进入 Graph Patch 和 Graph 版本管理流程，不能静默覆盖历史版本。
- 从已有资产重新生成 Graph Preview 时，资产记录的初始图只作为 `base_graph`，关联 Workflow 当前图作为 `current_graph`，新预览作为 `proposed_graph`。更新旧 Workflow 前必须执行三方差异与冲突检测。
- 无冲突时向用户展示 Graph Patch，并让用户选择更新关联 Workflow 或创建新 Workflow；存在冲突时标出人工修改与新生成修改的重叠节点/连线，阻止自动应用，要求用户决定保留或合并。

## 硬门槛

进入 Graph Preview 前，首版至少需要满足四个硬门槛：

| 字段 | 说明 | 缺失行为 |
| --- | --- | --- |
| `goal` | 用户要解决的问题或自动化目标 | 阻断，追问目标 |
| `input_source` | 输入来自哪里、是什么形态 | 阻断，追问输入来源 |
| `expected_output` | 期望产出内容、文件、结构或动作 | 阻断，追问期望输出 |
| `key_steps` | 能支撑图结构的关键步骤 | 阻断，追问关键步骤 |

工具、代码、输出格式细节、异常处理、质量评价、权限风险等不一定阻断 Spec 抽取，但会阻断“可执行图”生成。它们必须在执行细节访谈中确认，或者由能力编译器形成真实实现；不能作为图内 TODO 被吞掉。

## 长期目标编排流程（工具能力延后）

以下流程保留为长期方向。当前迭代跳过能力索引、向量召回、已有工具/MCP/Agent/子流程复用以及 Code Node 转工具分支，直接从已确认需求进入代码规划、实现和验证。

```mermaid
flowchart TD
    A[用户粘贴混沌内容] --> B[DeepAgent Supervisor 主入口]
    B --> C[生成或更新执行计划]
    C --> D[调用 InterviewSubAgent]
    D --> D1[结构化 Interview Plan]
    D1 --> D2[RequirementSubAgent 规范化与事实安全闸]
    D2 --> E{核心信息是否足够}
    E -->|不足| F[调用 Core Gap Interview 受限分支]
    F --> G[回答写入状态与访谈资产]
    G --> C
    E -->|足够| H[调用 Capability Planner 子 Agent]
    H --> I[生成规范化能力查询]
    I --> I1[精确指纹与元数据过滤]
    I1 --> I2[独立内部 RAG 语义召回]
    I2 --> J{候选是否兼容且可复用}
    J -->|完整兼容| K[复用已有工具/MCP/Agent/子流程]
    J -->|部分兼容| K1[克隆引用并生成最小 Graph Patch]
    J -->|无现成能力但可确定实现| L[调用 Code Implementation 子 Agent]
    J -->|无法真实实现| G
    L --> L1[隔离环境安装依赖并运行测试]
    L1 --> L2{代码是否通过验证}
    L2 -->|通过| M[写入可运行 Code Node 与调试证据]
    L2 -->|失败| M1[写入 failed Code Node 与错误记录]
    K --> N[调用 Execution Detail Interview 受限分支]
    K1 --> N
    M --> N
    M1 --> N
    N --> O{执行参数是否足够}
    O -->|不足| F
    O -->|足够| P[调用 Graph Compiler 子 Agent]
    P --> Q[调用 Graph Validator 受限子 Agent]
    Q --> R{是否通过}
    R -->|存在可修复失败| S[生成 needs_repair 预览]
    S --> S1{用户选择}
    S1 -->|重新生成失败节点| C
    S1 -->|切换模型后重试| C
    S1 -->|暂时保存| S
    R -->|通过| T[Graph Preview]
    T --> U[用户确认]
    U --> V[系统提交 Workflow 草稿 + Solution Asset + Graph 初始版本]
```

## 技术边界

| 层 | 职责 | 说明 |
| --- | --- | --- |
| DeepAgent Supervisor | 产品主入口和总调度者 | 维护目标、计划和 ReAct Loop；选择并调用受限功能子 Agent；根据结果更新计划、补问或推进下一阶段 |
| LangChain / LangGraph 功能子 Agent | 受限功能执行层 | 把需求抽取、访谈问题生成、能力规划、工具发现、Graph 编译和验证封装成稳定分支；提供结构化输入输出、工具白名单、迭代预算和错误状态 |
| LangGraph / 状态与门禁 | 可恢复流程约束层 | 保存计划和阶段状态，承载中断恢复、条件边、用户确认、不可跳过门禁以及功能子 Agent 的编译子图 |
| LangChain 基础能力 | 模型与工具适配层 | 提供模型适配、工具协议、结构化输出和中间件；不再用手写长 Chain 承担主调度和复杂自主推理 |
| Skill | 可选领域知识层 | 只补充特定领域知识或操作说明，不负责定义 Spec-to-Graph 的固定主流程 |
| Graph Validator | 独立校验层 | 校验核心字段、能力覆盖、输入输出闭合、缺口显式化和资产完整性 |
| Asset Recorder | 资产记录层 | 保存原始输入、访谈、记忆、Spec、能力计划、工具发现、Graph、验证报告和版本 |
| Internal Capability Index | 系统内部能力检索层 | 独立于用户业务知识库，索引 Workflow、工具、代码和 Agent 的紧凑能力卡片；执行权限过滤、混合召回和候选排序 |
| Tool Catalog | 工具登记与权限控制层 | SQL 保存稳定工具 ID、来源、内容哈希、schema、状态、作用域、所有者、可见/调用权限和代码入口；所有发现与执行必须先通过该层 |
| Local Code Executor | 代码实现与验证执行层 | `CodeImplementationSubAgent` 在项目内独立任务目录和 `uv/venv` 写代码、解析依赖并运行测试；不得直接修改 API 服务进程的 Python 环境，也不宣称是安全沙箱 |

## 状态模型

`SpecToGraphState` 至少包含：

| 字段 | 说明 |
| --- | --- |
| `raw_input` | 用户原始输入，不覆盖 |
| `supplement_text` | 用户补充内容 |
| `execution_plan` | DeepAgent 生成并持续更新的显式计划，包括当前步骤、已完成步骤、下一步和阻断原因 |
| `conversation` | 系统追问和用户回答 |
| `conversation_memory` | 已确认字段、待定项、开放问题和摘要 |
| `requirement_state` | 目标、输入、输出、关键步骤、约束、风险、置信度 |
| `hard_missing_fields` | 阻断 Spec 的核心缺失字段 |
| `execution_missing_fields` | 阻断可执行图的执行参数缺失字段 |
| `capability_plan` | 所需能力、已匹配能力、代码实现方案和候选运行形态 |
| `capability_query` | 当前需求规范化后的能力检索表达、结构化过滤条件和查询指纹 |
| `asset_match` | 基于 Solution Asset 当前快照得到的精确/相似候选、差异摘要、所有权、可管理性和对应可调用 Workflow 外壳 |
| `reuse_decision` | 候选资产、匹配分数、兼容性报告以及复用、局部改造或新建的决策理由 |
| `tool_resolution` | 工具 / MCP / Workflow / AI 应用绑定结果及理由 |
| `tool_catalog_matches` | SQL Tool Catalog 中经过状态和权限过滤后的工具候选，以及对应内部向量检索分数 |
| `tool_or_code_spec` | 已选工具绑定、完整代码实现或子流程规格 |
| `debug_plan` | 能力补齐后的最小验证样例和调试路径 |
| `graph_candidate` | 候选图，包括节点、边、真实参数绑定和输入输出 schema |
| `validation_report` | Graph Validator 的校验结果 |
| `asset_snapshot` | confirm 后写入解决方案项目的完整稳定快照；每次用户确认有效更新时形成一个线性项目版本，用于恢复、继续编辑、审计和回退 |
| `task_id` / `task_status` | 持久化长任务标识与 `queued/running/completed/paused/interrupted` 状态 |
| `stage_checkpoint` | 已完成阶段、阶段结果、trace 和下一恢复点 |

## 节点摘要

Graph Preview 必须同时展示 Mermaid 和结构化节点摘要。节点摘要首版标准字段：

| 字段 | 说明 |
| --- | --- |
| `node_id` | 稳定节点 ID |
| `name` | 业务可读节点名称 |
| `workflow_node_type` | `start`、`llm`、`tool`、`code`、`dataset_retrieval`、`document_extractor`、`condition`、`human_confirmation`、`end` 等 |
| `description` | 节点职责说明 |
| `inputs` | 节点输入 |
| `outputs` | 节点输出 |
| `upstream` / `downstream` | 上下游节点 |
| `status` | Graph Preview 中只允许 `generated`；未实现能力不能进入候选图 |
| `todo` | 后续补全项 |
| `annotation` | 给用户看的节点旁注 |
| `asset_refs` | 关联工具、文档、代码规格、能力规格或测试样例 |

节点名称必须业务可读，不能使用 `tool_1`、`llm_node_2` 这类技术占位名。Mermaid 标签应避免 Markdown 有序列表前缀，统一使用 `步骤1：xxx` 这类可渲染文本。

## 能力规划

`Capability Planner` 需要把业务步骤拆成真实能力，而不是直接把步骤改写成节点说明。

能力类型包括：

- 文档解析能力，例如 Word/PDF/Markdown 读取、正文提取、图片提取。
- 格式转换能力，例如 Word 到 Markdown、CSV 到 JSON、文本清洗。
- 模型能力，例如分类、摘要、问答、结构化抽取、生成草稿。
- 知识库能力，例如检索政策、案例、FAQ。
- 外部工具能力，例如订单查询、短信发送、飞书通知、HTTP API。
- 代码节点实现，例如字段清洗、格式校验、批处理转换；默认只属于当前 Workflow，不能被其他 Workflow 直接检索复用。
- 人工确认能力，例如高风险动作审批、发布确认、异常兜底。
- 评估能力，例如输出格式校验、质量评分、安全检查。
- 子 Workflow / Agent 能力，例如复用已有流程或平台内已注册的 Agent 能力。

没有现成能力时，系统必须先尝试生成完整可执行代码，并为失败尝试记录：

- 无法实现或测试失败的能力名称。
- 缺失原因。
- 期望输入。
- 期望输出。
- 建议运行形态：`builtin_tool`、`mcp_tool`、`sub_workflow`、`code_node`、`deepagent_task` 等。
- 已生成代码、锁定依赖、输入输出 schema、最小调试断言、运行错误和模型信息。

若单个 Code Node 不能生成可靠实现，不删除其他成功节点，也不把失败节点伪装成 `ready`。Graph Compiler 生成 `needs_repair` 预览，失败节点展示原因和“重新生成”入口；用户可以只重跑该节点。连续多次失败时提示用户切换更强模型，具体次数和文案留到实现阶段确定。

## 复用优先的内部能力目录

这里的“缓存”不是响应缓存，而是一个可检索、可验证、可版本化的能力资产层。所有新需求都先执行资产重复检测和能力发现，再决定是否生成新资产。内部能力目录至少索引以下对象：

- `solution_asset`：Spec-to-Graph 原始输入、访谈确认结果、规范化 Requirement、约束、能力计划、初始 Graph Candidate 和内容指纹；这是判断重复需求的唯一语义来源。
- `published_workflow_capability`：已发布 Workflow 的只读调用外壳、输入输出 schema、版本和健康状态；用于判断能否直接调用，不用于反推原始需求是否相同。
- `tool`：内置工具、API Tool、MCP Tool 的描述、参数 schema、权限范围、健康状态和副作用等级。
- `agent_capability`：平台 Agent / AI 应用及受限子 Agent 的职责、工具权限、输入输出和调用预算。

普通 Code Node 不进入内部能力目录。它随当前 Workflow 保存代码、输入输出、依赖锁、Python 运行时和测试证据，但不会生成独立能力检索卡片，也不会被另一个 Spec-to-Graph 任务自动选中。只有完成“Code Node 转自定义工具”后，新工具才以 `tool` 类型进入 `ToolCatalog` 和独立能力向量索引。

### Solution Asset 去重边界

- 重复检测比较 Solution Asset 当前保存的 `source_text`、`conversation_memory`、`requirement_state`、`capability_plan`、约束和初始 `graph_candidate`，不比较当前 Workflow 的可变 Graph。
- 当前 Workflow 可能被用户在画布中修改、调试或发布；这些变化不倒推修改 Spec-to-Graph 资产。当前阶段不为中间资产建立自动版本分支。
- 当前用户命中已有资产时，界面展示资产名称、匹配原因、关键相同点、关键差异、权限和关联最终 Workflow，并提供“复用现有资产”“覆盖/编辑原资产”和“创建新的独立资产”。无编辑权限时隐藏或禁用覆盖动作。
- “复用现有资产”直接进入已有资产及其当前可用产物；“覆盖/编辑原资产”回到本人资产的输入、访谈和图预览流程继续修改；“创建新的独立资产”创建新的 Asset ID，不继承版本号、父版本或分支关系。
- 精确匹配以规范化目标、输入、输出、关键约束和内容指纹均一致为首版门禁；向量相似度只用于发现相似候选，不能单独触发阻断弹窗。
- 精确资产命中属于 Human-in-the-Loop 决策门禁。用户选择前，系统不得继续调用代码生成、Graph Compiler 或资产提交，也不得根据相似度自动覆盖、复用、合并或新建。用户明确选择重新创建后，系统不得继续以“重复”为由阻止。
- 其他企业用户只能检索并使用已发布且授权给自己的 Workflow/能力外壳。系统可以用其背后的私有资产做服务端匹配，但返回结果不得泄露资产名称、原始输入、访谈、Spec、代码、Graph Candidate 或创建过程。
- 未发布的用户私有资产不得进入其他用户的检索 namespace；创建者、资产管理员和明确授权的研发角色除外。

### 三级权限与本地优先

1. **平台公共能力**：由平台管理员维护，授权用户只读调用；底层研发资产仅平台维护者可见。
2. **企业/租户受控能力**：由创建者或企业管理员发布，企业用户按授权调用但不能修改；只有创建者、管理员或被授予研发权限的人可以查看底层 Solution Asset。
3. **用户私有资产**：默认只对创建者可见、可检索、可编辑；只有显式发布后才产生可被其他用户调用的 Workflow/能力外壳。

当前本地版没有租户上下文，首版按单用户私有 namespace 实现，但模型和索引必须预留 `scope_type`、`scope_id`、`owner_id`、`visibility`、`editable_by` 和 `invocable_by`，避免远程化时重新迁移资产语义。

### 低 Token 检索漏斗

1. **规范化**：`RequirementSubAgent` 输出紧凑 `capability_query`，只包含目标、输入输出 schema、关键约束、权限域和副作用，不把整段对话投入检索。
2. **零 Token 精确查找**：使用规范化内容指纹、能力类型、输入输出类型、租户/用户权限和启用状态查询结构化索引；完全相同且仍有效的资产可直接进入兼容性验证。
3. **低成本混合召回**：精确查找失败后，对紧凑能力卡片执行向量检索，并可叠加关键词/BM25 与结构化过滤；默认只保留少量 Top-K 候选。
4. **确定性兼容性验证**：比较输入输出 schema、依赖运行时、工具权限、认证主体、副作用、版本、健康状态和 Graph 门禁。该阶段优先使用代码规则，不调用 LLM。
5. **歧义裁决**：只有多个候选均达到阈值但无法确定选择时，才把压缩后的候选摘要交给专职 Agent/模型排序；不得把完整 Workflow、代码和历史对话全部放入上下文。
6. **复用决策**：输出 `reuse_exact`、`reuse_with_patch`、`compose_capabilities` 或 `create_new`，并给出可展示、可审计的理由。

语义相似度只能用于召回，不能单独决定复用。Word 转 Markdown 的两个需求即使文字相似，也可能因为图片目录、页眉页脚规则、表格处理、运行环境或权限不同而需要不同配置。系统应把差异展示给用户，由用户决定复用、覆盖/编辑现有对象，还是创建新的独立对象。

### 去重与生命周期

- 幂等键只防止重试、重复点击和并发回调造成非用户意愿的重复创建；用户查看命中信息后明确选择“重新创建”时，必须允许生成新的独立对象 ID。
- 已有 Solution Asset 与当前需求完全或高度匹配时，界面展示“发现已有资产”、匹配理由和差异；用户可以复用现有资产、在有权限时覆盖/编辑，或创建新的独立资产。对其他用户只展示其有权调用的最终 Workflow/能力外壳，不暴露私有研发资产。
- 部分满足时展示关键差异，不自动建立资产分支；用户选择复制后，系统可以复用原工具引用并生成最小 Graph Patch，但不能抽取其他 Workflow 的普通 Code Node 当作共享能力，新副本仍是独立资产。
- 能力索引记录 `active/deprecated/disabled/unhealthy`、版本、最后验证时间和质量证据。停用、无权限、schema 不兼容或健康检查失败的候选不得自动绑定。
- 运行结果、失败率、耗时和人工接受/拒绝结果可以回写为排序信号，但不能直接覆盖资产内容或绕过重新验证。

## 代码实现与依赖隔离

`CodeImplementationSubAgent` 不接收任意平台权限，只接收单个缺失能力的结构化规格，并在受限环境中完成：当前 Workflow Code Node 的代码生成、依赖解析、安装、执行、测试、静态校验和实现快照写入。它不负责把代码自动注册成工具。

- 能力发现阶段优先复用已有正式工具；没有合适工具且可以确定性实现时，才为当前 Workflow 生成新 Code Node。
- 禁止向 Flask/Celery/API 服务所在的全局 Python 环境直接执行 `pip install`。
- 允许从项目配置的 PyPI/兼容 Python 包索引安装实现所需依赖，不设置业务包白名单，也不要求用户逐个确认；任意 Git URL、本地路径或未配置来源不属于该默认授权范围。
- 首版自动依赖安装范围只包含隔离 `uv/venv` 中的 Python 包。不得从 Agent 或 Web/API 路径调用 `sudo`、Homebrew、MacPorts、Winget、Chocolatey、系统 MSI/PKG 安装器或其他宿主机包管理命令。
- 若生成实现确实要求 `ffmpeg`、LibreOffice、Pandoc 或其他系统程序，构建阶段检测可执行文件/版本；缺失时将任务置为 `waiting_for_system_dependency`，生成简短的平台对应安装手册并停止 Graph Preview，不尝试提权或自动修复。用户完成安装后点击“重新检测并继续”，任务从原检查点恢复。
- 每次构建使用独立任务目录和隔离 `uv/venv`，固定 Python 运行时。每个生成 Code Node 的实现快照必须包含独立 `requirements.lock`，按 `package==exact.version` 锁定实际解析并安装的直接依赖与传递依赖，不接受 `>=`、`~=` 或未声明版本作为可运行产物。
- 每个生成 Code Node 的实现快照同时保存精确 `.python-version`；平台安装清单固定 `uv` 版本。执行环境的身份至少由操作系统/架构、Python 实现与精确版本、`uv` 精确版本和 `requirements.lock` 哈希共同确定，任一项不一致都不能复用旧验证结果。
- `requirements.lock` 必须由依赖解析/安装结果生成并与实际测试环境核对，不能只采用模型预估的版本文本；同时保存锁文件哈希、包来源、安装日志、网络访问声明和资源限制。
- Code Node 代码、`requirements.lock` 或 Python 运行时发生变化时，原测试证据立即失效，必须重建隔离环境并重新执行校验；只有锁文件哈希与已验证环境一致时才能复用环境缓存。转换后的自定义工具沿用同一规则。
- Code Node 和已注册自定义工具都不执行依赖新版本检查，不显示升级提醒，也不允许后台任务自动改写 `requirements.lock`。只有用户明确发起修改或重新生成时才允许重新解析依赖；修改完成前，原实现继续使用原锁文件和已验证环境。
- 禁止在正常运行路径调用 `uv self update`、`uv python upgrade`、`@latest` 或其他隐式追新命令。未来跨平台安装脚本使用固定版本的 `uv` 安装地址，再通过 `uv python install <精确版本>` 和 `.python-version` 建立本地受管 Python；安装脚本本身及下载产物校验属于后续交付项，不阻塞当前 Spec-to-Graph 主流程。
- 通过最小样例、异常样例、AST/静态检查和运行测试的代码节点标记为 `ready`。失败节点可以作为带真实代码尝试、错误和测试证据的 `failed` 节点进入 `needs_repair` Graph Preview，但不得执行、发布或转换为工具。
- 重新生成只替换目标失败节点的实现快照并重新验证受影响下游，其他已经成功的节点、连线和配置保持不变。多次失败时保留全部尝试记录并提示用户切换模型。
- Workflow Code Node 保存可追踪的实现快照引用和运行配置，但该引用不是共享能力 ID，不能被其他 Workflow 直接绑定复用。

## Code Node 转自定义工具

Workflow 画布中的可运行 Code Node 提供“转化为工具”动作。该动作是代码从当前流程实现提升为跨 Workflow 可复用能力的唯一入口，并且必须由用户主动触发；Spec-to-Graph、DeepAgent 和后台任务都不得自动提升代码。

转换流程至少完成：

1. 读取 Code Node 的完整代码、输入输出 schema、`requirements.lock`、`.python-version`、`uv` 版本、平台信息和测试证据。
2. 优先读取用户为 Code Node 编写的名称和描述。若字段为空、仍是默认节点文案、只包含“代码节点/处理数据”等泛化内容，或与代码、输入输出和测试行为明显不一致，则 AI 生成名称/描述修改建议；建议只作为可编辑预填值，不能静默覆盖用户内容。
3. 展示工具转换确认框，允许用户编辑名称和描述，并查看输入输出 schema、锁定依赖和运行时摘要；取消或未确认时不得创建工具包、Catalog 记录、索引任务或 Graph Patch。
4. 只有用户主动发起当前 Code Node 转换时，才使用确认中的名称/描述执行相似工具检索，并使用规范化代码、输入输出 schema、`requirements.lock` 和 Python 运行时指纹执行可靠一致匹配。系统不扫描其他 Workflow，也不主动推送待重构节点。
5. 指纹全部一致时标记“可直接复用”；代码或契约任一不同但名称/描述语义接近时只标记“可能相似”，展示具体差异，不能宣称两个实现相同。
6. 用户选择“复用现有工具”或“创建新的自定义工具”。当前转换流程不提供“覆盖现有工具”；修改已有工具属于未来独立的工具重构能力。
7. 选择复用时不创建新工具、不写新向量，只验证现有工具 schema 与当前 Code Node 契约；用户仍可选择是否一键用该 Tool Node 替换当前代码节点。
8. 选择新建时，生成受管自定义工具包，保留当前 Code Node 的代码和全部锁定版本，不在转换时自动升级或放宽依赖；随后在隔离环境中按锁文件重建并执行工具契约测试。
9. 测试通过后创建新的用户私有 `ToolCatalog` 记录；用户确认后的名称与描述作为 Spec-to-Graph 向量正文，分类、参数、依赖、代码和版本只保存在 SQL/工具包或索引 metadata。
10. SQL 提交成功后写入持久化索引状态，由 `ToolVectorSyncWorker` 异步同步用户确认的名称和描述；向量化失败不影响按名称、稳定 Key 或手动选择直接调用，只暂时影响语义召回。
11. 用户选择只创建工具时保留当前 Code Node；选择同时替换当前节点时，由系统生成并应用一次原子 Graph Patch，把当前 Code Node 换成引用所选自定义工具的 Tool Node。
12. 一键替换自动继承节点名称、画布位置、输入变量映射、输出引用、所有入边和出边，不要求用户手工删除节点或重新连线。替换前重新确认 schema 兼容并执行 Graph Validator。
13. schema 不兼容、Graph Validator 失败或 Workflow 已被并发修改时，阻止 Graph Patch 并保留原 Code Node；已经成功复用或创建的工具操作不回滚，用户可以修正映射后再次替换。
14. Graph Patch 成功后保存新的 Workflow Graph 版本，原 Code Node 仅保留在历史版本和转换来源记录中，支持沿用现有 Graph 版本能力回退。

只有完成以上流程的自定义工具才能被后续 Spec-to-Graph 任务发现和复用。原始 Code Node 不因为转换成功就自动获得跨 Workflow 复用语义。

### DeepAgent 本地执行边界

当前依赖 `deepagents==0.5.4` 已提供 `LocalShellBackend`，可以给 Agent 增加本地文件与 `execute` 命令能力，不需要接入外部 Sandbox Provider。但该 backend 直接以宿主进程用户权限执行命令，不提供进程、文件系统、网络或密钥隔离；`root_dir`、`virtual_mode`、虚拟环境和工作目录都不能把它提升为安全沙箱。

当前首版确定使用项目内本地受限执行器：

- DeepAgent Supervisor 和其他功能子 Agent 不获得 shell；只有 `CodeImplementationSubAgent` 获得代码写入、依赖安装、测试执行和结果读取能力。
- 每个构建任务使用 `storage/local/spec_to_graph/runs/<task_id>/` 独立工作目录，不允许访问项目源码、`.env`、用户上传目录和其他任务目录。
- 根据 Python 版本与依赖锁哈希创建或复用 `uv`/`venv` 环境，依赖安装不进入 Flask/Celery 当前环境。
- 不把原始 `LocalShellBackend.execute` 直接暴露给模型；项目提供参数化受限工具，例如 `write_code`、`install_locked_dependencies`、`run_validation` 和 `run_tests`，内部使用非 shell 字符串拼接的 subprocess 参数执行。
- 子进程使用最小环境变量、固定工作目录、超时、输出上限、进程组终止和依赖允许/拒绝规则；默认不传递 API Key、数据库 URL、用户凭据和完整宿主环境。
- 该方案隔离 Python 依赖并降低误操作范围，但不是安全沙箱，不能可靠阻止恶意代码访问宿主网络或当前用户可读文件。当前产品只承诺本地单用户、受信输入；如果未来进入远程或多用户部署，再作为新的独立安全议题评估，不提前引入远程沙箱复杂度。
- 原始 `LocalShellBackend` 只允许作为开发者调试开关，不从 Web/API 用户输入路径启用。
- 首版明确不接入 Modal、Daytona、LangSmith 等远程 Sandbox Provider，也不要求 Docker、Kubernetes 或额外沙箱服务配置。

### 首版 Python 运行时与 JavaScript 边界

- 当前 Workflow `CodeNode` 只有 Python 契约：代码必须声明单个 `main(params)`，后端通过 Python AST 校验后在 API 进程中 `exec`。当前节点没有 `language` 字段，也没有 JavaScript/Node.js 运行器。
- 现有 `deepagents==0.5.4` 包不包含 QuickJS extra，项目也未安装 `langchain-quickjs`；不能把官方最新文档中的 Interpreter 当作已经接入的能力。
- 官方 QuickJS Interpreter 执行的是嵌入式纯 JavaScript 内存代码，用于循环、分支、重试、结构化数据处理和通过 PTC 编排白名单工具。它不是 Node.js，不能使用 npm、Node 模块、Shell、文件系统或任意网络。
- 首版不为 DeepAgent 安装或接入 QuickJS。它即使能减少部分 Agent 内部工具编排 token，也不能完成本产品要求的依赖安装、代码测试和能力注册，不值得为当前主流程增加新的版本与中间件复杂度。
- 首版由 `CodeImplementationSubAgent` 生成 Python 代码，在任务独立的 `uv/venv` 中安装依赖并完成静态检查、测试和能力注册；随后 Workflow Python CodeNode 也必须迁移到同一类本地受限执行器，不能继续在 API 进程直接 `exec`。
- JavaScript/Node.js/npm 不是首版能力。未来只有出现明确的 JavaScript 工具需求时，才另行设计独立 Node.js 本地运行时、依赖锁、进程限制和 Code Node 语言契约；不使用 QuickJS 冒充可安装 npm 依赖的运行时。

## 工具注册表与启动同步

当前内置工具由 `providers.yaml`、各 Provider 的 `positions.yaml`、工具 YAML 和 Python 工厂函数直接加载到内存；API Tool 与 MCP Tool 已有账号范围数据库表，但内置工具没有统一 SQL 控制面。目标不是把所有代码塞进数据库，而是建立统一 `ToolCatalog`：

- **实现来源**：内置工具代码、YAML 和受管工具包仍保存在受控文件/包目录，SQL 只保存代码入口和包引用，不把任意 Python 文本当成可直接执行数据。
- **控制来源**：工具能否被 UI、Workflow、DeepAgent 或 Capability Discovery 发现和执行，只由 SQL 中的 `status`、`scope`、`owner`、`visibility`、`invocable_by` 和权限策略决定。
- **发现索引**：复用当前向量数据库 Provider，创建独立于 Dataset Collection 的系统能力 Collection；向量记录只保存紧凑工具卡片、稳定 Catalog ID 和过滤元数据。
- **兼容现有类型**：内置工具、API Tool、MCP Tool 可以继续保留各自执行表和 Provider Manager，`ToolCatalog` 作为统一目录引用原对象，不强行把三种运行模型合并成一张执行表。

### 启动同步流程

1. 服务完成数据库初始化后，扫描受管 `providers.yaml -> positions.yaml -> tool.yaml/Python entrypoint`，提取统一 `ToolManifest`。
2. Manifest 至少包含稳定来源类型、Provider ID、Tool ID、名称、描述、分类、输入 schema、代码入口、依赖/凭据声明、内容哈希和包来源。
3. 使用 `(source_type, provider_key, tool_key)` 幂等 upsert SQL Tool Catalog。内容哈希未变化时只校验状态，不更新向量。
4. 对新增或变化且允许进入发现索引的工具，生成紧凑能力卡片并 upsert 到独立系统 Collection；Point ID 使用稳定 Catalog ID。
5. 文件中消失的工具标记为 `missing/disabled`，并从可检索集合移除或过滤，不物理删除审计记录。
6. 同步结果写入 bootstrap 状态，至少记录扫描数、新增数、变更数、停用数、向量更新数、失败项和最后成功时间；单个工具失败不能伪装成全量成功。
7. 每次启动都会执行 reconcile，但只对变化项重新 embedding，避免把“每次同步”实现成“每次全量重建”。

### SQL 到向量的增量同步

- 正常工具创建、更新、启用、停用或删除必须经过 Tool Catalog Service/API；数据库事务提交后生成稳定索引事件，由同步任务对独立系统 Collection 执行幂等 upsert/delete。
- 创建或更新成功后不需要等待下一次服务启动。向量写入完成时记录 `index_status=ready`、索引内容哈希和同步时间；失败时记录 `pending/failed` 与错误，允许自动重试。
- 为避免 SQL 已提交而向量任务丢失，首版至少需要持久化待同步状态或 outbox 等价机制，不能只依赖进程内回调。
- 服务启动 reconcile 比较 SQL 内容哈希、向量 payload 哈希和文件 Manifest 哈希，补发缺失事件、修正陈旧索引，并处理直接 SQL 维护产生的差异。
- Capability Discovery 可以从向量库得到 Catalog ID，但返回候选前必须再次查询 SQL 当前状态和权限；陈旧向量不能让已禁用、已删除或无权限工具被调用。
- 直接数据库维护仅作为管理员能力；普通产品流程必须通过服务层写入，以保留权限校验、审计、索引事件和失败状态。

### 工具向量卡片契约

- `page_content` 只由 `name` 和 `description` 组成；描述是 Spec-to-Graph 发现工具的核心语义契约。
- 稳定 `catalog_id`、`source_type`、Provider/Tool Key、作用域、启用状态和内容哈希可以作为向量 payload/filter metadata 保存，但不拼进 embedding 正文。
- 分类、参数 schema、默认值、凭据、代码、README、依赖、用户配置和运行数据不进入向量正文，避免检索结果被分类词、参数名和实现细节主导。
- Capability Discovery 先通过向量召回 Catalog ID，再回查 SQL 获取参数 schema、权限、健康状态和真实入口，由确定性兼容性检查判断能否绑定到 Graph。
- 工具创建和安装要求名称、描述非空；描述不足会降低发现质量。首版不通过把分类或参数全文塞进向量来补偿低质量描述。

### 不同工具来源的同步时机

- **系统自带工具**：服务启动时完成 Manifest 扫描与 SQL reconcile 后即可对外提供服务；需要变化的向量任务进入后台队列，不等待 embedding 完成。
- **本地用户创建工具**：创建动作在同一业务流程中写入 SQL Tool Catalog，并立即排队向量任务；SQL 成功后工具可以按名称或直接选择使用。
- **远端服务工具**：只有远端服务连接成功、工具清单上传/拉取完成并通过技术校验后，才批量写入 SQL 并排队向量任务。连接或上传阶段本身可以等待，不能先创建假工具记录。
- **在线网站安装工具**：本地安装服务完成包落盘和 SQL 事务后排队向量任务；网站下载完成不等于平台安装完成。

### 向量状态提示

- 工具记录保留 `index_status=pending/indexing/ready/failed`，前端在工具列表、详情或选择器中使用轻量图标、灰色标签或 Tooltip 表示“向量化中”“已完成”“失败可重试”。
- 不使用全屏 Loading、阻断弹窗或持续转圈；大多数用户不会在创建工具后立刻执行 Spec-to-Graph，短暂最终一致性可以接受。
- Spec-to-Graph 的全局进度不等待所有工具向量化。检索时只使用 `ready` 向量，SQL 精确名称/稳定 Key 查找仍可命中已登记工具。
- 状态提示不得伪装为工具运行状态；向量化失败只影响语义发现，不代表工具代码本身不可执行。

### 增量补偿 Worker

- Tool Catalog 保存 `index_status`、`index_hash`、`retry_count`、`next_retry_at`、`last_index_error` 和 `last_indexed_at`。
- 新增或变化工具先写为 `pending`，立即排队一次；失败后写为 `failed` 并计算下一次重试时间。
- 本地 Profile 不新增 Celery Beat、APScheduler 或外部定时服务。项目内轻量 `ToolVectorSyncWorker` 在启动后运行，并按固定唤醒间隔查询 `index_status in (pending, failed) AND next_retry_at <= now` 的小批量记录。
- Worker 每轮只处理到期增量记录，不遍历全部工具、不重新 embedding 已经 `ready` 且哈希一致的工具。
- 使用数据库租约/锁避免 Flask 重载器或多个进程重复启动同一轮本地 Worker；单条任务仍以稳定 Catalog ID 和内容哈希保证幂等。
- 企业 Profile 后续可以让同一 `ToolIndexSyncScheduler` 接口改由 Celery task/beat 承载，但不改变 Tool Catalog 状态和重试语义。
- 向量化失败时工具仍可按名称、稳定 Key 或手动选择使用；UI 显示低干扰失败标识、简短错误和“立即重试”，Spec-to-Graph 提示该工具暂时不能被语义自动发现。

### 权限与绕过防护

- 文件夹中存在工具不等于工具已安装或可执行。Workflow Tool Node、Builtin Tool API、DeepAgent 和 Capability Discovery 都必须先查询 Tool Catalog 的启用与授权结果。
- 不设置人工审批状态。平台随代码提供、用户通过平台创建、或用户主动执行安装的工具，在技术校验通过后直接登记并启用；安装动作本身就是用户的信任确认。
- 任意新增但不在受管 `providers.yaml`、用户创建记录或安装服务记录中的目录直接忽略，不自动登记。进入受管清单或通过安装服务属于显式安装，不需要再次审批。
- 直接拖入 Provider 文件夹、只添加 Python 文件或只插入向量记录，都不能绕过 SQL 门禁。
- 未来在线网站提供下载时，网站发布标准 Tool Package/Manifest；平台安装服务完成包校验、文件落盘、SQL 事务登记和向量同步。网站或下载包不直接获得平台数据库连接权限。
- 原始数据库管理员仍然可以通过 SQL 修改状态，这属于系统管理权限，不属于普通平台用户能力；需要审计来源和操作者。

工具的技术校验与审批不是一回事。缺少 Manifest、schema 无效、入口无法导入、依赖安装失败或最小测试失败时标记 `invalid`，这是工具不可运行，不是等待某个人批准。首版状态收敛为 `enabled/disabled/missing/invalid` 及索引同步状态；来源单独记录为 `platform_builtin/user_created/marketplace_installed`。

## 对话与记忆

- 缺核心字段时必须阻断，不允许直接生成图。
- 每个缺失字段必须返回明确问题、字段名、问题原因和可选引导项。
- 每轮问题都要带上上一轮已确认内容，让用户知道系统为什么继续问。
- 用户回答后必须进入 `conversation[]`，并参与下一次预检。
- `跳过`、`不知道`、`待定`、`以后再说` 进入 `open_questions`，不能当成已确认事实。
- 对话本身是资产，confirm 后必须进入 `asset_snapshot`。

## Graph Validator

Graph Validator 至少需要阻止以下错误：

- 缺少核心字段仍然进入 Graph Preview。
- 混沌输入未抽取，直接判定“什么都缺”。
- 工具、代码、文档解析、外部 API 等关键能力被吞成普通 LLM 节点。
- 缺少现成能力时假装已经可运行。
- 复杂任务退化成一个大而空的 LLM 节点。
- 节点没有明确输入输出，或上下游数据无法闭合。
- 对话、能力计划、工具发现结果没有进入资产快照。

## 资产化

用户确认后，系统必须创建：

- Workflow 草稿。
- Solution Asset。
- Workflow Graph 初始版本。

当前提供简单的 Solution Asset 线性版本历史，用于重新打开、继续编辑、升级和回退项目；不提供版本树、分支或自动合并。只有用户确认一次有效项目更新时才创建新结果版本，DeepAgent 内部过程写入项目事件时间线，不把每轮工具调用都包装成结果版本。结果版本默认永久保留，只有用户主动删除；版本号永不回收，删除审计永久保留。

资产快照至少保存：

- `source_text`
- `supplement_text`
- `conversation`
- `conversation_memory`
- `requirement_state`
- `capability_plan`
- `tool_resolution`
- `tool_or_code_spec`
- `debug_plan`
- `graph_candidate`
- `mermaid`
- `node_summaries`
- `validation_report`

后续 Graph 结构发生关键变化时，继续进入 Graph Patch / Workflow Graph 版本管理流程；这属于最终可执行结果的版本管理，不等同于 Spec-to-Graph 中间资产版本管理。

## Word 转 Markdown 示例要求

用户输入：

```text
我想做一个，把我的Word文件改成MD文件。同时，因为Word文件有些页眉页脚，
我需要把这些页眉页脚处理掉。MD文件只需要输出我的正式的内容。
如果遇到图片的话，要把这些图片保留下来。
```

正确行为：

- 识别目标是 `Word -> Markdown` 转换。
- 识别输入是 Word 文档。
- 识别输出是 Markdown 文件和图片资产。
- 识别核心步骤：读取 Word、过滤页眉页脚、提取正文、保留图片、生成 Markdown、写入文件或返回下载结果。
- 继续追问执行细节：图片保存目录、图片引用规则、页眉页脚删除策略、输出文件名、表格/脚注/批注是否保留。
- 检查平台是否已有可用工具、MCP 或 Workflow。
- 如果没有现成能力，优先生成可执行代码和调试计划；无法实现时暂停并追问真实绑定，不用空节点或伪代码通过当前用例。

## 实现顺序

1. 以 DeepAgent coding harness 作为代码生产主入口，保留显式计划，但允许它围绕代码、测试和错误反馈自主迭代，不再让五个只有单次 callback 的阶段冒充完整代码 Agent。
2. 整理 `SpecToGraphState` 和 `CodeBuildState`，统一保存已确认需求、代码契约、实现计划、工作区、代码快照、依赖锁、测试结果、修复历史和最终 Graph Candidate。
3. 先形成首轮 `Code Contract`：目标、输入 schema、输出 schema、允许的文件/依赖范围、验收样例和异常样例；此时不规定 Workflow 节点边界。
4. 实现 `CodeImplementationSubAgent` 和任务独立工作区，允许优先生成单文件、长函数或过程式代码，并向其开放受限的读写代码、安装锁定依赖、静态校验和运行测试工具。
5. 建立“生成 -> 静态检查 -> 真实测试 -> 错误反馈 -> 定点修复 -> 重新测试”的闭环；达到重试上限后保存 `needs_repair`，不得伪装成功。
6. 自动测试通过后，通过现有服务端发布固定模板的任务级 HTML 测试页，按 schema 渲染输入字段、文件上传、执行按钮、结果展示、产物下载和反馈入口；HTML 不能编辑代码或 Agent 上下文。
7. 用户在 HTML 页面确认功能可用前，不执行代码拆分、设计模式改造或 Graph 编译；每轮输入、输出、错误和反馈写回任务工作区，由主 DeepAgent 恢复任务记忆并定点修复，页面只重新运行和展示。
8. 用户确认后再提取稳定职责和输入输出边界，执行代码重构、模块拆分和完整回归测试；重构不得改变已确认行为。
9. Graph Compiler 只消费重构后且回归测试通过的实现，生成 Workflow DSL；Graph Validator 必须执行相同验收样例，确认 Workflow Runtime 与 HTML 试用阶段行为一致。
10. 前端保存并展示首轮代码、HTML 试用地址、测试记录、用户确认、重构 diff、回归结果和最终 Graph Preview，形成完整溯源。
11. 建立 80% 可用性评测集，优先覆盖规范的文本处理、JSON/CSV 转换、文档解析、文件生成、批处理和确定性业务规则需求。
12. 工具发现、向量召回、MCP/API/内置工具绑定、已有 Workflow/Agent 能力复用和 Code Node 转工具全部保留在 TODO，待代码生成闭环稳定后再接回。
13. 当前模型层只实现简单可用模型选择，不绑定或猜测任何具体模型；模型能力画像、评测、推荐和按阶段路由全部留在 TODO。

尚未确认或尚未实现的事项统一维护在 [`20260709-Spec-to-Graph后续实现待办.md`](../todos/20260709-Spec-to-Graph后续实现待办.md)，不再在主 Spec 中复制第二份开放问题列表。

## 访谈记录

<details open>
<summary>完整问答记录</summary>

### Q1：DeepAgent 在第一版中是可选增强、必选依赖，还是暂不接入？

**A**：首版直接使用 DeepAgent。原因是当前模型能力已经增强，继续只围绕 LangChain 的手写链路迭代容易产生问题。但这不意味着只使用 DeepAgent：最终架构必须同时保留 DeepAgent 的自主 ReAct 能力和 LangChain/LangGraph 的流程约束；具体主从关系见 Q2。

### Q2：DeepAgent 与 LangChain/LangGraph 的主从关系是什么？

**A**：DeepAgent 是主入口和总调度者，能够自主规划和执行，但不能无计划地自由运行。LangChain/LangGraph 将每个具体功能固定成受限子 Agent，供 DeepAgent 按计划调用。目标是减少用 Skill 固化流程；Skill 只保留少量领域知识，真正的流程约束由功能子 Agent、结构化契约、预算和系统门禁完成。

### Q3：功能子 Agent 是否需要重新分组？

**A**：不重新选择。直接沿用已有控制变量测试文档中的 Mermaid、阶段表和对应代码骨架。现有阶段收敛为 5 个受限功能子 Agent：需求理解、能力编译、执行细节访谈、Graph 编译、Graph 校验；`session_init` 归 DeepAgent Supervisor，用户确认与 `asset_commit` 归系统硬门禁。首版实现已把这 5 个阶段注册为 DeepAgent `CompiledSubAgent`。

### Q4：Spec-to-Graph 相关文档如何归档？

**A**：只保留一份主 Spec 和一份主 TODO；测试文档独立放到 `docs/tests/`，且只允许包含测试范围、前提、用例、步骤、断言、命令、结果和缺陷记录。产品规划和架构决策归主 Spec，未完成事项归主 TODO。该规则同时写入 `babel-agent-os-api/AGENTS.md`，约束后续新增文档。

### Q5：DeepAgent 或功能子 Agent 失败时如何恢复？

**A**：采用一次有反馈重试。第一次失败后把结构化校验错误或执行错误反馈给当前 Agent，并自动重试一次；第二次仍失败则保存 `execution_plan`、当前阶段、错误和已完成结果，将会话置为暂停，等待用户重试或切换模型。首版不静默回退到旧 LangChain 长 Chain。DeepAgent middleware、模型/工具调用上限、HITL、模型 fallback、上下文摘要和更细预算策略先进入 TODO，不阻塞主流程代码。

### Q6：为什么不能继续为 Word 转 Markdown 等示例建立产品专用分支？

**A**：专用分支虽然响应快，但会绕过通用能力发现，并导致同类 Workflow 重复生成。新的原则是：任何需求都必须先检索正式 Workflow、工具和 Agent 能力，再根据兼容性选择直接复用、局部 Patch、组合能力或新建。没有合适工具时，由 `CodeImplementationSubAgent` 在隔离环境中为当前 Workflow 生成、安装依赖并测试完整 Code Node；该代码不会自动进入能力目录。只有用户在 Workflow 节点上主动执行“转化为工具”，代码才封装为用户私有自定义工具，进入 `ToolCatalog` 与独立 RAG，供后续任务复用。

### Q7：内部能力目录采用什么共享与权限模型，重复需求以什么对象判断？

**A**：采用 A 的三级隔离方案，并坚持本地优先。重复需求不能根据最终 Workflow 判断，因为 Workflow 只是产物，可能与原始目标存在偏差，也可能已经被用户手工修改；只能以 Spec-to-Graph 的 Solution Asset 和不可变版本快照保存的原始输入、中间访谈、Requirement、能力计划和初始图判断。命中本人资产后，应提示直接使用、编辑当前资产或重新新建。未来平台/企业可以发布公共或企业能力，普通员工只能看到和调用最终 Workflow/能力外壳，不能查看或修改底层研发资产；只有创建者、管理员或授权研发角色能维护资产。未发布私有资产仍只属于创建者。当前本地版先落单用户私有 namespace，但数据模型必须预留平台、企业和用户作用域。

### Q8：系统检测到已有资产后，是自动处理还是交给用户选择？

**A**：必须交给用户判断，系统不能根据匹配结果自动复用、覆盖或新建。界面展示命中资产、匹配原因、关键差异、所有者和权限；精确命中时用户选择前暂停后续 DeepAgent、代码生成和 Graph 编译流程。用户可以复用现有资产、在有权限时覆盖/编辑，或明确要求创建新的独立资产。

### Q9：重复资产是否需要引入资产版本号和版本分支？

**A**：最初决定不提供资产版本号和分支，只保留技术快照。该结论已被 Q37 覆盖：不建设分支树，但 Workflow 项目必须保留线性版本，才能继续编辑和升级。

### Q10：精确匹配和语义相似是否都要弹窗阻断？

**A**：规范化目标、输入、输出、关键约束和内容指纹达到精确匹配时要求用户明确选择后继续；RAG 发现的语义相似资产显示非阻断提醒和差异摘要。两者都向用户提供复用、在有权限时覆盖/编辑和重新创建的选择，区别只在于精确命中会暂停自动推进，语义相似允许忽略。用户明确选择新建后，系统不得继续以重复为由阻止。

### Q11：编辑原资产并重新生成图后，关联 Workflow 如何处理？

**A**：采用 A，再次交给用户确认。新 Graph Preview 完成后，用户可以选择通过 Graph Patch 更新关联 Workflow，或保留旧 Workflow 并创建新的 Workflow；未选择前不改变旧 Workflow。因为关联 Workflow 可能已经被人工修改，更新前必须以资产初始图、Workflow 当前图和新预览图执行三方差异与冲突检测，不能直接覆盖。

### Q12：代码 Agent 是否必须依赖外部 Sandbox Provider？

**A**：不依赖外部 Sandbox Provider，也不使用远程沙箱或 Docker/容器沙箱。虽然当前 DeepAgent 版本自带 `LocalShellBackend`，但它会把任意宿主 shell 暴露给 Agent，因此只保留为开发调试开关。产品首版使用项目内参数化本地受限执行器：每个任务使用独立目录和 `uv/venv`，只开放写代码、安装锁定依赖、静态校验和运行测试等固定工具，并限制环境变量、工作目录、超时、输出和进程生命周期。该方案目标是简单可控和避免依赖污染，不宣称具备恶意代码安全隔离能力。

### Q13：内部能力 RAG 使用什么向量数据库，工具目录如何进入索引？

**A**：复用平台当前配置的向量数据库，不新增物理数据库，但能力 RAG 使用独立系统 Collection，不进入用户 Dataset。每次服务启动都扫描工具目录并 reconcile 到 SQL Tool Catalog 和内部向量索引，内容哈希未变化时不重复 embedding。工具文件是实现来源，SQL 是登记、权限、启停和执行的唯一门禁；仅把工具拖进目录不能直接启用。这个目录未来也作为在线工具网站的安装与分发基础，网站通过受控安装服务写入，不直接连接数据库。

### Q14：新工具写入 SQL 后，何时进入向量检索？

**A**：正常创建或更新工具时立即执行增量同步，不等待服务重启。Tool Catalog Service 在 SQL 提交后写入持久化索引事件或待同步状态，后台任务将工具能力卡片 upsert 到独立向量 Collection；服务启动时再做全量 reconcile，修复失败事件、手工 SQL 变更和陈旧向量。向量命中后仍需回查 SQL 权限与启用状态，不能把向量库当成执行真相。

### Q15：新工具进入 Tool Catalog 后是否需要人工审批？

**A**：不需要审批。工具只来自平台提供、用户自己创建或用户主动安装，安装动作即代表用户信任。技术校验通过后直接登记、启用并同步向量；失败则标记 `invalid`。系统仍保留所有权、可见范围、调用权限和启停控制，但不引入 `pending_review/approved` 状态，也不增加额外审核页面。

### Q16：服务启动和工具创建是否等待向量化完成？

**A**：不等待。系统自带工具在服务启动时先同步 SQL，完成后即可启动；本地用户创建工具时同步写 SQL；远端服务工具必须等连接成功并完成工具清单上传后才写 SQL。所有新增或变化工具的 embedding 都在后台异步执行，不让服务或页面持续转圈。工具上显示不突出的 `pending/indexing/ready/failed` 标识；Spec-to-Graph 不等待全量向量完成，期间仍可使用 SQL 精确查找。

### Q17：工具向量化失败是否影响使用，如何自动恢复？

**A**：不影响工具执行。失败只表示该工具暂时不能被 Spec-to-Graph 语义检索，用户仍可按名称、稳定 Key 或手动选择使用，并看到低干扰失败提醒。本地版使用项目内轻量增量 Worker，只查询到期的 `pending/failed` 工具并重试，不周期性全量扫描，也不新增 Celery Beat 或外部调度服务；启动时额外执行一次补偿扫描。

### Q18：工具的哪些内容参与 Spec-to-Graph 向量化？

**A**：最终收敛为只向量化工具名称和描述，分类也不进入 embedding。描述本身应说明工具能力及必要使用要求，向量检索只负责判断工具是否可能适用，不负责生成真实调用参数。参数 schema、代码、README、凭据和用户数据不进入 embedding；命中工具后再按 Catalog ID 从 SQL 读取参数和调用契约。如果描述质量不足，工具就可能无法被正确发现，不能通过向量化分类或全部参数来掩盖描述问题。

### Q19：生成缺失 Code Node 时只支持 Python，还是同时支持 JavaScript？

**A**：首版只支持 Python，不接入 QuickJS，也不提供 JavaScript/Node.js/npm 运行时。生成代码必须能够安装真实依赖、操作任务目录并执行测试；QuickJS 内部没有包管理器、Shell 和任务文件系统，无法承担这条主链路。Python 依赖统一安装到每个 Code Node 构建任务独立的 `uv/venv`，不能污染 API/Celery 全局环境。未来如确有 JavaScript 需求，单独建设 Node.js 本地运行时，不把它混入当前 MVP。

### Q20：生成 Code Node 及转化后工具的 Python 依赖如何安装和记录版本？

**A**：允许从项目配置的 PyPI/兼容包索引安装任意实现所需依赖，不设置业务包白名单，也不逐个弹窗确认。每个生成 Code Node 必须单独保存 `requirements.lock`，记录实际解析并安装的全部库名和精确版本，包括直接依赖与传递依赖；锁文件必须来自真实安装环境，不能只是模型生成的依赖建议。用户把代码节点转为自定义工具时原样继承该锁文件，并按相同环境重新测试；代码生成、Workflow 执行、工具转换和工具调用均使用同一锁文件。

### Q21：已生成 Code Node 和自定义工具的依赖是否自动升级？

**A**：完全锁死。系统不检查包索引中的新版本，不提示升级，也不允许定时任务或后台 Worker 自动改写 Code Node 或自定义工具的 `requirements.lock`。代码或工具一旦通过测试，就持续使用生成时锁定的依赖集合；只有用户明确要求修改或重新生成时，才重新解析依赖并执行完整测试。包索引出现新版本本身不构成更新理由。

### Q22：Python、uv 和本地安装运行时如何处理版本？

**A**：统一采用“稳定优先、全部固定、更新必验”的规则。每个 Code Node 实现快照除 `requirements.lock` 外还保存精确 `.python-version`，转为自定义工具时原样继承；平台安装清单固定 `uv` 精确版本，环境缓存键同时包含操作系统/架构、Python、`uv` 和依赖锁哈希。正常运行不执行任何自动升级。技术上 `uv` 支持在 Windows、macOS 和 Linux 安装指定 Python 版本，并读取 `.python-version` 固定项目解释器；`uv` 本身也能通过带版本号的安装地址固定。但跨平台下载安装脚本、固定下载产物和校验逻辑延后实现，写入 TODO，不阻塞当前主流程。

### Q23：新生成代码何时成为可复用工具？

**A**：CodeImplementationSubAgent 生成并测试通过的结果只是当前 Workflow 的 Code Node，不自动写入工具目录、`ToolCatalog` 或向量库，也不能被其他 Workflow 直接复用。只有用户判断该代码具有通用价值，并在代码节点上主动点击“转化为工具”后，系统才提取代码、输入输出 schema、`requirements.lock`、`.python-version`、`uv` 版本与测试证据，封装为 `user_created` 用户私有自定义工具。转换测试通过并写入 SQL 后，再由现有异步索引机制把工具名称和描述写入独立能力向量库；后续 Spec-to-Graph 只能以工具身份发现和复用它。

### Q24：Code Node 转化为工具后是否替换当前节点？

**A**：由用户决定，界面提供“只创建工具”和“创建并替换当前节点”。用户选择替换时必须一键完成：系统自动创建引用新自定义工具的 Tool Node，继承原 Code Node 的名称、位置、输入输出映射和全部上下游连线，通过原子 Graph Patch 完成节点类型替换，并重新执行 Graph Validator。用户不需要手工断开、删除和重连节点。若 schema 不兼容、校验失败或存在并发修改，则保留原 Code Node 并说明原因；已成功创建的工具仍然保留，可在修正后重试替换。

### Q25：Code Node 转工具时，名称和描述由谁确定？

**A**：优先使用用户已经为 Code Node 编写的名称和描述。若没有填写、仍是默认节点文案、内容过于泛化，或描述与真实代码、输入输出及测试行为不一致，AI 提供更准确的名称和描述建议，但不能直接替用户决定。转换界面始终允许用户修改，并要求用户明确确认最终名称、描述及“只创建/创建并替换”动作。确认前不得创建工具包、写入 `ToolCatalog`、提交向量任务或应用节点替换。

### Q26：发现相同或相似资产、工具或 Workflow 时由谁决定如何处理？

**A**：统一由用户决定，但不同对象只提供语义合理的动作。系统展示命中依据、关键差异、权限和影响；Solution Asset 可复用、覆盖/编辑本人资产或新建，Workflow 更新走用户确认的 Graph Patch 或新建，Code Node 转工具只提供复用已有工具或新建工具，当前不提供覆盖工具。系统不得自动处理或禁止用户新建。幂等机制只防止重试、重复点击和并发回调造成的意外副本。

### Q27：系统是否主动寻找其他 Workflow 中可以被新工具替换的旧 Code Node？

**A**：当前不做主动扫描、推送或批量重构。用户先把当前 Code Node 转成自定义工具；之后只有当用户进入另一个旧 Workflow，并主动点击该 Code Node 的“转化/重构为工具”时，系统才检查现有工具。规范化代码、输入输出 schema、依赖锁和 Python 运行时指纹全部一致时，可以明确建议复用现有工具并一键替换；只在目标或描述上相似时，仅展示候选与差异，由用户决定复用还是新建。已有 Workflow 不会被后台自动修改。

### Q28：Code Node 需要 ffmpeg、LibreOffice、Pandoc 等宿主机依赖时如何处理？

**A**：首版不自动安装系统依赖。平台只能自动安装隔离环境中的 Python 包，不调用 Homebrew、Winget、Chocolatey、`sudo` 或系统安装器，也不申请管理员权限。检测到系统依赖缺失时暂停当前任务，给用户一份简短的平台对应安装手册；用户自行安装后点击“重新检测并继续”。这是低频兼容场景，当前不建设复杂的 Windows/macOS 自动安装与故障处理系统。

### Q29：单个 Code Node 生成或测试失败时，是否阻止其他部分创建？

**A**：不阻止其他成功部分。系统保存已经通过的节点、连线和配置，把失败 Code Node 连同真实代码尝试、依赖、错误、测试结果和模型记录标记为 `failed`，生成不可运行、不可发布的 `needs_repair` Graph Preview。用户可以只重新生成失败节点，不重新生成整张图；连续多次失败时提示更换更强模型。失败重试次数、提示阈值等细节不再前置讨论，开发时按简单默认值实现并记录到 TODO。

### Q30：当前迭代是否继续同时建设工具发现、向量匹配和代码生成？

**A**：不继续并行建设。当前把事情做纯粹：工具发现、向量数据库关联、工具描述质量、匹配与调用全部作为后续 TODO；本轮专注把代码生成做好。可以参考此前提供的 DeepAgent 代码生成案例和 LangChain 官方 Open SWE / Deep Agents Code 的 coding-agent 框架；如果现有 Workflow/LangGraph 长链限制代码 Agent 的生成、执行和修复能力，可以调整编排。当前目标不是追求任意需求完美生成，而是让常见、规范需求达到约 80% 可用，避免 Spec-to-Graph 因代码不可用而失去后续迭代基础。

### Q31：Workflow/LangGraph 是否继续作为代码生成过程的主控制器？

**A**：不继续。采用“Coding Agent 主闭环 + Workflow 产物层”的混合架构：先让 DeepAgent 在任务工作区中围绕完整需求自主规划、生成真实代码和测试、执行并修复；代码达到验收标准后，再由 Graph Compiler 将已验证实现转化为 Workflow。代码实现是源产物，Workflow 是部署、编排和可视化产物，不能再为了先解决 Workflow 结构而向节点中填充模板代码。这样可以保留 Coding Agent 的自主性，允许跨文件和跨模块调整，并把高成本调试留在普通代码工作区和测试循环中，而不是每次都进入 Workflow 节点级调试。

### Q32：首轮代码是否需要提前设计 Workflow 节点边界和工程结构？

**A**：不需要。先让 Coding Agent 用最短、上下文最简单的方式把完整流程写通；可以是单文件、较长函数或连续过程式代码，不强制设计模式和漂亮分层，只要求基本可读、输入输出明确、错误可见并且能够测试。自动测试通过后，现有服务端为本次任务渲染 HTML 测试页，让用户用真实输入、文件和操作验证功能。用户反馈继续修复原始代码；只有用户明确确认功能没有问题后，才进行代码拆分、职责提取、回归测试和 Workflow 转换。Workflow 节点边界来自已经验证的行为，不在代码生成前预设。

### Q33：HTML 测试页采用通用渲染还是每个任务单独生成？

**A**：最初讨论采用“通用页面优先、复杂任务允许专用生成”的混合方式。该方案已被 Q35 进一步收敛：当前首版只实现固定 schema HTML 测试页，复杂任务专用页面生成进入 TODO。

### Q34：当前代码生成使用哪个模型，后续是否需要按任务能力区分模型？

**A**：最初讨论过先用 Gemma 做代码生成基准，并为模型增加代码、长程 Agent、检索辅助、摘要等能力画像。该方案已被 Q35 的更简单首版决策覆盖，能力画像不再进入当前迭代。

### Q35：首版 HTML 和模型选择是否需要同时建设复杂的动态生成与能力路由？

**A**：都不需要。HTML 首版使用一套固定、可控、基本美观的模板，根据 `Code Contract` schema 做简单字段渲染，展示输入、执行状态、结果、错误和下载产物；大部分任务不需要专用页面，复杂页面自动生成进入 TODO。模型首版也只做简单默认：用户只有一个可用模型时直接使用；存在多个时先选取一个可用模型，不判断代码、长程任务、检索或摘要能力。规格不绑定任何具体模型。模型能力类型、评测、选择建议和精细路由全部进入 TODO，等平台有真实评测依据后再扩展。

### Q36：HTML 测试页是否承担修改代码和维护 Agent 上下文？

**A**：不承担。HTML 只是上下文隔离的运行与结果展示壳：接收输入、运行当前任务代码、展示输出和错误，并提交用户反馈。页面里不编辑代码，也不直接操作 Agent 记忆。每个任务由主 DeepAgent 维护独立工作区和任务记忆文件，保存需求、计划、代码、测试、运行证据、用户反馈和修复历史；用户报告问题后，主 DeepAgent 回到同一工作区修改代码、自动测试，再由固定 HTML 页面重新渲染和运行。有意义的任务上下文随 Workflow 项目长期保留，不传播到其他项目或全局记忆；只清理可重建的运行临时内容。

### Q37：Workflow 转换完成后，代码项目和任务上下文是否可以销毁？

**A**：不可以销毁有意义的项目内容。每个 Workflow 都视为一个可持续编辑的轻量代码项目；用户以后发现不满意时，必须能恢复原始需求、全部对话、计划、代码、中间产物、测试、HTML 验收反馈和 Workflow 映射，继续让主 DeepAgent 修改并生成升级版本。数据库作为主存储，优先复用 `SolutionAsset` 作为项目根、`SolutionAssetVersion` 保存每次确认后的完整线性快照、`SpecToGraphTask` 保存一次编辑会话、`WorkflowGraphVersion` 保存可执行图版本；文件系统只用于物化编辑和运行环境。只清理虚拟环境、缓存、临时副本和进程文件等可重建内容，不建设复杂分支管理，也不使用本地 JSON 作为唯一真相源。

### Q38：同一 Workflow 项目的多次修改和删除如何记录？

**A**：把同一 Workflow 视为一个可无限迭代的版本管理项目。所有需求补充、对话、Agent 修改、测试、HTML 反馈、确认、版本生成和删除动作进入同一条聊天式全局项目时间线；每次用户确认生成结果时创建新的 `SolutionAssetVersion` 和 `WorkflowGraphVersion`，旧版本永不被覆盖或自动删除。用户可以主动删除某个结果版本，但删除前必须提示状态、引用和影响；删除后仍保留该版本曾经存在的审计事件，版本号不回收，项目对话和其他版本不受影响。用户可以继续修改、删除不满意版本并生成更高版本。

</details>
