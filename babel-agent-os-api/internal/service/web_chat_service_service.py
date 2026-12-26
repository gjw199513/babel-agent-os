#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/1/19 20:11
@Author  : Open Source Contributors
@File    : web_chat_service_service.py
"""

import json
from dataclasses import dataclass
from typing import Generator, Any
from uuid import UUID

from flask import current_app
from injector import inject
from sqlalchemy import desc

from internal.core.agent.agents import AgentRuntime, AgentQueueManager
from internal.core.agent.entities.agent_entity import AgentConfig
from internal.core.agent.entities.queue_entity import QueueEvent, queue_event_name
from internal.entity.chat_service_entity import ChatServiceStatus
from internal.entity.conversation_entity import InvokeFrom, MessageStatus
from internal.entity.dataset_entity import RetrievalSource
from internal.exception import NotFoundException, ForbiddenException
from internal.model import ChatService, Account, Conversation, Message
from internal.schema.web_chat_service_schema import WebChatServiceChatReq
from pkg.sqlalchemy import SQLAlchemy
from .chat_service_config_service import ChatServiceConfigService
from .base_service import BaseService
from .conversation_service import ConversationService
from .language_model_service import LanguageModelService
from .retrieval_service import RetrievalService
from .chat_service_skill_service import ChatServiceSkillService
from .chat_service_memory_service import ChatServiceMemoryService


@inject
@dataclass
class WebChatServiceService(BaseService):
    """WebChatService服务"""
    db: SQLAlchemy
    chat_service_config_service: ChatServiceConfigService
    retrieval_service: RetrievalService
    conversation_service: ConversationService
    language_model_service: LanguageModelService
    chat_service_skill_service: ChatServiceSkillService
    chat_service_memory_service: ChatServiceMemoryService

    def get_web_chat_service(self, token: str) -> ChatService:
        """根据传递的token获取WebChatService实例"""
        # 1.在数据库中查询token对应的应用
        app = self.db.session.query(ChatService).filter(
            ChatService.token == token,
        ).one_or_none()
        if not app or app.status != ChatServiceStatus.PUBLISHED:
            raise NotFoundException("该WebChatService不存在或者未发布，请核实后重试")

        # 2.返回查询的应用
        return app

    def get_web_chat_service_info(self, token: str) -> dict[str, Any]:
        """根据传递的token获取WebChatService信息"""
        # 1.获取App基础信息
        app = self.get_web_chat_service(token)

        # 2.根据App基础信息构建LLM
        chat_service_config = self.chat_service_config_service.get_chat_service_config(app)
        model_config = self.language_model_service.resolve_model_config_for_account(
            chat_service_config.get("model_config", {}), app.account_id,
        )
        llm = self.language_model_service.load_language_model(model_config)

        # 3.提取信息并返回
        return {
            "id": str(app.id),
            "icon": app.icon,
            "name": app.name,
            "description": app.description,
            "chat_service_config": {
                "opening_statement": chat_service_config.get("opening_statement"),
                "opening_questions": chat_service_config.get("opening_questions"),
                "suggested_after_answer": chat_service_config.get("suggested_after_answer"),
                "features": llm.features,
                "text_to_speech": chat_service_config.get("text_to_speech"),
                "speech_to_text": chat_service_config.get("speech_to_text"),
            }
        }

    def web_chat_service_chat(self, token: str, req: WebChatServiceChatReq, account: Account) -> Generator:
        """根据传递的token凭证+请求与指定的WebChatService进行对话"""
        # 1.获取WebChatService应用并校验应用是否发布
        app = self.get_web_chat_service(token)

        # 2.检测是否传递了会话id，如果传递了需要校验会话的归属信息
        if req.conversation_id.data:
            conversation = self.get(Conversation, req.conversation_id.data)
            if (
                    not conversation
                    or conversation.chat_service_id != app.id
                    or conversation.invoke_from != InvokeFrom.WEB_APP
                    or conversation.created_by != account.id
                    or conversation.is_deleted is True
            ):
                raise ForbiddenException("该会话不存在，或者不属于当前应用/用户/调用方式")
        else:
            # 3.如果没传递conversation_id表示新会话，这时候需要创建一个会话
            conversation = self.create(Conversation, **{
                "chat_service_id": app.id,
                "name": "New Conversation",
                "invoke_from": InvokeFrom.WEB_APP,
                "created_by": account.id,
            })

        # 4.获取校验后的运行时配置
        chat_service_config = self.chat_service_config_service.get_chat_service_config(app)

        # 5.新建一条消息记录
        message = self.create(
            Message,
            chat_service_id=app.id,
            conversation_id=conversation.id,
            invoke_from=InvokeFrom.WEB_APP,
            created_by=account.id,
            query=req.query.data,
            image_urls=req.image_urls.data,
            status=MessageStatus.NORMAL,
        )

        # 6.从语言模型管理器中加载大语言模型
        model_config = self.language_model_service.resolve_model_config_for_account(
            chat_service_config.get("model_config", {}), app.account_id,
        )
        llm = self.language_model_service.load_language_model(model_config)

        # 8.将草稿配置中的tools转换成LangChain工具
        tools = self.chat_service_config_service.get_langchain_tools_by_tools_config(chat_service_config["tools"])

        # 9.检测是否关联了知识库
        if chat_service_config["datasets"]:
            # 10.构建LangChain知识库检索工具
            dataset_retrieval = self.retrieval_service.create_langchain_tool_from_search(
                flask_app=current_app._get_current_object(),
                dataset_ids=[dataset["id"] for dataset in chat_service_config["datasets"]],
                account_id=account.id,
                retrival_source=RetrievalSource.APP,
                **chat_service_config["retrieval_config"],
            )
            tools.append(dataset_retrieval)

        # 11.检测是否关联工作流，如果关联了工作流则将工作流构建成工具添加到tools中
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
        # 公开访客不是本地 Account，服务工作区和已发布资源仍必须按服务所有者
        # 解析；访客 UUID 只用于会话、消息和运行时线程隔离。
        owner_account = self.get(Account, app.account_id)
        agents_markdown, memory_markdown, memory_tools, memory_backend = self.chat_service_memory_service.runtime_context(
            app.id,
            owner_account,
            enabled=chat_service_config["long_term_memory"]["enable"],
            require_published=True,
            resource_tools=chat_service_config.get("tools") or [],
            resource_workflows=chat_service_config.get("workflows") or [],
            resource_skill_index=skill_index,
        )
        tools.extend(memory_tools)

        # 12.统一使用 LangChain create_agent 的原生 Function Calling 路径。
        agent = AgentRuntime(
            llm=llm,
            agent_config=AgentConfig(
                user_id=account.id,
                invoke_from=InvokeFrom.WEB_APP,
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

        # 13.定义字典存储推理过程，并调用智能体获取消息
        agent_thoughts = {}
        for agent_thought in agent.stream({
            "messages": [llm.convert_to_human_message(req.query.data, req.image_urls.data)],
            "long_term_memory": memory_markdown,
        }):
            # 14.提取thought以及answer
            event_id = str(agent_thought.id)

            # 15.将数据填充到agent_thought，便于存储到数据库服务中
            if agent_thought.event != QueueEvent.PING:
                # 16.除了agent_message数据为叠加，其他均为覆盖
                if agent_thought.event == QueueEvent.AGENT_MESSAGE:
                    if event_id not in agent_thoughts:
                        # 17.初始化智能体消息事件
                        agent_thoughts[event_id] = agent_thought
                    else:
                        # 18.叠加智能体消息
                        agent_thoughts[event_id] = agent_thoughts[event_id].model_copy(update={
                            "thought": agent_thoughts[event_id].thought + agent_thought.thought,
                            # 消息相关数据
                            "message": agent_thought.message or agent_thoughts[event_id].message,
                            "message_token_count": agent_thought.message_token_count,
                            "message_unit_price": agent_thought.message_unit_price,
                            "message_price_unit": agent_thought.message_price_unit,
                            # 答案相关数据
                            "answer": agent_thoughts[event_id].answer + agent_thought.answer,
                            "answer_token_count": agent_thought.answer_token_count,
                            "answer_unit_price": agent_thought.answer_unit_price,
                            "answer_price_unit": agent_thought.answer_price_unit,
                            # Agent推理统计相关
                            "total_token_count": agent_thought.total_token_count,
                            "total_price": agent_thought.total_price,
                            "latency": agent_thought.latency,
                        })
                else:
                    # 19.处理其他类型事件的消息
                    agent_thoughts[event_id] = agent_thought
            data = {
                **agent_thought.model_dump(include={
                    "event", "thought", "observation", "tool", "tool_input", "answer",
                    "skill_usage", "total_token_count", "total_price", "latency",
                }),
                "id": event_id,
                "conversation_id": str(conversation.id),
                "message_id": str(message.id),
                "task_id": str(agent_thought.task_id),
            }
            yield f"event: {queue_event_name(agent_thought.event)}\ndata:{json.dumps(data)}\n\n"

        # 20.将消息以及推理过程添加到数据库
        self.conversation_service.save_agent_thoughts(
            account_id=account.id,
            chat_service_id=app.id,
            chat_service_config=chat_service_config,
            conversation_id=conversation.id,
            message_id=message.id,
            agent_thoughts=[agent_thought for agent_thought in agent_thoughts.values()],
            conversation_name_account_id=app.account_id,
        )

    def stop_web_chat_service_chat(self, token: str, task_id: UUID, account: Account):
        """根据传递的token+task_id停止与指定WebChatService对话"""
        # 1.获取WebChatService应用并校验应用是否发布
        self.get_web_chat_service(token)

        # 2.调用智能体队列管理器停止特定任务
        AgentQueueManager.set_stop_flag(task_id, InvokeFrom.WEB_APP, account.id)

    def get_conversations(self, token: str, is_pinned: bool, account: Account) -> list[Conversation]:
        """根据传递的token+is_pinned+account获取指定账号在该WebChatService下的会话列表数据"""
        # 1.获取WebChatService应用并校验应用是否发布
        app = self.get_web_chat_service(token)

        # 2.筛选过滤并查询数据
        conversations = self.db.session.query(Conversation).filter(
            Conversation.chat_service_id == app.id,
            Conversation.created_by == account.id,
            Conversation.invoke_from == InvokeFrom.WEB_APP,
            Conversation.is_pinned == is_pinned,
            ~Conversation.is_deleted,
        ).order_by(desc("created_at")).all()

        return conversations
