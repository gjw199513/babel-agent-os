# AgentOS Spec-to-Graph 后续实现待办

> 2026-07-17 核查：`[x]` DeepAgent 依赖、任务恢复、基础子 Agent、Graph Validator 与 SOP 主链；`[~]` `CodeFirstProject` 有固定工作区/测试/HTML 反馈，但不等同通用受限 Coding Agent；`[ ]` 项目版本、能力目录、向量检索、三级权限和评测路由保留。详见 [核查归档](20260717-To-do与代码核查归档.md)。

> 状态：当前迭代切换为代码生成优先；先完成 DeepAgent coding harness、真实代码构建/测试/修复闭环和 80% 可用性评测，工具发现、向量匹配与调用整体延后
> 主规格：[`20260709-Spec-to-Graph功能规格-spec.md`](../specs/20260709-Spec-to-Graph功能规格-spec.md)
> 测试文档：[`20260709-Spec-to-Graph控制变量测试.md`](../tests/20260709-Spec-to-Graph控制变量测试.md)

本文档是 Spec-to-Graph 唯一主 TODO，只记录未完成事项。已确认的产品和架构决策维护在主 Spec，测试步骤和断言维护在 `docs/tests/`。

## 当前迭代优先级覆盖（2026-07-12）

- 当前唯一 P0 是代码生成与用户验收闭环：`Code Contract -> 最短可运行代码 -> 自动测试与修复 -> 服务端 HTML 测试页 -> 用户真实试用与反馈 -> 用户确认 -> 重构拆分 -> 回归测试 -> Workflow DSL -> 最小端到端运行`。
- 当前不做 Tool Catalog、工具向量索引、能力 RAG、工具描述治理、工具匹配、MCP/API/内置工具绑定、已有 Workflow/Agent 能力复用和 Code Node 转工具；本文后续已有相关条目全部保留，但优先级视为 P2，不进入当前验收范围。
- 代码 Agent 仍可使用少量参数化本地执行工具，例如 `read_code`、`write_code`、`install_locked_dependencies`、`run_validation`、`run_tests`；这些是 coding harness 的执行接口，不属于延后的产品侧业务工具调用。
- 当前实现不能再以固定代码模板、只做 AST 校验或只记录 `deepagents.create_deep_agent` trace 作为“代码生成完成”的证据；必须保存真实文件、diff、依赖锁、测试输出、修复记录和最终运行结果。

## P0：Coding Agent 主闭环

- [ ] 参考仓库内 `docs/original/代码/hierarchical-software-delivery/` 的真实工作区、文件 diff、静态检查、功能测试、质量门和返工闭环，提取通用代码构建协议，不复制其固定 FastAPI 留言板业务模板。
- [ ] 参考 LangChain 官方 Deep Agents Code 的长任务 harness，以及 Open SWE 的“DeepAgent + 小而精的工具集 + 工作区/沙箱 + middleware + 测试后修复”结构，设计本地单用户版 `CodeImplementationSubAgent`。
- [ ] 明确首轮 `Code Contract` schema：目标、输入/输出 schema、允许的依赖、正常样例、异常样例、验收断言和文件产物；不提前写入 Workflow 节点边界。
- [ ] 为每次代码构建创建独立任务工作区，保存源码、测试、依赖声明、锁文件、运行日志、diff、实现快照和失败历史。
- [ ] 为每个任务工作区生成 `requirement.md`、`plan.md`、`AGENTS.md` 和 `feedback.md`，让主 DeepAgent 通过文件恢复任务上下文；任务之间默认隔离，完成后保留全部有意义的项目内容，只删除可重建的虚拟环境、缓存、临时副本和进程文件。
- [ ] 实现受限代码工具：`list_files/read_code/write_code/install_locked_dependencies/run_validation/run_tests/read_test_result`；禁止读取 `.env`、数据库、凭据、上传目录和其他任务工作区。
- [ ] 让 DeepAgent 围绕真实工具结果执行多轮 `plan -> implement -> validate -> test -> repair`，而不是把五个 `CompiledSubAgent` 各执行一次 Python callback 就视为完成。
- [ ] 首轮允许单文件、长函数和过程式实现，不以设计模式、模块数量或 Workflow 节点映射作为验收条件；只守住正确性、基本可读性、错误可见和可测试性。
- [ ] 自动测试通过后，由现有服务端创建任务级 HTML 测试页，支持真实参数输入、文件上传、结果展示、产物下载和错误反馈，并记录用户每轮测试证据。
- [ ] HTML 测试页使用固定、可控、基本美观的服务端模板，根据 `Code Contract` schema 渲染字段；首版不让 Coding Agent 生成任务专用前端。
- [ ] HTML 页面只调用任务运行与反馈接口，不读取 Agent 记忆、不写代码；服务端把每轮输入、输出、错误和自然语言反馈追加到任务记录，再唤起主 DeepAgent 修复。
- [ ] 用户确认功能可用后再执行代码重构与职责拆分；必须用原验收样例做回归测试，证明重构前后行为一致。
- [ ] 重构和回归测试通过后再生成 Workflow Code Node 和 Graph Candidate；代码 Agent 首轮内部文件组织、测试文件和修复循环不强制映射为 Workflow 节点。
- [ ] 让 Graph Validator 执行至少一个正常样例和一个异常样例的 Workflow Runtime 端到端验证，并比对 Code Contract 输出。
- [ ] 建立首批 80% 可用性评测集，覆盖文本清洗、结构化抽取、JSON/CSV 转换、DOCX/PDF 内容处理、文件产出、列表批处理和确定性业务规则。
- [ ] 评测至少记录首次生成通过率、最多两轮修复后通过率、契约符合率、运行成功率和人工可接受率；不能只统计任务状态 `completed`。
- [ ] 当前不绑定任何具体模型名称；只有一个可用聊天模型时直接使用，存在多个时先选取一个可用模型，不按名称猜测能力、不做能力画像路由。

