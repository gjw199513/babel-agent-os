# Babel Agent OS Spec-to-Graph 控制变量测试

> 被测规格：[`20260709-Spec-to-Graph功能规格-spec.md`](../specs/20260709-Spec-to-Graph功能规格-spec.md)
> 测试对象：`POST /agentos/spec-to-graph/preflight`、`preview`、`confirm` 及其资产写入结果

## 测试目的

验证 Spec-to-Graph 是否真正识别“流程核心”，而不是只把输入文本包装成一张图。

本轮先围绕一个简单业务流程测试：客户工单分流与回复。该流程足够小，但能覆盖目标、输入、输出、步骤、知识库、工具、文档提取、代码占位、人工确认和缺失信息追问。

## 测试范围与前置条件

- 接口链路：`preflight` -> 多轮 `preflight(conversation)` -> `preview` -> `confirm`。
- 核心硬门槛断言字段：`goal`、`input_source`、`expected_output`、`key_steps`。
- 覆盖范围：核心抽取、缺口访谈、能力规划、能力缺失、节点类型、Graph Preview、对话记忆、资产提交和初始 Graph 版本。
- 测试数据以“客户工单分流与回复”为控制变量基线，并用 Word 转 Markdown 场景验证混沌输入与缺失能力。
- 需要准备可登录测试账号、有效 Bearer Token、可读写的测试数据库，以及不会污染生产数据的运行环境。
- `confirm` 会创建 Workflow、Solution Asset 和 Graph Version；测试结束后应按测试账号和名称前缀清理数据。

## 对话与记忆公共断言

- 缺核心字段时必须阻断，不允许直接生成图。
- 每个缺失字段必须返回明确问题、字段名和可选引导项。
- 用户回答后必须进入 `conversation[]`，并带入下一次 preflight。
- `conversation_memory.summary` 应能说明已确认字段和待定项数量。
- 只有 `status=answered` 的回答可以参与自动补齐。
- 用户回答“跳过/不知道/待定/以后再说”时，记录为 `open_question`，不能当成已确认事实。
- confirm 后，`conversation` 和 `conversation_memory` 必须进入资产版本 `snapshot`。

## 基准流程

流程名称：客户工单分流与回复

业务目标：把用户提交的一段客户工单文本转成客服可确认的回复草稿。

最小闭环：

1. 接收客户工单文本。
2. 提取问题、订单号、紧急程度和客户诉求。
3. 检索知识库里的售后政策。
4. 调用订单查询工具核对订单状态。
5. 判断是否需要人工确认。
6. 生成客服回复草稿。
7. 输出结构化结果。

## 测试方法

每个用例只改变一个变量，其他业务背景保持一致。

观察三层结果：

| 层级 | 检查内容 | 关键字段 |
| --- | --- | --- |
| 预检 | 是否识别核心信息，缺失时是否阻断并追问 | `can_generate`、`hard_missing_fields`、`execution_missing_fields`、`questions`、`recognized` |
| 能力规划 | 是否拆出真实执行能力，是否发现工具/代码/Agent 缺口 | `capability_plan`、`required_capabilities`、`available_tools`、`missing_capabilities`、`tool_or_code_spec` |
| 预览 | 是否生成合理图和节点摘要，是否显式展示不可运行缺口 | `mermaid`、`node_summaries`、`node_notes`、`change_summary`、`validation_report` |
| 确认 | 是否创建草稿、资产和初始版本 | `workflow_id`、`asset_id`、`version_id`、`draft_graph`、`asset_snapshot` |

## 用例清单

