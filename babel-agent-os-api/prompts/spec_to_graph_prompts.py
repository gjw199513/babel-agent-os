#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Spec-to-Graph prompt and rule library.

The current implementation uses deterministic rules as a low-cost long-chain
compiler. Keep the business-facing prompts and classification contracts here so
the service layer only orchestrates the chain.
"""

from __future__ import annotations

HARD_GATE_FIELDS = ["goal", "input_source", "expected_output", "key_steps"]

WORKFLOW_ICON = "https://cdn.imooc.com/icon.png"

DEFAULT_MODEL_PARAMETERS = {
    "temperature": 0.7,
    "max_tokens": 1024,
}

SECTION_KEYWORDS = {
    "goal": ["目标", "目的", "希望", "解决", "需求"],
    "input_source": ["输入", "来源", "用户提供", "上传", "文档", "数据"],
    "expected_output": ["输出", "产出", "结果", "生成", "报告", "标准"],
    "key_steps": ["步骤", "流程"],
    "constraints": ["约束", "要求", "不能", "必须", "风险", "注意"],
}

FALLBACK_HINTS = {
    "goal": r"(生成|分析|整理|提取|总结|评估|输出|创建|构建)",
    "input_source": r"(文档|文本|文件|链接|数据|表单|输入|用户)",
    "expected_output": r"(生成|输出|报告|结果|表格|摘要|方案|工作流)",
}

UNSTRUCTURED_STEP_HINT = (
    "当用户输入是混沌自然语言而不是结构化模板时，先从句子中的动作意图抽取流程，"
    "例如转换文件、清理噪声、保留图片、输出结果。只有在用户已经用结构化字段写明"
    "目标/输入/输出但没有任何流程动作时，才追问关键步骤。"
)

PREFLIGHT_QUESTION_LABELS = {
    "goal": {
        "label": "目标",
        "question": "你希望这个流程最终解决什么问题？请用一句话描述业务目标。",
        "options": [
            {"label": "生成草稿", "description": "把输入内容加工成可确认的业务草稿。"},
            {"label": "结构化提取", "description": "从文本或文档中提取字段、分类和判断结果。"},
            {"label": "处理流程", "description": "把用户输入转成可执行的处理步骤。"},
        ],
    },
    "input_source": {
        "label": "输入来源",
        "question": "这个流程从什么文本、文档、数据、文件或用户输入开始？",
        "options": [
            {"label": "粘贴文本", "description": "用户粘贴一段业务文本作为起点。"},
            {"label": "上传文档", "description": "用户上传 PDF、Word 或 Markdown 文档。"},
            {"label": "表单数据", "description": "用户提交表单或批量结构化数据。"},
        ],
    },
    "expected_output": {
        "label": "期望输出",
        "question": "你希望最终产出什么结果？成功结果应该包含哪些字段或内容？",
        "options": [
            {"label": "回复草稿", "description": "输出给业务人员确认的文本草稿。"},
            {"label": "结构化 JSON", "description": "输出可继续传递的字段化结果。"},
            {"label": "工作流草稿", "description": "输出可资产化的流程图和节点摘要。"},
        ],
    },
    "key_steps": {
        "label": "关键步骤",
        "question": "这个问题大致可以拆成哪些处理步骤？至少给出两步。",
        "options": [
            {"label": "提取-判断-生成", "description": "先提取输入信息，再判断规则，最后生成结果。"},
            {"label": "文档-检索-生成", "description": "先解析文档，再检索资料，最后生成建议。"},
            {"label": "工具-校验-输出", "description": "先调用外部工具，再校验结果，最后输出。"},
        ],
    },
}

EXECUTION_DETAIL_QUESTION_LABELS = {
    "external_tool_binding": {
        "label": "外部工具绑定",
        "question": "流程中的外部调用要绑定哪个真实工具？请提供 type、provider_id、tool_id 和必要参数映射。",
        "options": [
            {"label": "平台内置工具", "description": "提供 builtin_tool 的 provider_id 和 tool_id。"},
            {"label": "API 工具", "description": "提供 api_tool 的 provider_id、tool_id 和参数映射。"},
            {"label": "MCP 工具", "description": "提供 mcp_tool 的 provider_id、tool_id 和参数映射。"},
        ],
    },
    "dataset_binding": {
        "label": "知识库绑定",
        "question": "知识检索节点要使用哪个真实知识库？请提供一个或多个 dataset_id。",
        "options": [
            {"label": "单知识库", "description": "提供一个 dataset_id。"},
            {"label": "多知识库", "description": "提供多个 dataset_id，并说明检索优先级。"},
            {"label": "改为模型处理", "description": "明确取消知识库检索，改成只基于上游内容处理。"},
        ],
    },
    "heading_mapping": {
        "label": "标题映射",
        "question": "Word 标题样式怎么映射到 Markdown？是否按标题 1-6 对应 # 到 ######，普通段落保持正文？",
        "options": [
            {"label": "标准映射", "description": "标题 1-6 对应 Markdown 一级到六级标题。"},
            {"label": "最多三级", "description": "标题 1-3 保留层级，更深层级转换为普通正文。"},
            {"label": "保留原样式名", "description": "在 Markdown 中额外记录 Word 样式名，便于后续校对。"},
        ],
    },
    "conversion_library": {
        "label": "转换实现",
        "question": "Word 解析和 Markdown 转换使用哪套实现？默认使用已安装的 python-docx 精确解析正文、表格、标题和图片。",
        "options": [
            {"label": "python-docx", "description": "使用已安装依赖，逐项解析并由代码节点渲染 Markdown。"},
            {"label": "pypandoc", "description": "使用已安装的 pypandoc，要求运行环境存在 Pandoc 可执行程序。"},
            {"label": "unstructured", "description": "使用已安装的 unstructured，适合多文档格式统一抽取。"},
        ],
    },
    "image_output_dir": {
        "label": "图片保存位置",
        "question": "Word 中的图片需要保留下来，图片文件应该保存到哪里？Markdown 里应该用相对路径还是公开 URL？",
        "options": [
            {"label": "同目录 images", "description": "保存到输出 Markdown 同级的 images/ 目录，并在 Markdown 中使用相对路径。"},
            {"label": "平台文件存储", "description": "上传到平台文件存储，Markdown 中写入可访问 URL。"},
            {"label": "不单独落盘", "description": "图片不单独输出，只在结果里记录图片占位和原始关系。"},
        ],
    },
    "header_footer_policy": {
        "label": "页眉页脚规则",
        "question": "页眉页脚怎么处理？是删除所有页眉页脚，还是只删除重复页眉页脚、保留正文里相似的内容？",
        "options": [
            {"label": "删除全部", "description": "删除 Word 页眉和页脚区域的全部内容，正文不按文本相似度删除。"},
            {"label": "只删重复项", "description": "删除每页重复出现的页眉页脚文本，正文中相同文字需要保留。"},
            {"label": "人工确认", "description": "先列出疑似页眉页脚内容，等待人工确认后再删除。"},
        ],
    },
    "output_delivery": {
        "label": "输出交付方式",
        "question": "最终 Markdown 怎么交付？直接返回文本、生成 .md 文件，还是同时返回图片清单？",
        "options": [
            {"label": "MD 文件", "description": "生成 .md 文件，并返回文件 URL 或下载地址。"},
            {"label": "文本+图片清单", "description": "返回 Markdown 文本，同时返回保留下来的图片清单。"},
            {"label": "文件包", "description": "生成包含 .md 和 images/ 的文件包。"},
        ],
    },
}

DEEPAGENT_COMPILER_PLAN = {
    "runtime": "deepagents.create_deep_agent",
    "purpose": "把用户混沌需求编译成可执行能力计划，而不是只生成流程图。",
    "current_engine": "deepagent_supervisor_with_constrained_langgraph_subagents",
    "upgrade_path": "middleware_and_additional_durable_checkpointers",
    "stages": [
        "intent_extract",
        "capability_planning",
        "tool_discovery",
        "detail_interview",
        "graph_compile",
        "asset_commit",
    ],
    "rules": [
        "先判断任务需要哪些真实能力，例如文件解析、格式转换、图片资产处理、外部工具调用。",
        "查找平台已有工具；存在工具时生成 tool 节点绑定候选工具。",
        "没有工具但能够确定性实现时，生成完整可执行代码并校验；不能实现时阻断并追问真实绑定。",
        "影响执行结果的参数必须以访谈形式确认，确认前不进入可资产化预览。",
    ],
}

PREFLIGHT_FIELD_RENDER_LABELS = {
    "goal": "目标",
    "input_source": "输入",
    "expected_output": "输出",
    "key_steps": "步骤",
    "heading_mapping": "标题映射",
    "conversion_library": "转换实现",
    "image_output_dir": "图片保存位置",
    "header_footer_policy": "页眉页脚规则",
    "output_delivery": "输出交付方式",
    "external_tool_binding": "外部工具绑定",
    "dataset_binding": "知识库绑定",
}

CONVERSATION_ASSET_SUMMARY = "Spec-to-Graph 访谈记录已作为资产快照保存，用于追溯图的构建过程。"

MEMORY_PROMPT_CONTRACT = {
    "type": "request_conversation_memory",
    "purpose": "保存用户在 Spec-to-Graph 访谈中的回答、待定项和已确认字段。",
    "rules": [
        "只把 status=answered 的回答合并到下一轮预检。",
        "跳过、不知道、待定类回答进入 open_questions，不作为已确认事实。",
        "confirm 时必须把 conversation_memory 写入资产版本 snapshot。",
    ],
}

NODE_CLASSIFICATION_RULES = [
    # "调用大模型/LLM" is an internal model node, not an external tool.  Keep
    # this ahead of the generic ``调用`` tool rule so a natural-language Dify
    # description does not create an empty tool binding.
    ("llm", r"(大模型|语言模型|\bLLM\b|模型节点|调用模型)"),
    # Structured extraction must win over the generic ``code`` rule: a Dify
    # style Parameter Extractor is a first-class model node, not an opaque
    # JSON parsing script.
    ("parameter_extractor", r"(参数提取|提取字段|提取结构化|结构化(?:字段|JSON|对象|数组)|解析.*(?:JSON|对象|数组|字段)|生成\s*JSON|输出\s*JSON|抽取.*(?:字段|章节|列表))"),
    ("variable_assigner", r"(变量赋值|设置变量|初始化(?:变量|状态)|把.+命名为|保存.+(?:字段|结果))"),
    ("question_classifier", r"(意图识别|问题分类|分类器|按(?:意图|类型|类别)分流)"),
    ("ifelse", r"(条件分支|IF/?ELSE|如果.+(?:否则|不满足)|判断是否|条件判断|分流|路由|是否为空.+(?:分支|路径))"),
    ("variable_aggregator", r"(变量聚合|聚合器|汇总(?:多路|分支)|合并(?:分支|结果)|择一(?:输出|结果))"),
    ("template_transform", r"(模板转换|套用模板|模板化|Jinja|格式模板)"),
    ("http_request", r"(HTTP(?:请求|接口|API)|网络请求|调用远程接口)"),
    # Retrieval must win over the generic tool rule: a Dify Knowledge
    # Retrieval node is a first-class graph node even when the description
    # also contains words such as "调用" or "查询".
    ("dataset_retrieval", r"(知识库|资料库|知识检索|召回|向量检索)"),
    ("document_extractor", r"(文档提取|文件解析|PDF|Word|上传文档)"),
    ("code", r"(代码|脚本|计算|转换|转成|改成|清洗|解析|格式化|拆分|去重)"),
    ("tool", r"(工具|调用|API|搜索|发送|采集|爬取)"),
]

NODE_PLACEHOLDER_COPY = {
    "code": {
        "todo": ["补全代码逻辑"],
        "annotation": "代码占位：需要实现 {step}",
    },
    "tool": {
        "todo": ["选择或配置工具"],
        "annotation": "工具占位：需要能够完成“{step}”的工具，可后续从平台工具中筛选。",
    },
    "dataset_retrieval": {
        "todo": ["选择知识库"],
        "annotation": "知识库检索占位：需要选择知识库并配置检索输入，用于 {step}",
    },
    "document_extractor": {
        "todo": ["配置文件输入"],
        "annotation": "文档提取占位：需要配置文件输入，用于 {step}",
    },
    "question_classifier": {
        "todo": [],
        "annotation": "使用意图识别节点将输入分流到不同业务分支。",
    },
    "ifelse": {
        "todo": [],
        "annotation": "使用条件分支节点按已声明条件选择执行路径。",
    },
    "variable_aggregator": {
        "todo": [],
        "annotation": "使用变量聚合器汇总多路分支输出。",
    },
    "template_transform": {
        "todo": [],
        "annotation": "使用模板转换节点把上游结构化结果渲染成稳定文本。",
    },
    "http_request": {
        "todo": [],
        "annotation": "使用 HTTP 请求节点调用已声明的远程接口。",
    },
}

PREFLIGHT_SUCCESS_MESSAGE = "核心信息完整，可以进入细节确认。"
PREFLIGHT_MISSING_MESSAGE = "当前信息还不能稳定生成工作流，请先补充核心缺失项。"
PREVIEW_CHANGE_SUMMARY = "根据通过预检的文本生成初始 Mermaid 图和标准节点摘要。"

LLM_NODE_PROMPT_TEMPLATE = """你正在执行工作流节点：{node_name}
节点职责：{responsibility}
请基于输入变量 input 完成该步骤，并输出清晰、可继续传递给下游节点的结果。