## P0：Workflow 项目持久化与继续编辑

- [ ] 将 `SolutionAsset` 明确为 Workflow 项目根，一对一关联当前 Workflow，并以 `current_version_id` 指向最新确认的项目版本。
- [ ] 使用 `SolutionAssetVersion.snapshot` 保存完整项目版本：原始需求、补充对话、Code Contract、计划、代码文件、中间产物索引、测试证据、HTML 反馈、重构 diff、依赖锁和 Graph 映射；数据库必须能独立恢复项目，不能只保存工作区路径。
- [ ] 扩展 `SpecToGraphTask`，增加 `asset_id`、`workflow_id`、`base_version_id` 和 `task_mode=create/edit`，支持从已有项目版本创建继续编辑会话。
- [ ] 实现“继续编辑 / AI 修改”入口：恢复当前项目版本到独立工作区，主 DeepAgent 读取原上下文和新增要求，重新进入代码生成、自动测试、HTML 验收、重构和 Graph 转换链路。
- [ ] 用户确认有效更新时同时写入新的线性 `SolutionAssetVersion` 和 `WorkflowGraphVersion`，通过关联字段实现项目版本、源代码和可执行 Graph 的双向溯源；旧版本不得覆盖或删除。
- [ ] 新增轻量 `WorkflowProjectEvent` 追加式事件表，按 `asset_id` 记录跨编辑会话的用户对话、Agent 摘要、代码修改、测试、HTML 反馈、确认、版本创建、版本删除和恢复事件，形成类似聊天记录的项目全局时间线。
- [ ] 每次确认生成结果都递增项目版本号并创建新快照；旧版本默认永久保留，系统、DeepAgent 和清理任务都不得自动删除，用户可无限次继续修改和生成后续版本。
- [ ] 为 `SolutionAssetVersion` 和 `WorkflowGraphVersion` 增加简单删除状态与审计信息，或建立统一版本删除记录；版本删除后版本号不回收，项目时间线保留版本 ID、原版本号、操作者、时间和原因。
- [ ] 实现版本删除确认：展示当前/发布状态、关联代码、引用方和影响；当前生效或存在硬引用时强提醒，无法安全解绑时阻止删除。
- [ ] 项目页提供全局时间线与结果版本列表：时间线展示过程，版本列表负责打开、测试、继续编辑、回退和删除，两者不混成同一套版本实体。
- [ ] 不建设分支树、自动合并和复杂制品仓库；多数代码不超过约 2000 行，首版优先使用现有 JSONB 快照保持实现简单。
- [ ] 清理任务时只删除 `venv`、包缓存、`__pycache__`、临时上传副本、预览缓存和进程临时文件；需求、对话、代码、中间产物、测试、反馈和版本映射永久保留，除非用户明确删除整个项目。

## P2：模型能力画像、评测与路由

- [ ] 先建设统一模型评测集，记录代码、长程 Agent、检索辅助、摘要等任务的成功率、质量、延迟、上下文能力和成本，形成可解释的选择依据。
- [ ] 在有评测依据后，为现有 `UserRuntimeConfig` 增加产品化的聊天模型能力画像；候选角色为 `coding`、`long_horizon_agent`、`retrieval_helper`、`summarization`，并允许一个模型配置多个角色。
- [ ] 保持 `config_type` 与能力角色分层：`chat_model/embedding/pdf/ocr` 表示服务形态，能力角色表示聊天模型适合承担的任务，不复用同一个字段表达两类含义。
- [ ] 为 Spec-to-Graph 各阶段声明所需能力角色，并建立“用户显式绑定 -> 角色候选 -> 当前默认模型 -> 明确报错”的可审计选择链；具体优先级在后续访谈确认。
- [ ] 前端运行配置页不能继续只靠原始 `extra` JSON 让用户手写能力；需要提供可读的多选角色、说明和当前绑定状态。
- [ ] 模型路由结果写入代码构建与测试记录，后续可以按同一评测集比较不同模型，而不改变任务主链和验收标准。
- [ ] 为固定 schema 测试页无法覆盖的少数复杂交互设计任务专用 HTML 自动生成、隔离、预览和安全边界；不进入当前 P0。

## P0：DeepAgent Supervisor 主链路