| 编号 | 变量 | 输入类型 | 预期结论 |
| --- | --- | --- | --- |
| STG-01 | 完整 SOP | `sop` | 可生成完整预览，覆盖 LLM、知识库、工具和人工确认语义 |
| STG-02 | 缺少期望输出 | `sop` | 预检阻断，`missing_fields` 包含 `expected_output` |
| STG-03 | 缺少关键步骤 | `text` | 预检阻断，`missing_fields` 包含 `key_steps` |
| STG-04 | 用补充文本补齐缺项 | `text` + `supplement_text` | 从阻断变为可生成 |
| STG-05 | 工具依赖明确但未给工具配置 | `sop` | 生成 `tool` 占位节点，并标记需要选择或配置工具 |
| STG-06 | 文档输入流程 | `markdown` | 生成 `document_extractor` 占位节点 |
| STG-07 | 数据清洗/格式转换流程 | `sop` | 生成 `code` 占位节点，并标记补全代码逻辑 |
| STG-08 | 确认生成草稿 | `sop` | 创建 Workflow 草稿、Solution Asset 和 Graph 初始版本 |
| STG-09 | 对话补齐缺失输出 | `sop` + `conversation` | 首轮阻断，回答后可生成，并保存问答资产 |
| STG-10 | 待定回答记忆 | `sop` + `conversation` | 待定回答进入 `open_questions`，不参与补齐 |
| STG-11 | 混沌自然语言流程 | `text` | 不要求用户写模板，先抽取核心流程，再追问执行细节 |
| STG-12 | 缺少现成能力 | `text` | 不手写单点工具，生成 `needs_capability`、工具/代码规格和调试计划 |
| STG-13 | Agent 首次失败与二次失败 | 故障注入 | 首次失败自动重试一次；二次失败保存状态并暂停，不回退旧长 Chain |

## 详细用例

### STG-01 完整 SOP

输入：

```text
目标：把用户提交的客户工单生成客服可确认的回复草稿。
输入：用户粘贴的一段客户工单文本，可能包含订单号、问题描述、图片说明和客户诉求。
输出：结构化工单处理结果，包括问题分类、紧急程度、需要核对的信息、客服回复草稿和是否需要人工确认。
要求：不要直接承诺退款；涉及补发、退款、升级投诉时必须人工确认。
步骤：
1. 提取客户问题、订单号、紧急程度和客户诉求。
2. 检索知识库中的售后政策和标准话术。
3. 调用订单查询工具核对订单状态。
4. 判断是否需要人工确认。
5. 生成客服回复草稿。
```

预期：

- `preflight.can_generate=true`
- `recognized.goal/input_source/expected_output` 均非空
- `recognized.key_steps` 至少 5 条
- `preview.can_generate=true`
- `mermaid` 以 `flowchart TD` 开头，节点标题使用 `步骤1：` 这类中文标签，不出现 `1. xxx` 形式的 Mermaid 列表前缀
- `node_summaries` 包含：
  - `start`
  - 至少一个 `llm`
  - 至少一个 `dataset_retrieval`
  - 至少一个 `tool`
  - `end`
- 工具步骤对应节点应包含 `status=needs_tool`，`todo` 包含选择或配置工具的含义
- 约束中应保留“不能直接承诺退款/必须人工确认”一类风险要求

失败判定：

- 可生成但没有知识库或工具节点。
- 工具需求被吞掉，只变成普通 LLM 描述。
- Mermaid 仍出现 `1. xxx` 形式导致渲染风险。

### STG-02 缺少期望输出

输入：

```text
目标：把用户提交的客户工单生成客服处理流程。
输入：用户粘贴的一段客户工单文本。
步骤：
1. 提取客户问题和订单号。
2. 检索知识库中的售后政策。
3. 生成客服回复。
```

预期：

- `preflight.can_generate=false`
- `missing_fields` 包含 `expected_output`
- `questions` 包含期望输出相关追问
- `preview.can_generate=false`
- `preview.node_summaries=[]`

失败判定：

- 缺少输出仍然直接生成草稿。
- 只返回笼统失败消息，没有指出缺 `expected_output`。

### STG-03 缺少关键步骤

输入：

```text
目标：把客户工单整理成客服可处理的信息。
输入：用户粘贴的一段客户工单文本。
输出：问题分类、处理建议和回复草稿。
```

预期：

- `preflight.can_generate=false`
- `missing_fields` 包含 `key_steps`
- `questions` 包含关键步骤追问

失败判定：

- 系统凭空生成多个步骤且没有提示用户确认。

### STG-04 用补充文本补齐缺项

`source_text`：

```text
目标：把客户工单整理成客服可处理的信息。
输入：用户粘贴的一段客户工单文本。
输出：问题分类、处理建议和回复草稿。
```

`supplement_text`：

