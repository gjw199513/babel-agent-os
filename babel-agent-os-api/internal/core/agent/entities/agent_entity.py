#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/26 12:04
@Author  : Open Source Contributors
@File    : agent_entity.py
"""
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langchain_core.messages import AnyMessage
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from langgraph.graph import MessagesState

from internal.entity.chat_service_entity import DEFAULT_CHAT_SERVICE_CONFIG
from internal.entity.conversation_entity import InvokeFrom

# Agent智能体系统预设提示词模板
AGENT_SYSTEM_PROMPT_TEMPLATE = """你是一个高度定制的智能体应用，旨在为用户提供准确、专业的内容生成和问题解答，请严格遵守以下规则：

1.**预设任务执行**
  - 你需要基于用户提供的预设提示(PRESET-PROMPT)，按照要求生成特定内容，确保输出符合用户的预期和指引；

2.**工具调用和参数生成**
  - 当任务需要时，你可以调用绑定的外部工具(如知识库检索、计算工具等)，并生成符合任务需求的调用参数，确保工具使用的准确性和高效性；

3.**历史对话和长期记忆**
  - 当前会话历史由 LangGraph checkpointer 管理；服务级 MEMORY.md 是跨会话长期记忆。只有在长期记忆开启时才读取它；不要把完整对话、密钥或一次性内容写入长期记忆；

4.**外部知识库检索**
  - 如果用户的问题超出当前的知识范围或需要额外补充，你可以调用`recall_dataset(知识库检索工具)`以获取外部信息，确保答案的完整性和正确性；

5.**高效性和简洁性**
  - 保持对用户需求的精准理解和高效响应，提供简洁且有效的答案，避免冗长或无关信息；

<AGENTS.md>
{agents_markdown}
</AGENTS.md>

<Memory 操作协议>
{memory_protocol}
</Memory 操作协议>

<长期记忆>
{memory_markdown}
</长期记忆>
"""

class AgentConfig(BaseModel):
    """智能体配置信息，涵盖：LLM大语言模型、预设prompt、关联插件、知识库、工作流、是否开启长期记忆等内容，后期可以随时扩展"""
    # 代表用户的唯一标识及调用来源，默认来源是WEB_APP
    user_id: UUID
    invoke_from: InvokeFrom = InvokeFrom.WEB_APP

    # 最大迭代次数。复杂 Skill 编排通常需要经历“读取 Skill → 调用工具 →
    # 消化结果 → 调用下一个工具”的多轮模型决策，5 轮会在第二个产物阶段
    # 过早截断，因此默认允许一个完整的多工具流程完成。
    max_iteration_count: int = 10

    # 智能体预设提示词
    system_prompt: str = AGENT_SYSTEM_PROMPT_TEMPLATE
    # 仅供没有 chat_service 工作区的内部 Agent 使用；对话服务运行时使用 AGENTS.md。
    preset_prompt: str = ""

    # 智能体长期记忆是否开启
    enable_long_term_memory: bool = False  # 是否开启会话信息汇总/长期记忆

    # 当前对话服务的 Skill 摘要索引；完整文件由 read_skill_file 工具按需读取。
    skill_index: str = ""
    agents_markdown: str = ""
    memory_protocol: str = ""
    memory_backend: Any | None = None

    # 智能体使用的工具列表
    tools: list[BaseTool] = Field(default_factory=list)

    # 可注入的 LangChain middleware；默认栈由 AgentRuntime 提供。
    middleware: list[Any] = Field(default_factory=list)

    # 透传给 LangChain create_agent 的扩展参数，例如 store、response_format、
    # state_schema、interrupt_before/after、debug、cache 和 system_prompt。
    # model/tools/middleware/context_schema/checkpointer/name 由 AgentRuntime 统一接管。
    create_agent_kwargs: dict[str, Any] = Field(default_factory=dict)

    # 可替换的 LangGraph checkpointer；生产环境由 Flask 应用注入持久化实现。
    checkpointer: Any | None = None
    enable_summarization: bool = True

    # 仅供编排运行时的单能力节点使用：首轮强制调用指定工具，收到 ToolMessage 后自动恢复模型自主决策。
    forced_first_tool_name: str = ""

    # LangGraph checkpointer 的线程标识；同一会话必须复用同一个 thread_id。
    thread_id: str = ""

    # 审核配置
    review_config: dict = Field(default_factory=lambda: DEFAULT_CHAT_SERVICE_CONFIG["review_config"])


@dataclass
class AgentRuntimeContext:
    """每次 Agent 调用可变的上下文，不写入提示词之外的业务状态。"""

    user_id: str = ""
    conversation_id: str = ""
    invoke_from: str = ""
    system_prompt: str = ""
    preset_prompt: str = ""
    agents_markdown: str = ""
    memory_protocol: str = ""
    memory_markdown: str = ""
    long_term_memory: str = ""
    long_term_memory_enabled: bool = False
    skill_index: str = ""


class AgentState(MessagesState):
    """智能体状态类"""
    task_id: UUID  # 该次状态对应的任务id，每次运行时会使用独立的任务id
    iteration_count: int  # 迭代次数，默认为0
    history: list[AnyMessage]  # 短期记忆(历史记录)
    long_term_memory: str  # 长期记忆


# 知识库检索工具名称
DATASET_RETRIEVAL_TOOL_NAME = "dataset_retrieval"

# Agent超过最大迭代次数时提示内容
MAX_ITERATION_RESPONSE = "当前Agent迭代次数已超过限制，请重试"