- [x] 在 `pyproject.toml` 中引入并锁定兼容当前 LangChain/LangGraph 版本的 `deepagents` 依赖。
- [x] 将 DeepAgent Supervisor 作为 Spec-to-Graph 主入口，建立“理解目标 -> 生成计划 -> 调用功能子 Agent -> 汇总结果 -> 重规划/补问/推进”的 ReAct 主循环。
- [x] 通过 `SpecToGraphTask` 持久化 `execution_plan`、当前步骤、已完成步骤、阻断原因、重试状态和阶段恢复点，支持跨请求查询与续跑。
- [x] 保留现有 `preflight -> preview -> confirm` API 兼容层，避免前端和已有资产契约一次性断裂。
- [ ] 将现有三段 `RunnableLambda`、规则式抽取和 `DEEPAGENT_COMPILER_PLAN` 逐步替换为真实 Supervisor 与功能子 Agent 调用。
- [x] 实现首版统一失败包装：第一次失败携带校验反馈自动重试一次，第二次失败保存状态并返回 `paused`，不静默回退旧长 Chain。
- [x] 确保 DeepAgent 不能调用用户确认或资产提交动作，不能绕过 Graph Validator。

## P0：五个受限功能子 Agent

- [x] 实现 `RequirementSubAgent`：承接需求理解、核心字段抽取、缺口识别和核心追问。
- [x] 实现 `CapabilitySubAgent`：承接能力规划与完整代码实现生成；Word、通用文档抽取和 JSON 清洗已有真实模板，统一 registry 匹配仍在下方待办。
- [x] 实现 `ExecutionDetailSubAgent`：根据能力计划动态生成最多 5 个执行细节问题，执行参数缺口阻断 Graph Preview。
- [x] 实现 `GraphCompilerSubAgent`：输出结构化 Graph Candidate、节点摘要、边、真实实现、`draft_graph` 和资产引用，再由结构化图派生 Mermaid。
- [x] 实现独立 `GraphValidatorSubAgent`：校验硬门槛、能力覆盖、输入输出闭合、缺口显式化、资产完整性和静默假完成。
- [ ] 为每个子 Agent 定义名称、业务职责、调用条件、结构化输入输出、工具白名单、迭代上限、超时、token 预算和标准错误状态。
- [x] 使用 LangGraph 编译子图和 DeepAgent `CompiledSubAgent` 实现受限分支，并将 Deep Agents 自动通用分支覆盖为拒绝执行分支。

## P0：能力发现与缺失能力