```text
步骤：
1. 提取客户问题和订单号。
2. 检索知识库中的售后政策。
3. 调用订单查询工具核对订单状态。
4. 生成客服回复草稿。
```

预期：

- `preflight.can_generate=true`
- `recognized.key_steps` 来自补充文本
- `preview.node_summaries` 同时体现知识库检索和工具调用

失败判定：

- `supplement_text` 没有参与预检。
- 补充文本中的步骤没有进入图结构。

### STG-05 工具依赖明确但未给工具配置

输入：

```text
目标：把客户工单转成客服回复草稿。
输入：用户提交的工单文本和订单号。
输出：含订单状态、处理建议和回复草稿的结构化结果。
步骤：
1. 提取订单号和问题类型。
2. 调用订单查询 API 获取订单状态。
3. 调用短信发送工具给客户发送处理进度。
4. 生成客服回复草稿。
```

预期：

- `preview.can_generate=true`
- `node_summaries` 至少包含 2 个 `workflow_node_type=tool` 的节点，分别对应订单查询和短信发送
- 每个工具节点 `status=needs_tool`
- 每个工具节点 `todo` 不为空，且表达“选择或配置工具”
- 未启用能力发现 registry 的兼容性测试中，confirm 后 `draft_graph.nodes[]` 必须保留工具节点，`provider_id/tool_id` 可以为空。
- 启用能力发现 registry 的绑定测试中，订单查询和短信发送节点必须填入实际匹配的 `provider_id/tool_id`。
- 如果本地工具库没有对应工具，应生成明确缺口，例如“缺订单查询工具”“缺短信发送工具”，不能静默改成普通 LLM 节点。

失败判定：

- 工具调用步骤被降级成普通 LLM 节点。
- 工具节点存在但没有任何待补说明。
- 缺工具时系统假装已配置完成。

### STG-06 文档输入流程

输入：

```text
目标：把客户上传的售后说明文档转成客服处理流程。
输入：用户上传的 PDF 或 Word 售后说明文件。
输出：售后政策摘要、适用条件和客服回复建议。
步骤：
1. 提取上传文档中的正文内容。
2. 解析政策条款和适用条件。
3. 检索知识库中的历史处理案例。
4. 生成客服回复建议。
```

预期：

- `preview.can_generate=true`
- `node_summaries` 包含 `workflow_node_type=document_extractor`
- 文档节点 `status=needs_document_extractor`
- 文档节点 `todo` 包含配置文件输入
- 后续检索步骤仍识别为 `dataset_retrieval`

失败判定：

- 上传/PDF/Word 语义没有触发文档提取节点。
- 文档提取和知识库检索被合并成一个泛化 LLM 节点。

### STG-07 数据清洗/格式转换流程

输入：

```text
目标：把客户工单批量整理成统一格式。
输入：一批从表单导出的工单文本。
输出：统一字段的结构化 JSON，包括 order_id、category、priority、summary、reply_draft。
步骤：
1. 提取每条工单的订单号、问题类型和原始描述。
2. 清洗空字段并转换成统一 JSON 格式。
3. 根据问题类型生成回复草稿。
4. 输出结构化 JSON 数组。
```

预期：

- `preview.can_generate=true`
- `node_summaries` 包含 `workflow_node_type=code`
- 代码节点 `status=needs_code`
- 代码节点 `todo` 包含补全代码逻辑
- confirm 后 `draft_graph.nodes[]` 中代码节点包含占位代码

失败判定：

- 清洗、转换、格式化步骤没有被识别为代码占位。
- 代码节点没有任何补全提示。

### STG-08 确认生成草稿

使用 STG-01 的完整 SOP 调用 `confirm`。

预期：

- 返回 `workflow_id`
- 返回 `asset_id`
- 返回 `version_id`
- `version_number=1`
- `draft_graph.nodes` 数量等于 `node_summaries` 数量
- `draft_graph.edges` 能串联开始节点、步骤节点和结束节点
- Solution Asset 的 `generation_source=spec_to_graph`
- Workflow Graph 初始版本来源为 `spec_to_graph`

失败判定：

- 预览成功但 confirm 失败。
- 创建了 Workflow 但没有 Solution Asset。
- 创建了草稿但没有 Graph 初始版本。