{{{{ input }}}}"""

CODE_NODE_PLACEHOLDER_TEMPLATE = """def main(params):
    # TODO: {annotation}
    # 输入数据在 params 中；请在后续补全具体处理逻辑。
    return {{"output": params.get("input", "")}}
"""

SPEC_TO_GRAPH_LONG_CHAIN_PROMPTS = [
    {
        "stage": "preflight_extract",
        "runtime": "langchain",
        "prompt": (
            "从用户文档中识别 goal、input_source、expected_output、key_steps。"
            "用户输入可能是混沌自然语言，不能要求用户预先写成固定模板；"
            "需要从动作句、约束句和产出句里抽取可执行流程。"
            "四项任一缺失时不要生成图，返回具体缺失字段和追问。"
        ),
    },
    {
        "stage": "interview_loop",
        "runtime": "langchain",
        "prompt": (
            "像 Spec From Doc 一样按缺失字段发起访谈。每一轮只围绕缺口追问，"
            "用户回答后把回答归类为 goal/input_source/expected_output/key_steps，"
            "追加到 supplement_text，并保留完整问答记录。"
        ),
    },
    {
        "stage": "answer_merge",
        "runtime": "langchain",
        "prompt": (
            "把已确认问答合并为结构化补充信息。不要覆盖原始文档；"
            "如果用户回答跳过或待定，保留 open_question，不把它当成已确认事实。"
        ),
    },
    {
        "stage": "spec",
        "prompt": (
            "把通过预检的信息整理为规范化 Spec，保留约束、风险、必须人工确认等条件，"
            "不要自行补造用户没有确认的输出。"
        ),
    },
    {
        "stage": "node_plan",
        "prompt": (
            "把关键步骤拆成 workflow node summaries。能确定的节点直接生成；"
            "代码节点必须包含完整 main(params) 实现，工具和知识库节点必须绑定真实 ID。"
            "无法真实实现的能力必须返回访谈阶段，不能生成 needs_*、TODO 或空绑定。"
        ),
    },
    {
        "stage": "graph_preview",
        "prompt": (
            "基于节点摘要生成 Mermaid 和节点结构摘要。Mermaid 节点文案使用 步骤N：xxx，"
            "避免 Markdown 有序列表前缀。"
        ),
    },
    {
        "stage": "asset_commit",
        "prompt": (
            "用户确认后创建 Workflow 草稿、Solution Asset 和 Graph 初始版本，"
            "并保留 source_text、supplement_text、preflight、conversation 和 node_summaries。"
        ),
    },
]