- [ ] 建立与用户业务知识库隔离的内部能力目录，首版以 Solution Asset 快照做重复检测，并覆盖内置/API/MCP/自定义工具、已发布 Workflow 调用外壳和平台 Agent/AI 应用能力；普通 Code Node 不建立能力索引。
- [ ] 复用当前 `BABEL_AGENT_OS_VECTOR_PROVIDER` 与向量数据库实例，为能力目录建立独立系统 Collection 和检索接口；不得复用用户 Dataset Collection 或伪造 `dataset_id`。
- [ ] 为 Solution Asset 当前工作快照生成规范化需求指纹和紧凑检索卡片；不得用当前可变 Workflow Graph 作为重复需求的语义来源。
- [ ] 为候选能力定义统一检索卡片、内容指纹、权限域、输入输出 schema、运行时、版本、健康状态、副作用、质量证据和绑定理由。
- [ ] 工具向量 `page_content` 只包含名称和描述；分类、Catalog ID、来源、Key、作用域、状态和哈希只作为 metadata/filter，不把参数 schema、代码、README、凭据或用户数据写入 embedding 正文。
- [ ] 向量召回 Catalog ID 后回查 SQL 参数 schema、权限、健康状态和入口，再执行确定性绑定校验；不得直接使用向量文本构造 Tool Node 参数。
- [ ] 实现低 Token 检索漏斗：精确指纹/元数据过滤 -> 内部 RAG 混合召回 -> 确定性兼容校验 -> 歧义候选模型裁决。
- [ ] 实现复用、覆盖/编辑、重新创建三类用户决策及前端解释，不允许只凭精确指纹或向量相似度自动处理。
- [ ] 幂等键只收敛同一次确认请求的重试、重复点击和并发回调；用户查看提示后明确选择重新创建时，使用新的操作 ID 创建独立对象，不能被内容唯一约束误拦截。
- [x] 找不到现成能力但能确定性实现时生成完整代码、依赖声明和 `debug_plan`；单个实现失败时保留成功部分并生成显式 `failed` 节点与 `needs_repair` 预览，不伪装成可运行。
- [ ] 实现 `CodeImplementationSubAgent` 受限分支和 Code Node 实现快照，保存当前 Workflow 的完整代码、依赖锁、包哈希、权限声明、测试证据和构建日志；不得自动注册为工具或共享代码能力。
- [ ] 扩展 Workflow `CodeNodeData`、Graph Candidate 和 Solution Asset snapshot，保存实现快照引用、`requirements.lock`、`.python-version`、`uv` 版本、平台标识和测试证据；不能继续只保存一段宿主进程 `exec` 的代码文本。
- [ ] 不引入远程 Sandbox Provider、Docker 或额外沙箱服务；实现项目内本地受限代码执行器，并禁止修改 API/Celery 全局 Python 环境。
- [ ] 为每个代码构建任务建立独立运行目录，并按 Python 版本与依赖锁哈希创建/复用 `uv`/`venv` 环境。
- [ ] 每个生成 Code Node 的实现快照必须包含独立 `requirements.lock`，完整锁定直接依赖与传递依赖的 `package==exact.version`；未锁版本、锁文件与实际环境不一致或缺少锁文件时不得进入 Graph Preview。
- [ ] 每个生成 Code Node 的实现快照保存精确 `.python-version`；新增平台运行时版本清单，固定 `uv` 精确版本，禁止 `latest`、浮动版本、`uv self update` 和 `uv python upgrade` 进入正常运行路径。
- [ ] 允许从项目配置的 PyPI/兼容包索引安装所需依赖，不增加业务白名单或逐包确认；默认拒绝未配置 Git URL、本地路径和其他任意来源。
- [ ] 自动安装范围严格限制为任务 `uv/venv` 内的 Python 包；禁止 Agent/API 调用 `sudo`、Homebrew、MacPorts、Winget、Chocolatey、MSI/PKG 或其他宿主机安装命令。
- [ ] 为系统可执行依赖增加声明与探测；缺少 `ffmpeg`、LibreOffice、Pandoc 等程序时保存 `waiting_for_system_dependency` 状态、所需程序和检测结果，不进入 Graph Preview。
- [ ] 缺失系统依赖时生成简短平台安装手册，前端提供“重新检测并继续”；用户自行安装成功后从任务检查点恢复，不实现自动提权和跨平台故障修复。
- [ ] 保存 `requirements.lock` 哈希、解析来源和安装日志；只有 Python 运行时与锁哈希完全一致时才复用 `uv/venv`，代码、锁文件或运行时变化后强制重建并重跑测试。
- [ ] 环境缓存键加入操作系统、CPU 架构、Python 实现与精确版本、`uv` 精确版本和 `requirements.lock` 哈希，禁止跨平台或版本不一致时复用测试证据。
- [ ] 禁止依赖版本检查、升级提醒和后台自动升级；任何任务不得自动改写 Code Node 或已注册自定义工具的 `requirements.lock`，只有用户明确修改/重新生成时才允许重新解析并测试。
- [ ] 只向 `CodeImplementationSubAgent` 暴露参数化 `write_code/install_locked_dependencies/run_validation/run_tests` 工具，不把任意 `LocalShellBackend.execute` 暴露给 Web/API 用户输入路径。
- [ ] 本地执行子进程采用最小环境变量、固定 cwd、超时、输出上限、进程组终止和依赖允许/拒绝策略；增加 `.env`、数据库、凭据和跨任务目录不可读测试。
- [ ] 在产品和代码中明确本地受限执行器不是安全沙箱，仅支持本地单用户受信输入；远程/多用户安全隔离作为未来独立议题，不阻塞当前实现。
- [ ] 实现平台公共、企业/租户受控、用户私有三级 namespace；当前本地版先实现用户私有域，并预留 `scope_type/scope_id/owner_id/visibility/editable_by/invocable_by`。
- [ ] 区分底层私有 Solution Asset 与可发布只读 Workflow/能力外壳；普通调用者不得获得原始输入、访谈、Spec、代码、Graph Candidate 和构建记录。
- [ ] 实现已有资产命中接口与 Human-in-the-Loop 前端交互：展示资产名称、匹配原因、关键相同点、关键差异、权限和关联 Workflow，并提供复用现有资产、覆盖/编辑本人资产、创建新的独立资产和取消。
- [ ] 规范化目标、输入、输出、关键约束和内容指纹精确匹配时要求用户明确选择；纯向量语义相似显示非阻断提醒与同样的可选动作，允许忽略或新建。
- [ ] 记录用户忽略、复用、覆盖/编辑和重新创建的选择，为后续调整相似度阈值提供数据，但当前不自动学习或改变门禁。
- [ ] 复制资产时创建全新 Asset ID，不生成资产版本号、父版本或分支关系；可复用正式工具引用，但不得把其他 Workflow 的普通 Code Node 抽取为共享能力，也不得自动复制出新的 Workflow 版本树。
- [ ] 精确命中时，用户完成资产选择前暂停代码生成、Graph Compiler 和资产提交；后端校验显式 `asset_match_decision=reuse|overwrite|create_new`，并在用户选择 `create_new` 后允许继续创建。
- [ ] 处理工具、MCP、Workflow 或 Agent 能力存在但无权限、已停用、schema 不兼容和运行失败的情况。

## P0：Code Node 转自定义工具