### STG-09 对话补齐缺失输出

首轮输入同 STG-02。

首轮预期：

- `preflight.can_generate=false`
- `missing_fields` 包含 `expected_output`
- `questions[]` 中存在 `field=expected_output`
- `questions[]` 必须带可选引导项 `options`
- `conversation_turn.stage=interview_loop`

用户回答：

```json
[
  {
    "stage": "interview_loop",
    "field": "expected_output",
    "label": "期望输出",
    "question": "你希望最终产出什么结果？成功结果应该包含哪些字段或内容？",
    "answer": "输出：结构化工单处理结果，包括问题分类、订单号、客服回复草稿和是否需要人工确认。"
  }
]
```

再次预检/预览预期：

- `preflight.can_generate=true`
- `recognized.expected_output` 来自用户回答
- `preflight.conversation` 保留完整问答
- `preflight.memory.confirmed_fields` 包含 `expected_output`
- `preflight.memory.summary` 说明已确认字段
- `preview.can_generate=true`

confirm 预期：

- Solution Asset Version `snapshot.conversation` 保存问答记录
- Solution Asset Version `snapshot.conversation_memory` 保存记忆摘要、已确认字段和待定项
- Solution Asset `metadata.memory.enabled=true`
- Solution Asset `metadata.compiler_chain` 标记目标编译链路阶段，例如 `requirement_interpreter`、`capability_planner`、`graph_compiler`、`asset_commit`

失败判定：

- 用户回答没有参与下一轮预检。
- 资产里没有保存访谈记录或记忆。
- 系统只在 UI 展示问题，但没有把回答作为结构化上下文传入后端。

### STG-10 待定回答记忆

首轮输入缺少 `expected_output`，用户回答：

```json
[
  {
    "stage": "interview_loop",
    "field": "expected_output",
    "label": "期望输出",
    "question": "你希望最终产出什么结果？成功结果应该包含哪些字段或内容？",
    "answer": "这个先待定"
  }
]
```

预期：

- `conversation[0].status=open_question`
- `memory.open_question_count=1`
- `memory.open_questions[0].field=expected_output`
- `recognized.expected_output` 仍为空
- `preflight.can_generate=false`

失败判定：

- 把“待定”当成有效输出补齐。
- 待定项没有进入记忆，导致用户无法追溯为什么还不能生成。

### STG-11 混沌自然语言流程

输入：

```text
我想做一个，把我的Word文件改成MD文件。同时，因为Word文件有些页眉页脚，
我需要把这些页眉页脚处理掉。MD文件只需要输出我的正式的内容。
如果遇到图片的话，要把这些图片保留下来。
```

预期：

- `preflight.can_generate=false`
- `preflight.hard_missing_fields=[]`
- `preflight.execution_missing_fields` 至少包含：
  - `image_output_dir`
  - `header_footer_policy`
  - `output_delivery`
- `recognized.goal` 能表达“把 Word 文件改成 MD 文件”的目标
- `recognized.input_source` 能识别 `Word文件`
- `recognized.expected_output` 能识别 `MD文件` 或“只输出正式内容”
- `recognized.key_steps` 至少 3 条，覆盖：
  - Word 到 MD 的转换
  - 页眉页脚处理/删除
  - 正文输出或图片保留
- `questions[]` 必须围绕执行细节追问，例如：
  - 图片保存到哪里，是否按原顺序引用到 Markdown
  - 页眉页脚是统一删除，还是按规则识别后删除
  - 输出是返回 Markdown 文本、文件路径，还是打包文件
- `capability_plan.required_capabilities` 至少包含：
  - `parse_word_document`
  - `convert_word_to_markdown`
  - `remove_headers_footers`
  - `preserve_images`
- `capability_plan.can_compile_executable_graph=false`
- `preview.can_generate=false`，但可以返回只读的能力计划预览和待补说明
- 节点摘要不应退化成 1 个大而空的 LLM 节点，也不应假装已经有可运行的 Word 转 Markdown 工具。

失败判定：

