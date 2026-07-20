#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/5 12:15
@Author  : Open Source Contributors
@File    : openapi_service.py
"""
import json
from dataclasses import dataclass
from typing import Generator

from flask import current_app
from injector import inject

from internal.core.agent.agents import AgentRuntime
from internal.core.agent.entities.agent_entity import AgentConfig
from internal.core.agent.entities.queue_entity import QueueEvent, queue_event_name
from internal.entity.chat_service_entity import ChatServiceStatus
from internal.entity.conversation_entity import InvokeFrom, MessageStatus
from internal.entity.dataset_entity import RetrievalSource
from internal.exception import NotFoundException, ForbiddenException
from internal.model import Account, EndUser, Conversation, Message
from internal.schema.openapi_schema import OpenAPIChatReq
from pkg.response import Response
from pkg.sqlalchemy import SQLAlchemy
from .chat_service_config_service import ChatServiceConfigService
from .chat_service_service import ChatServiceService
from .base_service import BaseService
from .conversation_service import ConversationService
from .language_model_service import LanguageModelService
from .retrieval_service import RetrievalService
from .chat_service_skill_service import ChatServiceSkillService
from .chat_service_memory_service import ChatServiceMemoryService


@inject
@dataclass
class OpenAPIService(BaseService):
    """开放API服务"""
    db: SQLAlchemy
    chat_service_service: ChatServiceService
    retrieval_service: RetrievalService
    chat_service_config_service: ChatServiceConfigService
    conversation_service: ConversationService
    language_model_service: LanguageModelService
    chat_service_skill_service: ChatServiceSkillService
    chat_service_memory_service: ChatServiceMemoryService

    def chat(self, req: OpenAPIChatReq, account: Account):
        """根据传递的请求+账号信息发起聊天对话，返回数据为块内容或者生成器"""
        # 1.判断当前应用是否属于当前账号
        app = self.chat_service_service.get_chat_service(req.chat_service_id.data, account)

        # 2.判断当前应用是否已发布
        if app.status != ChatServiceStatus.PUBLISHED:
            raise NotFoundException("该对话式服务不存在或未发布，请核实后重试")

        # 3.判断是否传递了终端用户id，如果传递了则检测终端用户关联的应用
        if req.end_user_id.data:
            end_user = self.get(EndUser, req.end_user_id.data)
            if not end_user or end_user.chat_service_id != app.id:
                raise ForbiddenException("当前账号不存在或不属于该对话式服务，请核实后重试")
        else:
            # 4.如果不存在则创建一个终端用户
            end_user = self.create(
                EndUser,
                **{"tenant_id": account.id, "chat_service_id": app.id},
            )

        # 5.检测是否传递了会话id，如果传递了需要检测会话的归属信息
        if req.conversation_id.data:
            conversation = self.get(Conversation, req.conversation_id.data)
            if (
                    not conversation
                    or conversation.chat_service_id != app.id
                    or conversation.invoke_from != InvokeFrom.SERVICE_API
                    or conversation.created_by != end_user.id
            ):
                raise ForbiddenException("该会话不存在，或者不属于该对话式服务/终端用户/调用方式")
        else:
            # 6.如果不存在则创建会话信息
            conversation = self.create(Conversation, **{
                "chat_service_id": app.id,
                "name": "New Conversation",
                "invoke_from": InvokeFrom.SERVICE_API,
                "created_by": end_user.id,
            })

        # 7.获取校验后的运行时配置
        chat_service_config = self.chat_service_config_service.get_chat_service_config(app)

        # 8.新建一条消息记录
        message = self.create(Message, **{
            "chat_service_id": app.id,
            "conversation_id": conversation.id,
            "invoke_from": InvokeFrom.SERVICE_API,
            "created_by": end_user.id,
            "query": req.query.data,
            "image_urls": req.image_urls.data,
            "status": MessageStatus.NORMAL,
        })

        # 9.从语言模型中根据模型配置获取模型实例
        model_config = self.language_model_service.resolve_model_config_for_account(
            chat_service_config.get("model_config", {}), app.account_id,
        )
        llm = self.language_model_service.load_language_model(model_config)

        # 11.将草稿配置中的tools转换成LangChain工具
        tools = self.chat_service_config_service.get_langchain_tools_by_tools_config(chat_service_config["tools"])

        # 12.检测是否关联了知识库
        if chat_service_config["datasets"]:
            # 13.构建LangChain知识库检索工具
            dataset_retrieval = self.retrieval_service.create_langchain_tool_from_search(
                flask_app=current_app._get_current_object(),
                dataset_ids=[dataset["id"] for dataset in chat_service_config["datasets"]],
                account_id=account.id,
                retrival_source=RetrievalSource.APP,
                **chat_service_config["retrieval_config"],
            )
            tools.append(dataset_retrieval)

        # 14.检测是否关联工作流，如果关联了工作流则将工作流构建成工具添加到tools中
        if chat_service_config["workflows"]:
            workflow_tools = self.chat_service_config_service.get_langchain_tools_by_workflow_ids(
                [workflow["id"] for workflow in chat_service_config["workflows"]]
            )
            tools.extend(workflow_tools)

        skill_index, skill_tools = self.chat_service_skill_service.runtime_context(
            app.id,
            chat_service_config.get("skill_reference_mode", "auto"),
            chat_service_config.get("skill_references") or [],
            require_published=True,
        )
        tools.extend(skill_tools)

        agents_markdown, memory_markdown, memory_tools, memory_backend = self.chat_service_memory_service.runtime_context(
            app.id,
            account,
            enabled=chat_service_config["long_term_memory"]["enable"],
            require_published=True,
            resource_tools=chat_service_config.get("tools") or [],
            resource_workflows=chat_service_config.get("workflows") or [],
            resource_skill_index=skill_index,
        )
        tools.extend(memory_tools)

        # 14.统一使用 LangChain create_agent 的原生 Function Calling 路径。
        agent = AgentRuntime(
            llm=llm,
            agent_config=AgentConfig(
                user_id=account.id,
                invoke_from=InvokeFrom.DEBUGGER,
                thread_id=str(conversation.id),
                preset_prompt="",
                agents_markdown=agents_markdown,
                memory_protocol=self.chat_service_memory_service.memory_protocol(
                    bool(chat_service_config["long_term_memory"]["enable"])
                ),
                memory_backend=memory_backend,
                enable_long_term_memory=chat_service_config["long_term_memory"]["enable"],
                skill_index=skill_index,
                tools=tools,
                review_config=chat_service_config["review_config"],
            ),
        )

        # 15.定义智能体状态基础数据
        agent_state = {
            "messages": [llm.convert_to_human_message(req.query.data, req.image_urls.data)],
            "long_term_memory": memory_markdown,
        }

        # 16.根据stream类型差异执行不同的代码
        if req.stream.data is True:
            agent_thoughts_dict = {}

            def handle_stream() -> Generator:
                """流式事件处理器，在Python只要在函数内部使用了yield关键字，那么这个函数的返回值类型肯定是生成器"""
                for agent_thought in agent.stream(agent_state):
                    # 提取thought以及answer
                    event_id = str(agent_thought.id)

                    # 将数据填充到agent_thought，便于存储到数据库服务中
                    if agent_thought.event != QueueEvent.PING:
                        # 除了agent_message数据为叠加，其他均为覆盖
                        if agent_thought.event == QueueEvent.AGENT_MESSAGE:
                            if event_id not in agent_thoughts_dict:
                                # 初始化智能体消息事件
                                agent_thoughts_dict[event_id] = agent_thought
                            else:
                                # 叠加智能体消息
                                agent_thoughts_dict[event_id] = agent_thoughts_dict[event_id].model_copy(update={
                                    "thought": agent_thoughts_dict[event_id].thought + agent_thought.thought,
                                    "answer": agent_thoughts_dict[event_id].answer + agent_thought.answer,
                                    "message": agent_thought.message or agent_thoughts_dict[event_id].message,
                                    "message_token_count": agent_thought.message_token_count,
                                    "message_unit_price": agent_thought.message_unit_price,
                                    "message_price_unit": agent_thought.message_price_unit,
                                    "answer_token_count": agent_thought.answer_token_count,
                                    "answer_unit_price": agent_thought.answer_unit_price,
                                    "answer_price_unit": agent_thought.answer_price_unit,
                                    "total_token_count": agent_thought.total_token_count,
                                    "total_price": agent_thought.total_price,
                                    "latency": agent_thought.latency,
                                })
                        else:
                            # 处理其他类型事件的消息
                            agent_thoughts_dict[event_id] = agent_thought
                    data = {
                        **agent_thought.model_dump(include={
                            "event", "thought", "observation", "tool", "tool_input", "skill_usage", "answer", "latency",
                            "message_token_count", "answer_token_count", "total_token_count", "total_price",
                        }),
                        "id": event_id,
                        "end_user_id": str(end_user.id),
                        "conversation_id": str(conversation.id),
                        "message_id": str(message.id),
                        "task_id": str(agent_thought.task_id),
                    }
                    yield f"event: {queue_event_name(agent_thought.event)}\ndata:{json.dumps(data)}\n\n"

                # 22.将消息以及推理过程添加到数据库
                self.conversation_service.save_agent_thoughts(
                    account_id=account.id,
                    chat_service_id=app.id,
                    chat_service_config=chat_service_config,
                    conversation_id=conversation.id,
                    message_id=message.id,
                    agent_thoughts=[agent_thought for agent_thought in agent_thoughts_dict.values()],
                )

            return handle_stream()

        # 17.块内容输出
        agent_result = agent.invoke(agent_state)

        # 18.将消息以及推理过程添加到数据库
        self.conversation_service.save_agent_thoughts(
            account_id=account.id,
            chat_service_id=app.id,
            chat_service_config=chat_service_config,
            conversation_id=conversation.id,
            message_id=message.id,
            agent_thoughts=agent_result.agent_thoughts,
        )

        return Response(data={
            "id": str(message.id),
            "end_user_id": str(end_user.id),
            "conversation_id": str(conversation.id),
            "query": req.query.data,
            "image_urls": req.image_urls.data,
            "answer": agent_result.answer,
            "total_token_count": agent_result.total_token_count,
            "total_price": agent_result.total_price,
            "latency": agent_result.latency,
            "agent_thoughts": [{
                "id": str(agent_thought.id),
                "event": agent_thought.event,
                "thought": agent_thought.thought,
                "observation": agent_thought.observation,
                "tool": agent_thought.tool,
                "tool_input": agent_thought.tool_input,
                "latency": agent_thought.latency,
                "created_at": 0,
            } for agent_thought in agent_result.agent_thoughts]
        })