- [ ] 在 Workflow Code Node 操作区增加“转化为工具”按钮；只有用户主动点击才能启动转换，Spec-to-Graph、DeepAgent 和后台任务不得自动提升代码。
- [ ] 转换读取完整代码、输入输出 schema、`requirements.lock`、`.python-version`、`uv` 版本、操作系统/架构、权限声明和测试证据；缺少任一运行硬门槛时阻止转换。
- [ ] 将代码节点封装为受管自定义工具包，原样继承已经验证的依赖与运行时版本；转换过程中不得升级、放宽或重新选择依赖版本。
- [ ] 优先使用用户为 Code Node 编写的名称和描述；检测空值、默认节点文案、泛化描述及与代码/schema/测试行为明显不一致的内容，AI 只生成可编辑修改建议，不静默覆盖。
- [ ] 仅在用户主动点击当前 Code Node 的“转化/重构为工具”时检查已有工具；不后台扫描其他 Workflow，不主动推送或批量替换旧代码节点。
- [ ] 使用规范化代码、输入输出 schema、`requirements.lock` 和 Python 运行时联合指纹判断可靠一致；任一不同都不能标记为相同，只能结合用户确认的名称和描述召回语义相似候选并展示差异。
- [ ] 实现精简转换确认框：名称和描述可编辑，同时只读展示输入输出 schema、依赖锁和运行时摘要；工具处理只提供复用现有工具或新建，节点处理另选保留 Code Node 或一键替换。
- [ ] 后端增加不可绕过的工具元数据确认字段/确认令牌；未确认、内容为空或仍为默认占位时，拒绝创建工具包、`ToolCatalog`、索引任务和节点替换。
- [ ] 用户确认的名称与描述进入向量正文；分类、Provider/Tool Key、输入 schema、代码入口、依赖和版本只进入工具包与 SQL/index metadata。
- [ ] 复用分支不创建工具包、Catalog 或向量任务，只校验现有工具 schema 并允许一键替换当前 Code Node。
- [ ] 新建分支在独立环境中从锁文件重建并运行工具契约测试；失败时不创建 `ToolCatalog`，保留原 Code Node 及其可运行状态。
- [ ] 新建以 `user_created` 来源和用户私有作用域创建 SQL `ToolCatalog`，通过现有技术校验后直接启用，不增加人工审批状态；Code Node 转换当前不承担覆盖/更新已有工具的职责。
- [ ] SQL 提交成功后持久化 `pending` 索引状态，由 `ToolVectorSyncWorker` 异步把名称和描述写入独立能力 Collection；不阻塞转换完成，也不写入用户 Dataset。
- [ ] 向量化失败不禁用自定义工具；保留精确名称/稳定 Key/手动选择调用，展示低干扰失败状态并进入现有增量重试。
- [ ] Capability Discovery 只能发现转换成功并已登记的自定义工具，不能检索原 Code Node、代码文本、构建日志或依赖内容。
- [ ] 转换 API 以一次用户确认操作 ID 保证幂等，防止重复点击产生意外副本；同一 Code Node 再次转换时先返回已有/相似工具，但用户明确选择新建后允许创建新的独立工具。
- [ ] 转换交互提供“只创建工具”和“创建并替换当前节点”；用户选择替换时调用单次原子 Graph Patch，不要求手工删除节点或重连。
- [ ] 一键替换自动继承节点名称、画布坐标、输入变量映射、输出引用、入边和出边，并将实现改为引用新自定义工具的 Tool Node。
- [ ] 替换前校验 Code Node 与 Tool Node 输入输出 schema 兼容并重新运行 Graph Validator；不兼容、校验失败或 Workflow 版本冲突时保留原节点并返回结构化差异。
- [ ] 工具复用/新建和 Graph Patch 分成可恢复的两个阶段：工具操作成功但节点替换失败时不回滚工具操作，允许用户修正后幂等重试替换。
- [ ] 替换成功后写入新的 Workflow Graph 版本和 `source_code_node_id -> custom_tool_id -> replacement_graph_version_id` 来源记录，支持回退和审计。

## P0：工具目录数据库化与启动同步