- 因为用户没有写“步骤：1/2/3”就判定缺少全部步骤。
- 把输入来源退化成泛化文案，无法看出用户实际提供的是 Word 文件。
- 把“MD 文件只输出正式内容”识别成无关约束，而不是期望输出/处理规则。
- 不追问图片保存、页眉页脚处理和输出交付方式，直接生成最终图。
- 为了通过测试而在系统里硬编码一个 `docx_to_md` 单点工具。

### STG-12 缺少现成能力

输入同 STG-11，但当前工具库没有可直接绑定的 Word 解析、图片提取或 Markdown 转换工具。

预期：

- `preflight.can_generate=false`
- `capability_plan.missing_capabilities` 不为空
- 每个缺失能力必须包含：
  - `name`
  - `reason`
  - `expected_inputs`
  - `expected_outputs`
  - `suggested_runtime`，例如 `builtin_tool`、`mcp_tool`、`sub_workflow`、`code_node`、`deepagent_task`
- `node_summaries` 可以生成 `status=needs_capability` 的候选节点，但不能标记为可运行
- `tool_or_code_spec` 必须说明后续需要由框架生成或绑定什么能力，而不是由开发者为了当前用例手工造工具
- `debug_plan` 必须说明能力补齐后的最小验证样例，例如：
  - 带页眉页脚的 Word 样例
  - 带图片的 Word 样例
  - 只含正文的 Word 样例
- confirm 前必须阻断资产化为“可运行草稿”；允许保存为“能力规划草稿”或“待补能力资产”

失败判定：

- 缺少工具时静默降级成普通 LLM 节点。
- 缺少工具时直接返回成功，并让用户误以为已经能处理 Word 文件。
- 系统没有输出可执行能力规格，导致后续无法由 DeepAgent 或工具开发流程继续补齐。

### STG-13 Agent 首次失败与二次失败

场景 A：让当前 Supervisor 或功能子 Agent 第一次返回不符合 schema 的结果，第二次返回合法结果。

预期：

- 总调用次数为 2。
- 第二次调用输入包含第一次的结构化校验错误或执行错误。
- 第二次成功后从当前阶段继续，不重复已经完成的前置阶段。
- 状态中保留第一次失败记录和最终成功结果。

场景 B：连续两次返回不符合 schema 的结果或连续两次抛出执行错误。

预期：

- 总调用次数为 2，不进行第三次自动调用。
- 会话状态为 `paused`。
- 保存 `execution_plan`、当前阶段、已完成阶段、最后错误和重试次数。
- 不调用旧 LangChain 长 Chain，不进入用户确认或资产提交。
- 用户可以基于已保存状态发起重试或切换模型。

## 2026-07-10 自动化执行结果

执行命令：

```bash
.venv/bin/python -m pytest \
  test/internal/core/test_spec_to_graph_implementations.py \
  test/internal/core/test_spec_to_graph_supervisor.py \
  test/api/test_spec_to_graph_api.py \
  test/api/test_frontend_contract_api.py -q
```

结果：`24 passed`；覆盖持久化任务、中断续跑、真实代码、工具自动绑定、对话改图、二次确认和前端路由契约。

已覆盖：

- 真实构建 DeepAgent 图，并由脚本化工具调用依次路由 5 个 `CompiledSubAgent`。
- DeepAgent 显式计划和固定阶段顺序。
- 第一次失败自动重试，且从首个未完成阶段继续，不重复已完成阶段。
- 连续两次失败后返回 `paused`，保留错误、重试次数和执行计划。
- Graph Validator 输出结构化规则报告。
- confirm 重新执行服务端校验，拒绝客户端伪造的“校验通过”报告。
- Mermaid 中文标签、节点摘要、Workflow 草稿、Solution Asset、初始 Graph Version 和资产 snapshot 回归。
- 生成任务跨 HTTP 请求保留原始输入、五阶段进度和最终 Preview。
- Supervisor 从已完成阶段检查点续跑，不重复调用 RequirementSubAgent。
- confirm 使用 `preview_task_id` 读取服务端持久化预览。
- 核心缺口汇总为一个自然语言段落；执行细节问题不超过 5 个，未回答时不进入 Graph Preview。
- Word 转 Markdown 节点包含可执行 `python-docx` 代码，不含 TODO、`pass`、伪代码或占位标记。
- Graph Validator 校验最终将被资产化的同一份 `draft_graph`，拒绝空工具、空知识库和未实现代码。
- 图旁对话可把指定步骤改成并行，自动加入可执行汇合代码节点；修订和重新校验结果写回持久任务。
- confirm 缺少 `graph_confirmed=true` 时被后端拒绝。

