#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""LangChain v1 ``create_agent`` adapter for the AgentOS event protocol."""

import json
import logging
import re
import time
import uuid
from typing import Any, cast

from langchain.agents import create_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    ModelCallLimitMiddleware,
    ModelRequest,
    ModelResponse,
    SummarizationMiddleware,
    ToolCallRequest,
)
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    AnyMessage,
    SystemMessage,
    ToolMessage,
    messages_to_dict,
)
from langgraph.graph.state import CompiledStateGraph

from internal.core.agent.entities.agent_entity import (
    AGENT_SYSTEM_PROMPT_TEMPLATE,
    DATASET_RETRIEVAL_TOOL_NAME,
    MAX_ITERATION_RESPONSE,
    AgentState,
    AgentRuntimeContext,
)
from internal.core.agent.entities.queue_entity import AgentThought, QueueEvent
from internal.core.app.monitoring import AgentSeekChatMessageUsageAdapter
from internal.extension.agent_checkpointer_extension import get_checkpointer
from .base_agent import BaseAgent

class _ForceFirstToolMiddleware(AgentMiddleware):
    """首轮强制单工具调用，之后恢复为模型自主选择。"""

    def __init__(self, tool_name: str):
        self.tool_name = tool_name

    @property
    def name(self) -> str:
        return "force_first_tool"

    def wrap_model_call(
            self,
            request: ModelRequest,
            handler: Any,
    ) -> ModelResponse:
        has_tool_result = any(isinstance(message, ToolMessage) for message in request.messages)
        if not has_tool_result:
            request = request.override(tool_choice=self.tool_name)
        return handler(request)


class _ToolErrorMiddleware(AgentMiddleware):
    """把单个工具异常转换成 ToolMessage，让 Agent 有机会自我修正。"""

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> ToolMessage:
        try:
            return handler(request)
        except Exception as exc:
            tool_call = request.tool_call or {}
            return ToolMessage(
                content=f"工具执行出错: {exc}",
                tool_call_id=str(tool_call.get("id") or ""),
                name=str(tool_call.get("name") or ""),
                status="error",
            )


class _ContextPromptMiddleware(AgentMiddleware):
    """把可编辑业务上下文转换成 create_agent 的动态系统提示词。"""

    @property
    def name(self) -> str:
        return "agent_context_prompt"

    def wrap_model_call(self, request: ModelRequest, handler: Any) -> ModelResponse:
        context = request.runtime.context
        if not isinstance(context, AgentRuntimeContext):
            return handler(request)
        prompt_template = context.system_prompt or AGENT_SYSTEM_PROMPT_TEMPLATE
        agents_markdown = context.agents_markdown or context.preset_prompt
        memory_protocol = context.memory_protocol or (
            "当用户明确要求记住、忘记或修正信息时，必须调用可用的 Memory 工具；"
            "只保存稳定偏好、决策、可复用结论和纠错经验。"
        )
        prompt = prompt_template.format(
            preset_prompt=context.preset_prompt,
            agents_markdown=agents_markdown,
            memory_protocol=memory_protocol,
            long_term_memory=context.long_term_memory if context.long_term_memory_enabled else "",
            memory_markdown=context.memory_markdown if context.long_term_memory_enabled else "",
        )
        if context.skill_index:
            prompt = f"{prompt}\n\n{context.skill_index}"
        return handler(request.override(system_message=SystemMessage(content=prompt)))