- [ ] 新增统一 SQL `ToolCatalog`/等价模型，保存来源类型、稳定 Provider/Tool Key、名称、描述、分类、输入 schema、代码/对象引用、内容哈希、状态、作用域、所有者、可见与调用权限。
- [ ] 内置工具继续以 `providers.yaml -> positions.yaml -> tool.yaml/Python` 为实现来源；API Tool、MCP Tool 继续保留现有执行表，统一 Catalog 只建立引用和发现控制面。
- [ ] 实现幂等启动 reconcile：扫描 Tool Manifest、SQL upsert、变化检测、独立能力 Collection upsert、缺失工具停用和 bootstrap 状态记录。
- [ ] 服务启动只阻塞系统自带工具的 Manifest/SQL reconcile；变化项 embedding 全部进入后台任务，不因向量模型慢或不可用阻塞 HTTP 服务。
- [ ] 本地用户创建工具时同步写 SQL 并排队向量；远端服务工具只在连接成功、工具清单上传/拉取完成后批量写 SQL 并排队向量。
- [ ] Code Node 转换得到的自定义工具复用本地用户创建工具的 SQL 登记与异步向量链路，不另建代码能力 Collection。
- [ ] 实现 Tool Catalog 创建、更新、启用、停用和删除后的增量索引事件；SQL 提交成功后无需等待重启即可 upsert/delete 独立能力 Collection。
- [ ] 使用持久化 `index_status/index_hash/index_error` 或 outbox 等价机制承接 SQL 与向量库之间的一致性，不能只依赖进程内回调。
- [ ] 启动 reconcile 修复丢失事件、手工 SQL 变更、向量缺失和 payload 哈希不一致；同步任务必须幂等并支持重试。
- [ ] Capability Discovery 从向量结果取得 Catalog ID 后回查 SQL 当前权限、启用和健康状态，防止陈旧向量绕过门禁。
- [ ] Tool Catalog 与前端模型增加 `pending/indexing/ready/failed` 轻量索引状态；工具列表/详情/选择器使用低干扰标签或 Tooltip，不使用全屏 Loading。
- [ ] Spec-to-Graph 不等待全量向量完成；对已登记但未 ready 的工具保留 SQL 精确名称/稳定 Key 查找，并明确语义检索暂不可用。
- [ ] Tool Catalog 增加 `retry_count/next_retry_at/last_index_error/last_indexed_at`，失败不禁用工具，只更新语义索引状态。
- [ ] 实现本地轻量 `ToolVectorSyncWorker`：启动补偿一次，运行期间只批量查询到期 `pending/failed` 记录；不引入 Celery Beat、APScheduler 或外部调度服务。
- [ ] 本地 Worker 使用数据库租约/锁防止重载器或多进程重复执行；索引任务以 Catalog ID 和内容哈希幂等。
- [ ] 抽象 `ToolIndexSyncScheduler`，本地实现使用轻量 Worker；企业模式未来可复用 Celery，但不阻塞当前实现。
- [ ] 前端失败状态提供简短错误和手动“立即重试”；文案明确“工具仍可使用，仅暂时不能被 Spec-to-Graph 语义发现”。
- [ ] 内容哈希未变化时跳过 embedding；新增、变更、停用和失败工具分别计数，单项失败可观测且不伪装全量成功。
- [ ] 修改 Builtin Tool 列表、Workflow Tool Node、DeepAgent/Capability Discovery 与实际执行解析：先查 SQL 状态和权限，再加载代码；目录中存在但未登记/未启用的工具不可见、不可调用。
- [ ] 不实现人工审批流：平台内置、用户创建和用户主动安装的工具在技术校验通过后直接启用；任意未进入受管清单或安装记录的目录直接忽略。
- [ ] Tool Catalog 状态收敛为 `enabled/disabled/missing/invalid` 与独立索引状态，来源记录为 `platform_builtin/user_created/marketplace_installed`；技术校验失败不得伪装成待审批。
- [ ] 工具创建/安装校验名称和描述非空；描述不足时提示会影响 Spec-to-Graph 发现，不通过索引分类或全部参数进行补偿。
- [ ] 将当前 Workflow Python CodeNode 从 API 进程内 `exec` 迁移到项目内本地受限执行器；生成阶段和实际运行阶段使用同一语言/依赖契约。
- [x] 首版生成代码语言收敛为 Python，不升级 DeepAgent 或增加 `langchain-quickjs`；QuickJS 不能安装任务依赖，不进入当前 Spec-to-Graph 主链路。
- [ ] JavaScript/Node.js/npm 工具运行时延后独立立项；只有出现明确业务需求时，再定义 Code Node `language`、依赖锁、进程限制、序列化和权限契约。
- [ ] 为工具同步增加精确回归：直接拖入目录不能调用、只插向量不能调用、禁用后不能调用、删除文件后标记 missing、哈希不变不重复 embedding。

## P0：Graph 校验与草稿分级

- [x] 定义 `validation_report` schema，至少包含规则编号、严重级别、关联节点、失败原因、修复建议和是否阻断资产化。
- [x] 阻止缺核心字段仍进入 Graph Preview。
- [x] 阻止工具、代码、文档解析、外部 API 等能力被吞成普通 LLM 节点。
- [x] 阻止缺失能力被标记为 `ready` 或“可运行”。
- [x] 阻止复杂任务退化成单个大而空的 LLM 节点。
- [x] 校验所有节点输入输出和上下游数据闭合。
- [x] Graph Validator 支持 `runnable/needs_repair` 两级结果：可修复的局部 Code Node 失败允许保存预览任务结果，但禁止确认成可运行 Workflow。
- [x] `needs_repair` 保存失败节点真实代码尝试、锁定依赖、错误、测试结果、模型、重试次数和受影响下游，不创建独立“缺失能力资产”。

## P0：状态、记忆与资产化

- [x] 建立首版任务状态 schema，让 Supervisor、五个功能子 Agent、任务接口和前端进度页共享阶段字段契约。
- [x] 将回答、待定项、已确认字段、问题原因和摘要写入可恢复的会话状态。
- [x] 首版继续使用任务状态与内部技术 snapshot 保存对话记忆；现有表结构即使暂时使用 Solution Asset Version，也不向用户暴露资产版本号，后续容量或查询需求出现时再调整存储。
- [x] 扩展资产快照，保存 `execution_plan`、子 Agent 调用轨迹、需求状态、能力计划、能力发现、缺失能力规格、Graph Candidate 和验证报告。
- [x] 现有 `confirm_preview` 已能写入 Workflow 草稿、Solution Asset、技术快照和 Workflow Graph 初始版本；P0 继续在此基础上把技术快照升级为可恢复、可继续编辑的线性项目版本。
- [x] 可运行资产提交只发生在用户确认且 Graph Validator 全部通过后；`needs_repair` 只保存持久化预览任务和技术快照，不创建 Workflow 或 Solution Asset。

## P0：前端步骤页