## 手工请求模板

预检：

```bash
curl -X POST http://127.0.0.1:52301/agentos/spec-to-graph/preflight \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"source_text":"目标：...","input_type":"sop"}'
```

可恢复预览任务：

```bash
curl -X POST http://127.0.0.1:52301/agentos/spec-to-graph/preview-tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"source_text":"目标：...","input_type":"sop"}'
```

刷新/恢复查询：

```bash
curl http://127.0.0.1:52301/agentos/spec-to-graph/preview-tasks/$TASK_ID \
  -H "Authorization: Bearer $TOKEN"
```

中断续跑：

```bash
curl -X POST http://127.0.0.1:52301/agentos/spec-to-graph/preview-tasks/$TASK_ID/resume \
  -H "Authorization: Bearer $TOKEN"
```

对话改图：

```bash
curl -X POST http://127.0.0.1:52301/agentos/spec-to-graph/preview-tasks/$TASK_ID/revise \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"instruction":"第2步和第3步并行"}'
```

确认：

```bash
curl -X POST http://127.0.0.1:52301/agentos/spec-to-graph/confirm \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"客户工单分流与回复测试","source_text":"目标：...","input_type":"sop","preview_task_id":"'$TASK_ID'","graph_confirmed":true}'
```

说明：confirm 优先传已完成任务的 `preview_task_id`；兼容接口仍可传 preview 真实返回值，不要手写空对象。

## 统一通过标准

一次测试通过需要同时满足：

- 预检能准确区分可生成和不可生成。
- 缺核心字段时，阻断原因落在具体字段上，而不是泛化失败。
- 缺核心字段时，必须把全部缺口总结成一段话，并允许用户用一次自由描述补充。
- 用户回答必须作为 conversation 和记忆进入下一轮预检。
- 硬门槛已完整时对话补充入口仍然可见。
- 跳过/待定回答不能被当成已确认信息。
- 补充文本能参与核心识别。
- 预览图能覆盖输入、步骤、输出三段。
- 节点摘要中的 `workflow_node_type` 能反映真实执行类型：`llm`、`dataset_retrieval`、`tool`、`document_extractor`、`code`。
- 执行细节问题最多 5 个，只问影响流程结构和真实实现的内容；未回答前不生成图。
- Graph Preview 中不能出现 `needs_*`、TODO、`pass`、伪代码、空工具 ID 或空知识库 ID。
- 代码节点必须通过语法和 `main(params)` 契约校验，工具/知识库节点必须有真实绑定信息。
- Mermaid 可读、可渲染，节点标题不使用 Markdown 有序列表前缀。
- confirm 后能产生 Workflow 草稿、Solution Asset 和初始 Graph 版本。
- confirm 后能在资产版本 snapshot 中追溯原文、补充文本、访谈记录、记忆、预检结果和图结构。
- 执行中页面必须展示当前子 Agent 阶段、已完成阶段和总进度，不能只显示转圈。
- 页面刷新后必须通过 URL `task_id` 恢复执行中状态或最终 Preview。
- 服务中断导致任务超过租约时间无更新时，必须可从最后完成阶段续跑。
- 用户可以在图旁通过对话修改并行/串行关系，修改后重新生成 Mermaid 和同一份可资产化 `draft_graph`。
- 资产化前必须二次确认；刷新后仍能看到图修订、执行结果和确认前状态。

## 缺陷记录模板

| 用例 | 实际结果 | 期望结果 | 严重级别 | 处理建议 |
| --- | --- | --- | --- | --- |
| STG- |  |  | P0/P1/P2 |  |

严重级别建议：

- P0：核心门槛错误，缺关键信息仍生成，或 confirm 无法创建草稿。
- P1：节点类型识别错误，例如工具/知识库/文档/代码被吞成普通 LLM。
- P2：摘要、提示、Mermaid 标签等可读性问题，不阻断主链路。