class AgentRuntime(BaseAgent):
    """Babel 的 Agent 运行时适配层，内部使用 LangChain v1 ``create_agent``。

    该类承接事件协议、流式输出、审核、统计、记忆和持久化等产品能力，
    不重新实现 Agent 的推理循环。
    """

    def _build_middleware(self) -> list[Any]:
        """返回可扩展 middleware 栈；子类可覆盖此方法追加业务能力。"""
        # LangChain 内置 middleware 使用各自的 StateT/ContextT 泛型；这里
        # 通过运行时统一拼装，避免把产品侧可扩展 middleware 锁死在单一类型上。
        middleware: list[Any] = [
            _ContextPromptMiddleware(),
            ModelCallLimitMiddleware(
                run_limit=max(1, self.agent_config.max_iteration_count),
                exit_behavior="end",
            ),
            _ToolErrorMiddleware(),
        ]
        if self.agent_config.enable_summarization and self.agent_config.thread_id:
            middleware.append(
                SummarizationMiddleware(
                    model=cast(Any, self.llm),
                    trigger=("messages", 40),
                    keep=("messages", 20),
                    # The adapter also supports lightweight test/custom
                    # BaseChatModel implementations without ``_llm_type``.
                    token_counter=lambda messages: sum(
                        max(1, len(str(getattr(message, "content", message))) // 4)
                        for message in messages
                    ),
                )
            )
        forced_tool_name = str(self.agent_config.forced_first_tool_name or "").strip()
        if forced_tool_name:
            middleware.append(_ForceFirstToolMiddleware(forced_tool_name))
        middleware.extend(self.agent_config.middleware)
        return middleware

    def _build_agent(self) -> CompiledStateGraph:
        middleware = self._build_middleware()
        checkpointer = self.agent_config.checkpointer or get_checkpointer()
        if checkpointer is None:
            raise RuntimeError(
                "未配置 Agent checkpointer。请在 Flask 应用中初始化 SQLite/PostgreSQL/Redis "
                "checkpointer，或通过 AgentConfig.checkpointer 显式注入。"
            )

        # 保留 create_agent 的扩展面；运行时关键依赖由适配层统一注入，
        # 其余参数可直接透传给 LangChain，避免 AgentRuntime 变成第二套 Agent API。
        agent_kwargs = dict(self.agent_config.create_agent_kwargs)
        agent_kwargs.update({
            "model": cast(Any, self.llm),
            "tools": self.agent_config.tools,
            "middleware": middleware,
            "context_schema": AgentRuntimeContext,
            "checkpointer": checkpointer,
        })
        agent_kwargs.setdefault("name", self.name or "agent_runtime")

        return cast(
            CompiledStateGraph,
            create_agent(**cast(Any, agent_kwargs)),
        )

    def _run_agent(self, input: AgentState) -> None:
        task_id = input["task_id"]
        try:
            messages = self._prepare_messages(input)
            if messages is None:
                return
            self._stream_create_agent(
                task_id,
                messages,
                long_term_memory=str(input.get("long_term_memory") or ""),
            )
        except Exception as exc:
            logging.exception("create_agent 执行失败")
            self.agent_queue_manager.publish_error(task_id, f"Agent执行失败: {str(exc)}")

    def _prepare_messages(self, state: AgentState) -> list[AnyMessage] | None:
        task_id = state["task_id"]
        user_message = state["messages"][-1]
        query = _message_content_to_text(user_message.content)
        review_config = self.agent_config.review_config
        if review_config["enable"] and review_config["inputs_config"]["enable"]:
            if any(keyword in query for keyword in review_config["keywords"]):
                response = review_config["inputs_config"]["preset_response"]
                event_id = uuid.uuid4()
                self.agent_queue_manager.publish(task_id, AgentThought(
                    id=event_id,
                    task_id=task_id,
                    event=QueueEvent.AGENT_MESSAGE,
                    thought=response,
                    answer=response,
                    latency=0,
                ))
                self.agent_queue_manager.publish(task_id, AgentThought(
                    id=uuid.uuid4(),
                    task_id=task_id,
                    event=QueueEvent.AGENT_END,
                ))
                return None

        long_term_memory = state.get("long_term_memory", "")
        if self.agent_config.enable_long_term_memory:
            self.agent_queue_manager.publish(task_id, AgentThought(
                id=uuid.uuid4(),
                task_id=task_id,
                event=QueueEvent.LONG_TERM_MEMORY_RECALL,
                observation=long_term_memory,
            ))

        # 短期历史由 create_agent + checkpointer 管理；长期记忆由 context middleware 注入。
        return [user_message]

    def _stream_create_agent(
            self,
            task_id: uuid.UUID,
            messages: list[AnyMessage],
            *,
            long_term_memory: str = "",
    ) -> None:
        conversation_messages = list(messages)
        pending_tools: dict[str, tuple[dict[str, Any], float]] = {}
        final_published = False
        streamed_message_id: uuid.UUID | None = None

        for chunk in cast(Any, self._agent).stream(
                {"messages": messages},
                config={"configurable": {"thread_id": self.agent_config.thread_id or str(task_id)}},
                context=AgentRuntimeContext(
                    user_id=str(self.agent_config.user_id),
                    conversation_id=self.agent_config.thread_id,
                    invoke_from=str(self.agent_config.invoke_from),
                    system_prompt=self.agent_config.system_prompt,
                    preset_prompt=self.agent_config.preset_prompt,
                    agents_markdown=self.agent_config.agents_markdown,
                    memory_protocol=self.agent_config.memory_protocol,
                    long_term_memory=long_term_memory,
                    long_term_memory_enabled=self.agent_config.enable_long_term_memory,
                    memory_markdown=long_term_memory,
                    skill_index=self.agent_config.skill_index,
                ),
                stream_mode=["messages", "updates"],
                version="v2",
        ):
            if self.agent_queue_manager.is_stopped(task_id):
                return
            if not isinstance(chunk, dict):
                continue
            event_type = chunk.get("type")
            payload = chunk.get("data")
            if event_type == "messages":
                streamed_message_id = self._publish_message_chunk(
                    task_id,
                    payload,
                    streamed_message_id,
                )
                continue

            if event_type != "updates" or not isinstance(payload, dict):
                continue

            model_update = payload.get("model")
            if isinstance(model_update, dict):
                for message in model_update.get("messages", []):
                    if not isinstance(message, AIMessage):
                        continue
                    model_input_messages = list(conversation_messages)
                    conversation_messages.append(message)
                    if message.tool_calls:
                        self._publish_tool_calls(
                            task_id,
                            message,
                            model_input_messages,
                            pending_tools,
                        )
                        streamed_message_id = None
                    else:
                        self._publish_final_message(
                            task_id,
                            message,
                            model_input_messages,
                            event_id=streamed_message_id,
                            content_override="" if streamed_message_id else None,
                        )
                        final_published = True
                        streamed_message_id = None

            tool_update = payload.get("tools")
            if isinstance(tool_update, dict):
                for message in tool_update.get("messages", []):
                    if not isinstance(message, ToolMessage):
                        continue
                    conversation_messages.append(message)
                    self._publish_tool_result(task_id, message, pending_tools)

        if not final_published:
            self.agent_queue_manager.publish(task_id, AgentThought(
                id=uuid.uuid4(),
                task_id=task_id,
                event=QueueEvent.AGENT_MESSAGE,
                thought=MAX_ITERATION_RESPONSE,
                answer=MAX_ITERATION_RESPONSE,
                message=messages_to_dict(conversation_messages),
            ))

        if self.agent_queue_manager.is_stopped(task_id):
            return
        self.agent_queue_manager.publish(task_id, AgentThought(
            id=uuid.uuid4(),
            task_id=task_id,
            event=QueueEvent.AGENT_END,
        ))

    def _publish_message_chunk(
            self,
            task_id: uuid.UUID,
            payload: Any,
            event_id: uuid.UUID | None,
    ) -> uuid.UUID | None:
        """将 create_agent 的 messages 流转换为现有的 agent_message SSE 事件。"""
        if self.agent_queue_manager.is_stopped(task_id):
            return event_id
        if not isinstance(payload, tuple) or len(payload) != 2:
            return event_id
        chunk, _metadata = payload
        if not isinstance(chunk, AIMessageChunk):
            return event_id
        content = _message_content_to_text(chunk.content)
        if not content:
            return event_id
        event_id = event_id or _event_uuid(chunk.id)
        review_config = self.agent_config.review_config
        if review_config["enable"] and review_config["outputs_config"]["enable"]:
            for keyword in review_config["keywords"]:
                content = re.sub(re.escape(keyword), "**", content, flags=re.IGNORECASE)
        self.agent_queue_manager.publish(task_id, AgentThought(
            id=event_id,
            task_id=task_id,
            event=QueueEvent.AGENT_MESSAGE,
            thought=content,
            answer=content,
            latency=0,
        ))
        return event_id

    def _publish_tool_calls(
            self,
            task_id: uuid.UUID,
            message: AIMessage,
            model_input_messages: list[AnyMessage],
            pending_tools: dict[str, tuple[dict[str, Any], float]],
    ) -> None:
        if self.agent_queue_manager.is_stopped(task_id):
            return
        input_tokens, output_tokens = AgentSeekChatMessageUsageAdapter.count_message_tokens(
            self.llm,
            model_input_messages,
            message,
        )
        input_price, output_price, unit = self.llm.get_pricing()
        total_tokens = input_tokens + output_tokens
        total_price = (input_tokens * input_price + output_tokens * output_price) * unit
        now = time.perf_counter()
        for tool_call in message.tool_calls:
            pending_tools[str(tool_call["id"])] = (dict(tool_call), now)

        self.agent_queue_manager.publish(task_id, AgentThought(
            id=_event_uuid(message.id),
            task_id=task_id,
            event=QueueEvent.AGENT_THOUGHT,
            thought=json.dumps(message.tool_calls, ensure_ascii=False),
            message=messages_to_dict(model_input_messages),
            message_token_count=input_tokens,
            message_unit_price=input_price,
            message_price_unit=unit,
            answer_token_count=output_tokens,
            answer_unit_price=output_price,
            answer_price_unit=unit,
            total_token_count=total_tokens,
            total_price=total_price,
        ))

    def _publish_tool_result(
            self,
            task_id: uuid.UUID,
            message: ToolMessage,
            pending_tools: dict[str, tuple[dict[str, Any], float]],
    ) -> None:
        if self.agent_queue_manager.is_stopped(task_id):
            return
        tool_call, started_at = pending_tools.pop(
            str(message.tool_call_id),
            ({"name": message.name or "", "args": {}}, time.perf_counter()),
        )
        tool_name = str(tool_call.get("name") or message.name or "")
        event = (
            QueueEvent.DATASET_RETRIEVAL
            if tool_name == DATASET_RETRIEVAL_TOOL_NAME
            else QueueEvent.AGENT_ACTION
        )
        tool_input = dict(tool_call.get("args") or {})
        skill_usage: dict[str, Any] = {}
        if tool_name == "read_skill_file":
            observation = _message_content_to_text(message.content)
            status = str(getattr(message, "status", "success") or "success").lower()
            failed = status == "error" or observation.lstrip().lower().startswith(("error", "错误", "skill 文件"))
            skill_id = str(tool_input.get("skill_id") or "")
            skill_name = self._skill_display_name(skill_id)
            if skill_name:
                tool_input["skill_name"] = skill_name
            skill_usage = {
                "status": "error" if failed else ("used" if observation.strip() else "empty"),
                "skill_id": skill_id,
                "skill_name": skill_name,
                "path": str(tool_input.get("path") or "SKILL.md"),
            }
        self.agent_queue_manager.publish(task_id, AgentThought(
            id=_event_uuid(message.id),
            task_id=task_id,
            event=event,
            observation=_message_content_to_text(message.content),
            tool=tool_name,
            tool_input=tool_input,
            skill_usage=skill_usage,
            latency=max(0.0, time.perf_counter() - started_at),
        ))

    def _skill_display_name(self, skill_id: str) -> str:
        """从运行时注入的 Skill 索引中解析显示名称，用于执行轨迹展示。"""
        if not skill_id:
            return ""
        pattern = rf"^- id={re.escape(skill_id)}; name=(.*?); description="
        match = re.search(pattern, self.agent_config.skill_index or "", flags=re.MULTILINE)
        return match.group(1).strip() if match else ""

    def _publish_final_message(
            self,
            task_id: uuid.UUID,
            message: AIMessage,
            model_input_messages: list[AnyMessage],
            event_id: uuid.UUID | None = None,
            content_override: str | None = None,
    ) -> None:
        if self.agent_queue_manager.is_stopped(task_id):
            return
        content = _message_content_to_text(message.content) if content_override is None else content_override
        review_config = self.agent_config.review_config
        if review_config["enable"] and review_config["outputs_config"]["enable"]:
            for keyword in review_config["keywords"]:
                content = re.sub(re.escape(keyword), "**", content, flags=re.IGNORECASE)

        input_tokens, output_tokens = AgentSeekChatMessageUsageAdapter.count_message_tokens(
            self.llm,
            model_input_messages,
            message,
        )
        input_price, output_price, unit = self.llm.get_pricing()
        total_tokens = input_tokens + output_tokens
        total_price = (input_tokens * input_price + output_tokens * output_price) * unit
        self.agent_queue_manager.publish(task_id, AgentThought(
            id=event_id or _event_uuid(message.id),
            task_id=task_id,
            event=QueueEvent.AGENT_MESSAGE,
            thought=content,
            answer=content,
            message=messages_to_dict(model_input_messages),
            message_token_count=input_tokens,
            message_unit_price=input_price,
            message_price_unit=unit,
            answer_token_count=output_tokens,
            answer_unit_price=output_price,
            answer_price_unit=unit,
            total_token_count=total_tokens,
            total_price=total_price,
        ))


def _message_content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                text = block.get("text") or block.get("content")
                if text:
                    parts.append(str(text))
        return "".join(parts)
    return str(content or "")


def _event_uuid(value: Any) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return uuid.uuid4()