- [x] 将现有入口整理为“输入 -> 预检/追问 -> 可恢复图生成 -> Graph Preview -> 确认资产化”的首版步骤页。
- [x] 展示 DeepAgent 当前步骤、已完成步骤、阻断原因和正在调用的功能子 Agent。
- [x] 保留始终可见的对话补充入口，硬门槛完整时不再隐藏对话区。
- [x] 通过 URL `task_id` 恢复执行进度和最终 Preview，识别中断任务并从阶段检查点续跑。
- [x] 展示已理解内容、单段核心缺失摘要、最多 5 个执行问题、能力实现和任务进度。
- [x] Graph Preview 同时展示 Mermaid、节点摘要、真实实现状态和验证结果。
- [ ] Graph Preview 对失败 Code Node 显示 `failed` 状态、简短错误、重新生成入口和切换模型入口；成功节点保持不变，不让用户重新跑整张图。
- [x] 后端定点重新生成接口只更新目标 Code Node 实现快照并重新校验，保留 draft graph 节点 ID、位置和连线；保留失败历史，连续两次失败返回切换模型建议标志。
- [ ] 前端消费失败节点重生成接口和 `suggest_model_switch`，提供重新生成与切换模型操作。
- [x] 节点摘要首版采用 Mermaid + 旁注列表；图旁保留对话修订区。
- [x] 支持并行/串行对话式改图，修改结构化 Graph Candidate、插入真实汇合节点、重新编译 Mermaid/draft_graph 并显示持久化变更摘要。
- [x] 资产化前显示二次确认，后端要求 `graph_confirmed=true`。
- [ ] 资产化后的结构变化统一进入 Graph Patch 和 Graph 版本管理流程。

## P0：测试与回归

- [x] 将 `docs/tests/20260709-Spec-to-Graph控制变量测试.md` 当前主流程控制变量用例映射为自动化 API 测试；真实能力 registry 用例随 registry 实现补齐。
- [x] 增加 DeepAgent 显式计划、五个功能子 Agent 路由、不可绕过门禁和子 Agent 结构化输出测试。
- [ ] 增加真实能力命中、无权限能力、能力 schema 不兼容和缺失能力测试。
- [x] 增加局部代码失败测试：成功节点仍保存、失败节点不标记 ready、`needs_repair` 不可确认、只重生成目标节点、draft graph 标识与连线不变、错误与重试记录可恢复。
- [ ] 补前端交互与连续两次失败显示切换模型提示的端到端测试。
- [ ] 增加 Code Node 转自定义工具测试：只有用户主动操作才检查、不后台扫描、联合指纹完全一致、代码/schema/锁/运行时任一不同只算相似、优先沿用用户描述、默认/泛化/不准确描述建议、用户编辑确认、伪造未确认请求阻断、复用/新建两分支、明确新建不被去重误拦截、锁文件继承、隔离重测、SQL 登记、确认后的名称/描述向量化、向量失败仍可调用、原 Code Node 不被能力检索、重复点击幂等、只创建不替换、一键替换保留连线/映射、校验失败不破坏原图和 Graph 版本回退。
- [ ] 增加系统依赖缺失测试：不执行宿主机安装命令、任务进入等待状态、安装手册可读、未安装时重检仍等待、用户安装后可从检查点继续。
- [x] 增加 Graph Validator 独立失败报告、客户端伪造通过报告和假完成阻断测试。
- [ ] 继续增加真实 Celery 进程被杀后的集成测试；待定回答、一次重试、二次暂停、模型失败、阶段恢复、跨请求结果读取、图修订、二次确认和 snapshot 回放已覆盖。
- [x] 保留 Mermaid 中文标签、节点摘要、Workflow 草稿、Solution Asset 和初始 Graph 版本的现有回归测试。

## P1：仍需访谈确认的实现决策

- [x] 内部能力目录采用平台公共、企业/租户受控、用户私有三级隔离；当前本地版先做用户私有，未来能力外壳可授权调用但底层研发资产继续隔离。
- [x] 重复资产不引入用户可见版本号：编辑原资产直接回到旧资产继续修改；需要独立方案时复制为新的 Asset ID，不保留父版本或分支。
- [x] 打开并编辑原资产后，重新生成 Graph Preview，但不自动影响关联 Workflow；用户再次确认时选择通过 Graph Patch 更新关联 Workflow或创建新 Workflow。
- [ ] 更新关联 Workflow 前实现三方差异：资产初始 `base_graph`、Workflow 当前 `current_graph`、新预览 `proposed_graph`；检测人工修改与生成修改的节点/连线冲突。
- [ ] Graph Patch 无冲突时展示更新摘要并等待确认；有冲突时阻止自动应用，提供逐项保留、采用或人工合并入口。
- [x] `CodeImplementationSubAgent` 首版使用项目内参数化本地受限执行器；不直接向产品路径暴露 DeepAgent `LocalShellBackend` 任意 shell。
- [x] Python 依赖允许从项目配置的包索引自动安装；每个 Code Node 独立保存完整精确版本的 `requirements.lock`，转为自定义工具时原样继承，不使用全局环境或浮动版本。
- [x] Code Node 和自定义工具依赖完全锁死，不检查、不提示、不自动升级；新依赖集合只能由用户明确修改或重新生成触发。
- [x] Python、`uv`、代码/工具依赖和解析结果统一采用固定版本；系统目标是稳定运行而不是追新，任何更新必须由用户明确发起并重新校验。
- [x] 新生成代码默认只属于当前 Workflow；用户主动执行“转化为工具”并通过测试后，才成为 `user_created` 自定义工具并进入 SQL 与独立向量索引。
- [x] 转换后由用户决定是否替换当前 Code Node；选择替换时由系统一键迁移位置、输入输出映射和上下游连线，不要求用户手工改图。
- [x] 转换名称和描述优先采用用户已填写内容；缺失、默认、泛化或不准确时 AI 只提建议，用户可编辑并必须明确确认后才能创建或替换。
- [x] 发现相同或相似对象时统一告知用户并展示差异，由用户选择该对象类型支持的动作；资产可复用/编辑/新建，Code Node 转工具只复用/新建，Workflow 更新走 Graph Patch，不自动决策。
- [x] 当前不主动扫描或推送其他 Workflow 的 Code Node 重构；只有用户在具体节点上主动发起转换时才检查已有工具并建议复用。
- [x] 首版只自动安装 Python 依赖；宿主机系统依赖缺失时暂停并提供用户安装手册，不调用系统包管理器或管理员命令。
- [x] 内部能力 RAG 复用当前向量数据库 Provider，使用独立系统 Collection；每次服务启动 reconcile，未变化内容不重复 embedding。
- [ ] 超过迭代、时间或 token 预算后的状态保存与用户提示。
- [x] 单个代码实现失败只进入当前持久化预览任务和技术快照，不创建 Workflow、Solution Asset、独立能力资产或待办池。
- [x] Graph Validator 的可修复局部失败保存为 `needs_repair` 预览任务结果；成功部分保留，确认、运行和发布继续阻断。

## P2：主流程跑通后的 DeepAgent 控制增强

- [ ] 将当前“功能子 Agent 阶段边界检查点”升级为生产级 LangGraph 持久化 checkpointer，支持子图节点内更细粒度恢复和回放。

- [ ] 评估 `ModelRetryMiddleware`、`ToolRetryMiddleware` 与模型客户端 `max_retries` 的分层职责，避免业务级一次重试和网络级重试重复放大。
- [ ] 评估 `ModelCallLimitMiddleware`、`ToolCallLimitMiddleware` 或自定义 middleware，对 Supervisor 和各功能子 Agent 分别设置调用预算。
- [ ] 对高风险工具评估 `HumanInTheLoopMiddleware` / `interrupt_on`；用户确认和资产提交仍由产品硬门禁控制。
- [ ] 评估 Summarization middleware 和 DeepAgent 自动上下文压缩，确定长访谈触发阈值与保留消息范围。
- [ ] 评估 LangGraph checkpointer 与持久化 StoreBackend，用于暂停、恢复和跨请求状态保存。
- [ ] 评估 middleware 的 `before_agent`、`before_model`、`after_model`、`after_agent`、`wrap_model_call` 和 `wrap_tool_call` 钩子，用于校验、审计、用量和错误归一化。
- [ ] `ModelFallbackMiddleware` 默认不启用；只有后续明确模型切换规则后才允许配置备选模型。

## P2：本地跨平台安装与稳定运行时

- [ ] 生成 Windows PowerShell 与 macOS/Linux Shell 安装脚本，使用固定版本 URL 安装 `uv`，不得下载 `latest`；脚本记录安装版本、下载来源和校验结果。
- [ ] 安装脚本读取平台运行时版本清单，通过 `uv python install <精确版本>` 安装受管 Python，并写入/校验 `.python-version`。
- [ ] 固定并校验 Windows/macOS/Linux 各架构对应的 Python 分发产物；记录操作系统、架构、Python 实现、精确版本、构建标识和校验和。
- [ ] 安装完成后执行 `uv` 版本、Python 版本、工具锁文件同步和最小运行测试；任何不一致都停止启动并给出可操作错误，不自动升级修复。
- [ ] 明确离线安装包、下载缓存、代理/镜像和安装脚本签名策略；这些属于独立交付能力，不阻塞当前 Spec-to-Graph 主流程。

## P1：体验与能力增强

- [ ] 增加“运行任务澄清”能力：对自然语言任务描述与上传材料识别目标、输入、最终交付形式和验收要求，发现关键缺失或歧义时通过对话追问并形成可编辑的结构化任务表单。该能力为 Workflow / 多 Agent 等执行入口提供已确认任务，不直接触发执行，也不让下游 Agent 以猜测补全用户目标。
- [ ] 定义完整 Skill 包的代码、引用文档、资产、脚本、权限、副作用和缺失资源模型；Skill 仍不得承担主流程固定化。
- [ ] 增加候选工具的排序解释、人工选择和重新绑定能力。
- [ ] 完善节点注释、紧凑徽标、悬浮提示和节点详情字段的展示规则。
- [ ] 支持基于节点上下文重新生成或重新绑定单个代码、工具、知识库或文档处理节点。
- [ ] 定义已生成节点重新实现后如何更新资产快照和 Graph 版本。
- [ ] 增加废弃 Spec-to-Graph 尝试的保留和清理策略；跨 Workflow、Agent、多 Agent 与业务目标的总资产归档转入独立 TODO。
- [ ] 增加评测节点和发布门禁；跨成果档案与已发布 Workflow 的整理关系转入独立资产归档 TODO。

## 完成条件

- [ ] 主 Spec 中所有 P0 已确认行为都有后端实现或明确的系统门禁。
- [ ] 测试文档中的 P0 用例形成自动化测试并通过。
- [ ] 前端能展示计划、追问、能力规划、Graph Preview、验证报告和资产化结果。
- [ ] 缺失能力、失败状态和待定回答不会被静默当作成功。
- [ ] `docs/specs/`、`docs/todos/`、`docs/tests/` 不再存在重复或互相冲突的 Spec-to-Graph 结论。
