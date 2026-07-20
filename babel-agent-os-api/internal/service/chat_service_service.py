#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/19 上午11:27
@Author  : Open Source Contributors
@File    : chat_service_service.py
"""
import io
import hashlib
import json
import yaml
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Generator, cast
from uuid import UUID

import requests
from flask import current_app
from injector import inject
from langchain_community.utilities.dalle_image_generator import DallEAPIWrapper
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel
from sqlalchemy import func, desc
from sqlalchemy.orm import joinedload
from werkzeug.datastructures import FileStorage

from internal.core.agent.agents import AgentRuntime, AgentQueueManager
from internal.core.agent.entities.agent_entity import AgentConfig, AgentState
from internal.core.agent.entities.queue_entity import AgentThought, QueueEvent, queue_event_name
from internal.core.language_model import LanguageModelManager
from internal.core.tools.api_tools.providers import ApiProviderManager
from internal.core.tools.builtin_tools.providers import BuiltinProviderManager
from internal.entity.ai_entity import OPTIMIZE_PROMPT_TEMPLATE
from internal.entity.chat_service_entity import ChatServiceStatus, ChatServiceConfigType, DEFAULT_CHAT_SERVICE_CONFIG
from internal.entity.chat_service_entity import GENERATE_CHAT_SERVICE_ICON_PROMPT_TEMPLATE
from internal.entity.audio_entity import ALLOWED_AUDIO_VOICES
from internal.entity.conversation_entity import InvokeFrom, MessageStatus
from internal.entity.dataset_entity import RetrievalSource
from internal.exception import NotFoundException, ForbiddenException, ValidateErrorException, FailException
from internal.lib.helper import remove_fields, get_value_type, generate_random_string
from internal.model import (
    ChatService,
    Account,
    ChatServiceConfigVersion,
    ApiTool,
    ApiToolProvider,
    Dataset,
    ChatServiceConfig,
    ChatServiceDatasetJoin,
    ChatServiceSkill,
    Conversation,
    Message, Workflow, McpTool, McpToolProvider, Tool, ToolProvider,
    UserRuntimeConfig,
    MultiAgentChatServiceReference,
    MultiAgentOrchestration,
)
from internal.schema.chat_service_schema import (
    CreateChatServiceReq,
    GetChatServicesWithPageReq,
    GetPublishHistoriesWithPageReq,
    GetDebugConversationMessagesWithPageReq,
    DebugChatReq,
)
from pkg.paginator import Paginator
from pkg.sqlalchemy import SQLAlchemy
from .chat_service_config_service import ChatServiceConfigService
from .base_service import BaseService
from .conversation_service import ConversationService
from .storage import StorageServiceFactory
from .language_model_service import LanguageModelService
from .retrieval_service import RetrievalService
from .prompt_service import PromptService
from .chat_service_skill_service import ChatServiceSkillService
from .chat_service_memory_service import ChatServiceMemoryService
from ..core.language_model.entities.model_entity import ModelParameterType
from ..entity.workflow_entity import WorkflowStatus


def _coerce_number(value: Any, default: float, min_value: float, max_value: float) -> float:
    if not isinstance(value, (int, float)):
        return default
    return min(max(float(value), min_value), max_value)


def _coerce_int(value: Any, default: int, min_value: int, max_value: int) -> int:
    if not isinstance(value, int):
        return default
    return min(max(value, min_value), max_value)


@inject
@dataclass
class ChatServiceService(BaseService):
    """对话式服务逻辑"""
    db: SQLAlchemy
    storage_service_factory: StorageServiceFactory
    retrieval_service: RetrievalService
    conversation_service: ConversationService
    chat_service_config_service: ChatServiceConfigService
    language_model_service: LanguageModelService
    api_provider_manager: ApiProviderManager
    builtin_provider_manager: BuiltinProviderManager
    language_model_manager: LanguageModelManager
    prompt_service: PromptService
    chat_service_skill_service: ChatServiceSkillService
    chat_service_memory_service: ChatServiceMemoryService

    def auto_create_chat_service(self, name: str, description: str, account_id: UUID) -> None:
        """根据传递的对话式服务名称、描述、账号id利用AI创建一个Agent智能体"""
        # 1.读取目标账号当前聊天模型，用于生成icon提示与预设提示词。
        # 不携带固定 provider/model，确保导入或自动创建时跟随用户配置。
        llm = self.language_model_service.load_language_model({
            "account_id": str(account_id),
            "parameters": {"temperature": 0.8},
        })

        # 2.创建DallEApiWrapper包装器
        dalle_api_wrapper = DallEAPIWrapper(model="dall-e-3", size="1024x1024")

        # 3.构建生成icon链
        generate_icon_chain = ChatPromptTemplate.from_template(
            GENERATE_CHAT_SERVICE_ICON_PROMPT_TEMPLATE
        ) | llm | StrOutputParser() | dalle_api_wrapper.run

        # 4.生成预设prompt链
        generate_preset_prompt_chain = ChatPromptTemplate.from_messages([
            ("system", OPTIMIZE_PROMPT_TEMPLATE),
            ("human", "对话式服务名称: {name}\n\n对话式服务描述: {description}")
        ]) | llm | StrOutputParser()

        # 5.创建并行链同时执行两条链
        generate_chat_service_config_chain = RunnableParallel({
            "icon": generate_icon_chain,
            "preset_prompt": generate_preset_prompt_chain,
        })
        chat_service_config = generate_chat_service_config_chain.invoke({"name": name, "description": description})

        # 6.将图片下载到本地后上传到MinIO中
        icon_response = requests.get(chat_service_config.get("icon"))
        if icon_response.status_code == 200:
            icon_content = icon_response.content
        else:
            raise FailException("生成应用icon图标出错")
        account = self.db.session.query(Account).get(account_id)
        storage_service = self.storage_service_factory.get_storage_service()
        upload_file = storage_service.upload_file(
            FileStorage(io.BytesIO(icon_content), filename="icon.png"),
            True,
            account,
        )
        icon = storage_service.get_file_url(upload_file.key)

        # 7.开启数据库自动提交上下文
        with self.db.auto_commit():
            # 8.创建对话式服务记录并刷新数据，从而可以拿到对话式服务 ID
            app = ChatService(
                account_id=account.id,
                name=name,
                icon=icon,
                description=description,
            )
            self.db.session.add(app)
            self.db.session.flush()

            # 9.添加草稿记录
            chat_service_config_version = ChatServiceConfigVersion(
                chat_service_id=app.id,
                version=0,
                config_type=ChatServiceConfigType.DRAFT,
                **{
                    **DEFAULT_CHAT_SERVICE_CONFIG,
                    "preset_prompt": chat_service_config.get("preset_prompt", ""),
                }
            )
            self.db.session.add(chat_service_config_version)
            self.db.session.flush()

            # 10.更新对话式服务配置id
            app.draft_chat_service_config_id = chat_service_config_version.id

        self.chat_service_memory_service.ensure_workspace(app)

    def create_chat_service(self, req: CreateChatServiceReq, account: Account) -> ChatService:
        """创建对话式服务服务"""
        # 1.开启数据库自动提交上下文
        with self.db.auto_commit():
            # 2.创建对话式服务记录，并刷新数据，从而可以拿到对话式服务 ID
            app = ChatService(
                account_id=account.id,
                name=req.name.data,
                icon=req.icon.data,
                description=req.description.data,
                status=ChatServiceStatus.DRAFT,
            )
            self.db.session.add(app)
            self.db.session.flush()

            # 3.添加草稿记录
            chat_service_config_version = ChatServiceConfigVersion(
                chat_service_id=app.id,
                version=0,
                config_type=ChatServiceConfigType.DRAFT,
                **DEFAULT_CHAT_SERVICE_CONFIG,
            )
            self.db.session.add(chat_service_config_version)
            self.db.session.flush()

            # 4.为应用添加草稿配置id
            app.draft_chat_service_config_id = chat_service_config_version.id

        # 5.返回创建的应用记录
        self.chat_service_memory_service.ensure_workspace(app)
        return app

    def get_chat_service(self, chat_service_id: UUID, account: Account) -> ChatService:
        """根据传递的id获取对话式服务的基础信息"""
        # 1.查询数据库获取对话式服务基础信息
        app = self.get(ChatService, chat_service_id)

        # 2.判断应用是否存在
        if not app:
            raise NotFoundException("该对话式服务不存在，请核实后重试")

        # 3.判断当前账号是否有权限访问该对话式服务
        if app.account_id != account.id:
            raise ForbiddenException("当前账号无权限访问该对话式服务，请核实后尝试")

        return app

    def delete_chat_service(self, chat_service_id: UUID, account: Account) -> ChatService:
        """根据传递的对话式服务 ID+账号，删除指定的对话式服务信息，目前仅删除对话式服务基础信息即可"""
        app = self.get_chat_service(chat_service_id, account)
        self.ensure_chat_service_not_referenced(app.id, "删除")
        self.chat_service_skill_service.delete_chat_service_workspace(app.id)
        self.chat_service_memory_service.delete_workspace(app.id)
        with self.db.auto_commit():
            self.db.session.query(ChatServiceSkill).filter(ChatServiceSkill.chat_service_id == app.id).delete()
        self.delete(app)
        return app

    def update_chat_service(self, chat_service_id: UUID, account: Account, **kwargs) -> ChatService:
        """根据传递的对话式服务 ID+账号+信息，更新指定的对话式服务"""
        app = self.get_chat_service(chat_service_id, account)
        self.ensure_chat_service_not_referenced(app.id, "修改")
        self.update(app, **kwargs)
        return app

    def copy_chat_service(self, chat_service_id: UUID, account: Account) -> ChatService:
        """复制对话服务；被编排引用时，以当前发布执行配置创建新草稿。"""
        # 1.获取对话服务并判断是否需要从已发布执行配置复制
        app = self.get_chat_service(chat_service_id, account)
        references = self.get_agent_orchestration_references(app.id)
        source_config = app.chat_service_config if references else app.draft_chat_service_config
        if references and source_config is None:
            raise FailException("被 Agent 编排引用的对话服务缺少已发布执行配置，无法复制")

        # 2.将数据转换为字典并剔除无用数据
        app_dict = app.__dict__.copy()
        draft_chat_service_config_dict = source_config.__dict__.copy()
        if references:
            draft_chat_service_config_dict["datasets"] = [
                str(join.dataset_id)
                for join in self.db.session.query(ChatServiceDatasetJoin).filter(
                    ChatServiceDatasetJoin.chat_service_id == app.id,
                ).all()
            ]

        # 3.剔除无用字段
        app_remove_fields = [
            "id", "chat_service_config_id", "draft_chat_service_config_id", "debug_conversation_id",
            "token", "status", "updated_at", "created_at", "_sa_instance_state",
        ]
        draft_chat_service_config_remove_fields = [
            "id", "chat_service_id", "version", "config_type", "updated_at", "created_at", "_sa_instance_state",
        ]
        remove_fields(app_dict, app_remove_fields)
        remove_fields(draft_chat_service_config_dict, draft_chat_service_config_remove_fields)

        # 4.开启数据库自动提交上下文
        with self.db.auto_commit():
            # 5.创建一个新的应用记录
            new_app = ChatService(**app_dict, status=ChatServiceStatus.DRAFT)
            self.db.session.add(new_app)
            self.db.session.flush()

            # 6.添加草稿配置
            new_draft_chat_service_config = ChatServiceConfigVersion(
                **draft_chat_service_config_dict,
                chat_service_id=new_app.id,
                version=0,
                config_type=ChatServiceConfigType.DRAFT,
            )
            self.db.session.add(new_draft_chat_service_config)
            self.db.session.flush()

            # 7.更新对话式服务的草稿配置id
            new_app.draft_chat_service_config_id = new_draft_chat_service_config.id
            self.chat_service_skill_service.clone_workspace(app.id, new_app.id)
            self.chat_service_memory_service.clone_workspace(app.id, new_app.id)

        # 8.返回创建好的新应用
        return new_app

    def get_agent_orchestration_references(self, chat_service_id: UUID) -> list[dict[str, Any]]:
        """返回对话服务当前生效的 Agent 编排反向引用。"""
        rows = (
            self.db.session.query(MultiAgentChatServiceReference, MultiAgentOrchestration)
            .join(
                MultiAgentOrchestration,
                MultiAgentOrchestration.id == MultiAgentChatServiceReference.orchestration_id,
            )
            .filter(MultiAgentChatServiceReference.chat_service_id == chat_service_id)
            .order_by(MultiAgentOrchestration.updated_at.desc())
            .all()
        )
        return [
            {
                "orchestration_id": str(orchestration.id),
                "orchestration_name": orchestration.name,
                "mode": orchestration.mode,
                "agent_key": reference.agent_key,
                "agent_title": reference.agent_title,
                "graph_version_id": str(reference.graph_version_id) if reference.graph_version_id else "",
                "chat_service_config_id": (
                    str(reference.chat_service_config_id) if reference.chat_service_config_id else ""
                ),
                "config_fingerprint": reference.config_fingerprint,
            }
            for reference, orchestration in rows
        ]

    def get_agent_orchestration_lock_payload(self, chat_service_id: UUID) -> dict[str, Any]:
        references = self.get_agent_orchestration_references(chat_service_id)
        return {
            "is_agent_orchestration_locked": bool(references),
            "agent_orchestration_reference_count": len(references),
            "agent_orchestration_references": references,
        }

    def ensure_chat_service_not_referenced(self, chat_service_id: UUID, action: str = "修改") -> None:
        """被有效 Agent 编排引用时拒绝任何会改变服务执行身份的操作。"""
        lock_payload = self.get_agent_orchestration_lock_payload(chat_service_id)
        if not lock_payload["is_agent_orchestration_locked"]:
            return
        raise FailException(
            f"该对话服务已被 Agent 编排引用，无法{action}。如需调整，请先复制对话服务。",
            data={
                "error_type": "chat_service_referenced_by_agent_orchestration",
                **lock_payload,
            },
        )

    def get_published_execution_identity(
            self,
            chat_service_id: UUID,
            account: Account,
    ) -> dict[str, Any]:
        """获取编排绑定所需的发布配置身份与稳定指纹。"""
        app = self.get_chat_service(chat_service_id, account)
        if app.status != ChatServiceStatus.PUBLISHED or not app.chat_service_config_id or not app.chat_service_config:
            raise ValidateErrorException(f"对话服务[{app.name}]尚未发布，不能绑定到 Agent 编排")
        config = app.chat_service_config
        fingerprint_payload = {
            field: getattr(config, field)
            for field in (
                "model_config",
                "dialog_round",
                "agents_hash",
                "prompt_reference",
                "tools",
                "workflows",
                "retrieval_config",
                "long_term_memory",
                "opening_statement",
                "opening_questions",
                "speech_to_text",
                "text_to_speech",
                "suggested_after_answer",
                "review_config",
                "skill_reference_mode",
                "skill_references",
            )
        }
        fingerprint_payload["datasets"] = sorted([
            str(join.dataset_id)
            for join in self.db.session.query(ChatServiceDatasetJoin).filter(
                ChatServiceDatasetJoin.chat_service_id == app.id,
            ).all()
        ])
        fingerprint = hashlib.sha256(
            json.dumps(fingerprint_payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        return {
            "chat_service_id": str(app.id),
            "chat_service_name": app.name,
            "chat_service_status": str(getattr(app.status, "value", app.status)),
            "chat_service_config_id": str(app.chat_service_config_id),
            "config_fingerprint": fingerprint,
        }

    def get_chat_services_with_page(self, req: GetChatServicesWithPageReq, account: Account) -> tuple[list[ChatService], Paginator]:
        """根据传递的分页参数获取当前登录账号下的应用分页列表数据"""
        # 1.构建分页器
        paginator = Paginator(db=self.db, req=req)

        # 2.构建筛选条件
        filters = [ChatService.account_id == account.id]
        if req.search_word.data:
            filters.append(ChatService.name.ilike(f"%{req.search_word.data}%"))
        if req.status.data:
            filters.append(ChatService.status == req.status.data)

        # 3.执行分页操作
        apps = paginator.paginate(
            self.db.session.query(ChatService).filter(*filters).order_by(desc("created_at"))
        )

        return apps, paginator

    def get_draft_chat_service_config(self, chat_service_id: UUID, account: Account) -> dict[str, Any]:
        """根据传递的对话式服务 ID，获取指定的对话式服务草稿配置信息"""
        app = self.get_chat_service(chat_service_id, account)
        config = self.chat_service_config_service.get_draft_chat_service_config(app)
        # AGENTS.md is the user-facing source of truth; preset_prompt remains
        # only in this response during the one-time migration window.
        config["agents_markdown"] = self.chat_service_memory_service.read_agents(app.id, account)
        return config

    def update_draft_chat_service_config(
            self,
            chat_service_id: UUID,
            draft_chat_service_config: dict[str, Any],
            account: Account,
    ) -> ChatServiceConfigVersion:
        """根据传递的对话式服务 ID+草稿配置修改指定对话式服务的最新草稿"""
        # 1.获取对话式服务信息并校验
        app = self.get_chat_service(chat_service_id, account)
        self.ensure_chat_service_not_referenced(app.id, "修改")

        # 2.校验传递的草稿配置信息
        draft_chat_service_config = self._validate_draft_chat_service_config(draft_chat_service_config, account)

        # 3.获取当前对话式服务的最新草稿信息
        draft_chat_service_config_record = app.draft_chat_service_config
        if app.status == ChatServiceStatus.PUBLISHED and any(
            key in draft_chat_service_config
            and getattr(draft_chat_service_config_record, key, None) != draft_chat_service_config[key]
            for key in ("skill_reference_mode", "skill_references", "long_term_memory")
        ):
            self.update(app, status=ChatServiceStatus.DRAFT, chat_service_config_id=None)
        self.update(
            draft_chat_service_config_record,
            # todo:由于目前使用server_onupdate，所以该字段暂时需要手动传递
            updated_at=datetime.now(),
            **draft_chat_service_config,
        )

        return draft_chat_service_config_record

    def publish_draft_chat_service_config(self, chat_service_id: UUID, account: Account) -> ChatService:
        """根据传递的对话式服务 ID+账号，发布/更新指定的对话式服务草稿配置为运行时配置"""
        # 1.获取对话式服务的信息以及草稿信息
        app = self.get_chat_service(chat_service_id, account)
        self.ensure_chat_service_not_referenced(app.id, "发布或更新")
        draft_chat_service_config = self.get_draft_chat_service_config(chat_service_id, account)
        agents_markdown = draft_chat_service_config.get("agents_markdown", "")
        agents_hash = hashlib.sha256(agents_markdown.encode("utf-8")).hexdigest()

        # 2.创建对话式服务运行配置（在这里暂时不删除历史的运行配置）
        chat_service_config = self.create(
            ChatServiceConfig,
            chat_service_id=chat_service_id,
            model_config=draft_chat_service_config["model_config"],
            dialog_round=draft_chat_service_config["dialog_round"],
            preset_prompt=draft_chat_service_config["preset_prompt"],
            agents_hash=agents_hash,
            prompt_reference=draft_chat_service_config["prompt_reference"],
            tools=[
                {
                    "type": tool["type"],
                    "provider_id": tool["provider"]["id"],
                    "tool_id": tool["tool"]["name"],
                    "params": tool["tool"]["params"],
                }
                for tool in draft_chat_service_config["tools"]
            ],
            workflows=[workflow["id"] for workflow in draft_chat_service_config["workflows"]],
            retrieval_config=draft_chat_service_config["retrieval_config"],
            long_term_memory=draft_chat_service_config["long_term_memory"],
            opening_statement=draft_chat_service_config["opening_statement"],
            opening_questions=draft_chat_service_config["opening_questions"],
            speech_to_text=draft_chat_service_config["speech_to_text"],
            text_to_speech=draft_chat_service_config["text_to_speech"],
            suggested_after_answer=draft_chat_service_config["suggested_after_answer"],
            review_config=draft_chat_service_config["review_config"],
            skill_reference_mode=draft_chat_service_config.get("skill_reference_mode", "auto"),
            skill_references=draft_chat_service_config.get("skill_references", []),
        )

        # 3.更新对话式服务关联的运行时配置以及状态
        self.update(app, chat_service_config_id=chat_service_config.id, status=ChatServiceStatus.PUBLISHED)

        # 4.先删除原有的知识库关联记录
        with self.db.auto_commit():
            self.db.session.query(ChatServiceDatasetJoin).filter(
                ChatServiceDatasetJoin.chat_service_id == chat_service_id,
            ).delete()

        # 5.新增新的知识库关联记录
        for dataset in draft_chat_service_config["datasets"]:
            self.create(ChatServiceDatasetJoin, chat_service_id=chat_service_id, dataset_id=dataset["id"])

        # 6.获取应用草稿记录，并移除id、version、config_type、updated_at、created_at字段
        draft_chat_service_config_copy = app.draft_chat_service_config.__dict__.copy()
        # _sa_instance_state是sqlalchemy的内部字段，需要移除
        remove_fields(
            draft_chat_service_config_copy,
            ["id", "version", "config_type", "updated_at", "created_at", "_sa_instance_state"],
        )

        # 7.获取当前最大的发布版本
        max_version = self.db.session.query(func.coalesce(func.max(ChatServiceConfigVersion.version), 0)).filter(
            ChatServiceConfigVersion.chat_service_id == chat_service_id,
            ChatServiceConfigVersion.config_type == ChatServiceConfigType.PUBLISHED,
        ).scalar()

        # 8.新增发布历史配置
        self.create(
            ChatServiceConfigVersion,
            version=max_version + 1,
            config_type=ChatServiceConfigType.PUBLISHED,
            **draft_chat_service_config_copy,
        )

        return app

    def cancel_publish_chat_service_config(self, chat_service_id: UUID, account: Account) -> ChatService:
        """根据传递的对话式服务 ID+账号，取消发布指定的对话式服务配置"""
        # 1.获取对话式服务信息并校验权限
        app = self.get_chat_service(chat_service_id, account)
        self.ensure_chat_service_not_referenced(app.id, "取消发布")

        # 2.检测下当前对话式服务的状态是否为已发布
        if app.status != ChatServiceStatus.PUBLISHED:
            raise FailException("当前对话式服务未发布，请核实后重试")

        # 3.修改账号的发布状态，并清空关联配置id
        self.update(app, status=ChatServiceStatus.DRAFT, chat_service_config_id=None)

        # 4.删除对话式服务关联的知识库信息
        with self.db.auto_commit():
            self.db.session.query(ChatServiceDatasetJoin).filter(
                ChatServiceDatasetJoin.chat_service_id == chat_service_id,
            ).delete()

        return app

    def get_publish_histories_with_page(
            self,
            chat_service_id: UUID,
            req: GetPublishHistoriesWithPageReq,
            account: Account
    ) -> tuple[list[ChatServiceConfigVersion], Paginator]:
        """根据传递的对话式服务 ID+请求数据，获取指定对话式服务的发布历史配置列表信息"""
        # 1.获取对话式服务信息并校验权限
        self.get_chat_service(chat_service_id, account)

        # 2.构建分页器
        paginator = Paginator(db=self.db, req=req)

        # 3.执行分页并获取数据
        chat_service_config_versions = paginator.paginate(
            self.db.session.query(ChatServiceConfigVersion).filter(
                ChatServiceConfigVersion.chat_service_id == chat_service_id,
                ChatServiceConfigVersion.config_type == ChatServiceConfigType.PUBLISHED,
            ).order_by(desc("version"))
        )
        self._attach_publish_history_resource_details(chat_service_config_versions, account)

        return chat_service_config_versions, paginator

    def _attach_publish_history_resource_details(
            self,
            chat_service_config_versions: list[ChatServiceConfigVersion],
            account: Account,
    ) -> None:
        """为发布历史补充资源展示快照，不改变历史原始配置。"""
        dataset_ids: set[str] = set()
        workflow_ids: set[str] = set()
        for version in chat_service_config_versions:
            dataset_ids.update(self._extract_uuid_strings(version.datasets or []))
            workflow_ids.update(self._extract_uuid_strings(version.workflows or []))

        datasets = {
            str(dataset.id): dataset for dataset in self.db.session.query(Dataset).filter(
                Dataset.id.in_(dataset_ids),
                Dataset.account_id == account.id,
            ).all()
        } if dataset_ids else {}
        workflows = {
            str(workflow.id): workflow for workflow in self.db.session.query(Workflow).filter(
                Workflow.id.in_(workflow_ids),
                Workflow.account_id == account.id,
            ).all()
        } if workflow_ids else {}

        for version in chat_service_config_versions:
            version.resource_details = {
                "datasets": [
                    self._build_dataset_history_detail(dataset_item, datasets)
                    for dataset_item in (version.datasets or [])
                ],
                "workflows": [
                    self._build_workflow_history_detail(workflow_item, workflows)
                    for workflow_item in (version.workflows or [])
                ],
                "tools": [
                    self._build_tool_history_detail(tool_item, account)
                    for tool_item in (version.tools or [])
                ],
            }

    def _extract_uuid_strings(self, values: list[Any]) -> set[str]:
        ids: set[str] = set()
        for value in values:
            value_id = value.get("id") if isinstance(value, dict) else value
            if isinstance(value_id, UUID):
                ids.add(str(value_id))
                continue
            if not isinstance(value_id, str):
                continue
            try:
                ids.add(str(UUID(value_id)))
            except Exception:
                continue
        return ids

    def _build_dataset_history_detail(self, dataset_item: Any, datasets: dict[str, Dataset]) -> dict[str, Any]:
        dataset_id = dataset_item.get("id") if isinstance(dataset_item, dict) else dataset_item
        dataset = datasets.get(str(dataset_id))
        if dataset:
            return {
                "id": str(dataset.id),
                "name": dataset.name,
                "description": dataset.description,
                "icon": dataset.icon,
                "status": "available",
                "route_name": "space-datasets-documents-list",
                "route_params": {"dataset_id": str(dataset.id)},
            }
        if isinstance(dataset_item, dict):
            return {
                "id": str(dataset_item.get("id", "")),
                "name": dataset_item.get("name") or "已删除知识库",
                "description": dataset_item.get("description", ""),
                "icon": dataset_item.get("icon", ""),
                "status": "missing",
            }
        return {
            "id": str(dataset_id or ""),
            "name": "已删除知识库",
            "description": "该发布版本记录的知识库已不存在或无权限访问",
            "icon": "",
            "status": "missing",
        }

    def _build_workflow_history_detail(self, workflow_item: Any, workflows: dict[str, Workflow]) -> dict[str, Any]:
        workflow_id = workflow_item.get("id") if isinstance(workflow_item, dict) else workflow_item
        workflow = workflows.get(str(workflow_id))
        if workflow:
            return {
                "id": str(workflow.id),
                "name": workflow.name,
                "description": workflow.description,
                "icon": workflow.icon,
                "status": "available",
                "route_name": "space-workflows-detail",
                "route_params": {"workflow_id": str(workflow.id)},
            }
        if isinstance(workflow_item, dict):
            return {
                "id": str(workflow_item.get("id", "")),
                "name": workflow_item.get("name") or "已删除工作流",
                "description": workflow_item.get("description", ""),
                "icon": workflow_item.get("icon", ""),
                "status": "missing",
            }
        return {
            "id": str(workflow_id or ""),
            "name": "已删除工作流",
            "description": "该发布版本记录的工作流已不存在或无权限访问",
            "icon": "",
            "status": "missing",
        }

    def _build_tool_history_detail(self, tool_item: Any, account: Account) -> dict[str, Any]:
        if not isinstance(tool_item, dict):
            return {
                "id": str(tool_item or ""),
                "name": "已删除工具",
                "description": "该发布版本记录的工具已不存在或无权限访问",
                "type": "",
                "status": "missing",
            }

        tool_type = tool_item.get("type", "")
        provider_id = tool_item.get("provider_id") or tool_item.get("provider", {}).get("id", "")
        tool_id = (
            tool_item.get("tool_id")
            or tool_item.get("tool", {}).get("id")
            or tool_item.get("tool", {}).get("name", "")
        )
        params = tool_item.get("params") or tool_item.get("tool", {}).get("params") or {}

        if tool_type == "builtin_tool":
            provider = self.builtin_provider_manager.get_provider(provider_id)
            tool_entity = provider.get_tool_entity(tool_id) if provider else None
            if provider and tool_entity:
                return {
                    "id": f"{provider_id}:{tool_id}",
                    "name": tool_entity.label or tool_entity.name,
                    "description": tool_entity.description,
                    "type": tool_type,
                    "provider_id": provider_id,
                    "provider_name": provider.provider_entity.label or provider.provider_entity.name,
                    "tool_id": tool_id,
                    "params": params,
                    "status": "available",
                    "route_name": "store-tools-list",
                }
        elif tool_type == "provider_tool":
            provider = self.db.session.query(ToolProvider).filter(
                ToolProvider.id == provider_id,
                ToolProvider.account_id == account.id,
            ).one_or_none()
            provider_tool = self.db.session.query(Tool).filter(
                Tool.id == tool_id,
                Tool.provider_id == provider_id,
                Tool.account_id == account.id,
            ).one_or_none()
            if provider_tool:
                return {
                    "id": str(provider_tool.id),
                    "name": provider_tool.name,
                    "description": provider_tool.description,
                    "type": tool_type,
                    "provider_id": str(provider_id),
                    "provider_name": provider.name if provider else "",
                    "tool_id": str(provider_tool.id),
                    "params": params,
                    "status": "available" if provider_tool.enabled and provider_tool.status == "active" else provider_tool.status,
                    "route_name": "space-tools-list",
                    "route_query": {"create_type": "mcp_tool" if provider_tool.source_type == "mcp" else "tool"},
                }
        elif tool_type == "api_tool":
            api_tool = self.db.session.query(ApiTool).filter(
                ApiTool.provider_id == provider_id,
                ApiTool.name == tool_id,
                ApiTool.account_id == account.id,
            ).one_or_none()
            api_provider = self.db.session.query(ApiToolProvider).filter(
                ApiToolProvider.id == provider_id,
                ApiToolProvider.account_id == account.id,
            ).one_or_none()
            if api_tool:
                return {
                    "id": str(api_tool.id),
                    "name": api_tool.name,
                    "description": api_tool.description,
                    "type": tool_type,
                    "provider_id": str(provider_id),
                    "provider_name": api_provider.name if api_provider else "",
                    "tool_id": tool_id,
                    "params": params,
                    "status": "available",
                    "route_name": "space-tools-list",
                    "route_query": {"create_type": "tool"},
                }
        elif tool_type == "mcp_tool":
            mcp_tool = self.db.session.query(McpTool).filter(
                McpTool.provider_id == provider_id,
                McpTool.name == tool_id,
                McpTool.account_id == account.id,
            ).one_or_none()
            mcp_provider = self.db.session.query(McpToolProvider).filter(
                McpToolProvider.id == provider_id,
                McpToolProvider.account_id == account.id,
            ).one_or_none()
            if mcp_tool:
                return {
                    "id": str(mcp_tool.id),
                    "name": mcp_tool.name,
                    "description": mcp_tool.description,
                    "type": tool_type,
                    "provider_id": str(provider_id),
                    "provider_name": mcp_provider.name if mcp_provider else "",
                    "tool_id": tool_id,
                    "params": params,
                    "status": "available",
                    "route_name": "space-tools-list",
                    "route_query": {"create_type": "mcp_tool"},
                }

        raw_tool = tool_item.get("tool") if isinstance(tool_item.get("tool"), dict) else {}
        raw_provider = tool_item.get("provider") if isinstance(tool_item.get("provider"), dict) else {}
        return {
            "id": f"{provider_id}:{tool_id}" if provider_id or tool_id else "",
            "name": raw_tool.get("label") or raw_tool.get("name") or "已删除工具",
            "description": raw_tool.get("description") or "该发布版本记录的工具已不存在或无权限访问",
            "type": tool_type,
            "provider_id": str(provider_id),
            "provider_name": raw_provider.get("label") or raw_provider.get("name") or "",
            "tool_id": str(tool_id),
            "params": params,
            "status": "missing",
        }

    def fallback_history_to_draft(
            self,
            chat_service_id: UUID,
            chat_service_config_version_id: UUID,
            account: Account,
    ) -> ChatServiceConfigVersion:
        """根据传递的对话式服务 ID、历史配置版本id、账号信息，回退特定配置到草稿"""
        # 1.校验应用权限并获取信息
        app = self.get_chat_service(chat_service_id, account)
        self.ensure_chat_service_not_referenced(app.id, "回退配置")

        # 2.查询指定的历史版本配置id
        chat_service_config_version = self.get(ChatServiceConfigVersion, chat_service_config_version_id)
        if not chat_service_config_version:
            raise NotFoundException("该历史版本配置不存在，请核实后重试")

        # 3.校验历史版本配置信息（剔除已删除的工具、知识库、工作流）
        draft_chat_service_config_dict = chat_service_config_version.__dict__.copy()
        remove_fields(
            draft_chat_service_config_dict,
            ["id", "chat_service_id", "version", "config_type", "updated_at", "created_at", "_sa_instance_state"],
        )

        # 4.校验历史版本配置信息
        draft_chat_service_config_dict = self._validate_draft_chat_service_config(draft_chat_service_config_dict, account)

        # 5.更新草稿配置信息
        draft_chat_service_config_record = app.draft_chat_service_config
        self.update(
            draft_chat_service_config_record,
            # todo:更新时间补丁信息
            updated_at=datetime.now(),
            **draft_chat_service_config_dict,
        )

        return draft_chat_service_config_record

    def get_debug_conversation_summary(self, chat_service_id: UUID, account: Account) -> str:
        """根据传递的对话式服务 ID+账号获取指定对话式服务的调试会话长期记忆"""
        # 1.获取对话式服务信息并校验权限
        app = self.get_chat_service(chat_service_id, account)

        return self.chat_service_memory_service.read_memory(app.id, account)["content"]

    def update_debug_conversation_summary(self, chat_service_id: UUID, summary: str, account: Account) -> Conversation:
        """根据传递的对话式服务 ID+总结更新指定对话式服务的调试长期记忆"""
        # 1.获取对话式服务信息并校验权限
        app = self.get_chat_service(chat_service_id, account)
        self.chat_service_memory_service.update_memory(app.id, summary, account, source="legacy_api")
        return app.debug_conversation

    def delete_debug_conversation(self, chat_service_id: UUID, account: Account) -> ChatService:
        """根据传递的对话式服务 ID，删除指定的对话式服务调试会话"""
        # 1.获取对话式服务信息并校验权限
        app = self.get_chat_service(chat_service_id, account)
        self.ensure_chat_service_not_referenced(app.id, "清空调试会话")

        # 2.判断是否存在debug_conversation_id这个数据，如果不存在表示没有会话，无需执行任何操作
        if not app.debug_conversation_id:
            return app

        # 3.否则将debug_conversation_id的值重置为None
        self.update(app, debug_conversation_id=None)

        return app

    def run_chat_service_agent_once(
            self,
            chat_service_id: UUID | str | None,
            account: Account,
            query: str,
            *,
            runtime_name: str = "运行时 Agent",
            runtime_prompt: str = "",
            image_urls: list[str] | None = None,
            file_urls: list[str] | None = None,
            use_debug_memory: bool = True,
            require_published: bool = False,
    ) -> dict[str, Any]:
        """同步执行一个平台 Agent，并返回可被编排运行记录消费的结构化结果。"""
        runtime = self.prepare_chat_service_agent_runtime(
            chat_service_id,
            account,
            runtime_name=runtime_name,
            runtime_prompt=runtime_prompt,
            use_debug_memory=use_debug_memory,
            require_published=require_published,
        )
        return self.run_prepared_chat_service_agent_once(
            runtime,
            query,
            image_urls=image_urls,
            file_urls=file_urls,
        )

    def prepare_chat_service_agent_runtime(
            self,
            chat_service_id: UUID | str | None,
            account: Account,
            *,
            runtime_name: str = "运行时 Agent",
            runtime_prompt: str = "",
            use_debug_memory: bool = True,
            require_published: bool = False,
    ) -> dict[str, Any]:
        """在进入并行执行前准备好 Agent，避免工作线程共享数据库会话。"""
        app: ChatService | None = None
        debug_conversation = None
        long_term_memory = ""
        agents_markdown = ""
        memory_protocol = ""
        memory_backend = None

        if chat_service_id:
            app = self.get_chat_service(UUID(str(chat_service_id)), account)
            app_id = cast(UUID, app.id)
            if require_published:
                if app.status != ChatServiceStatus.PUBLISHED or not app.chat_service_config_id:
                    raise ValidateErrorException(f"对话服务[{app.name}]尚未发布，无法参与 Agent 编排运行")
                agent_config_dict = self.chat_service_config_service.get_chat_service_config(app)
            else:
                agent_config_dict = self.get_draft_chat_service_config(app_id, account)
            source_app = {
                "id": str(app_id),
                "name": app.name,
                "description": app.description,
                "status": str(app.status),
            }
            if require_published:
                identity = self.get_published_execution_identity(app_id, account)
                source_app.update({
                    "chat_service_config_id": identity["chat_service_config_id"],
                    "config_fingerprint": identity["config_fingerprint"],
                })
        else:
            agent_config_dict = json.loads(json.dumps(DEFAULT_CHAT_SERVICE_CONFIG, default=str))
            agent_config_dict["model_config"] = self.language_model_service.resolve_model_config_for_account(
                agent_config_dict.get("model_config"),
                cast(UUID, account.id),
            )
            agent_config_dict["preset_prompt"] = runtime_prompt
            agent_config_dict["dialog_round"] = 0
            source_app = {
                "id": "",
                "name": runtime_name,
                "description": "runtime_multi_agent_node",
                "status": "runtime",
            }

        account_id = cast(UUID, account.id)
        model_config = self.language_model_service.resolve_model_config_for_account(
            agent_config_dict.get("model_config", {}), account_id,
        )
        llm = self.language_model_service.load_language_model(model_config)

        if app and use_debug_memory:
            debug_conversation = app.debug_conversation

        tools = self.chat_service_config_service.get_langchain_tools_by_tools_config(
            agent_config_dict.get("tools") or [],
        )
        if agent_config_dict.get("datasets"):
            dataset_retrieval = self.retrieval_service.create_langchain_tool_from_search(
                flask_app=cast(Any, current_app)._get_current_object(),
                dataset_ids=[dataset["id"] for dataset in agent_config_dict["datasets"]],
                account_id=account_id,
                retrival_source=RetrievalSource.APP,
                **(agent_config_dict.get("retrieval_config") or {}),
            )
            tools.append(dataset_retrieval)

        if agent_config_dict.get("workflows"):
            workflow_tools = self.chat_service_config_service.get_langchain_tools_by_workflow_ids(
                [workflow["id"] for workflow in agent_config_dict["workflows"]]
            )
            tools.extend(workflow_tools)

        skill_index, skill_tools = ("", [])
        if app:
            skill_index, skill_tools = self.chat_service_skill_service.runtime_context(
                app.id,
                agent_config_dict.get("skill_reference_mode", "auto"),
                agent_config_dict.get("skill_references") or [],
                require_published=require_published,
            )
            tools.extend(skill_tools)
            agents_markdown, long_term_memory, memory_tools, memory_backend = self.chat_service_memory_service.runtime_context(
                app.id,
                account,
                enabled=(agent_config_dict.get("long_term_memory") or {}).get("enable", False),
                require_published=require_published,
                resource_tools=agent_config_dict.get("tools") or [],
                resource_workflows=agent_config_dict.get("workflows") or [],
                resource_skill_index=skill_index,
            )
            memory_protocol = self.chat_service_memory_service.memory_protocol(
                bool((agent_config_dict.get("long_term_memory") or {}).get("enable", False))
            )
            tools.extend(memory_tools)

        agent = AgentRuntime(
            llm=llm,
            agent_config=AgentConfig(
                user_id=account_id,
                invoke_from=InvokeFrom.DEBUGGER,
                thread_id=str(debug_conversation.id) if app and use_debug_memory else "",
                preset_prompt="",
                agents_markdown=agents_markdown,
                memory_protocol=memory_protocol,
                memory_backend=memory_backend,
                enable_long_term_memory=(agent_config_dict.get("long_term_memory") or {}).get("enable", False),
                skill_index=skill_index,
                tools=tools,
                review_config=agent_config_dict.get("review_config") or DEFAULT_CHAT_SERVICE_CONFIG["review_config"],
            ),
        )
        return {
            "agent": agent,
            "llm": llm,
            "long_term_memory": long_term_memory,
            "source_app": source_app,
        }

    @staticmethod
    def run_prepared_chat_service_agent_once(
            runtime: dict[str, Any],
            query: str,
            *,
            image_urls: list[str] | None = None,
            file_urls: list[str] | None = None,
            event_listener: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """执行已准备的 Agent；该阶段不再读取对话服务配置数据库。

        ``event_listener`` 是编排运行的可选观测钩子。它只镜像 Agent 原有的流事件，
        不修改绑定服务的提示词、工具或结果；未传入时仍沿用原有同步执行路径。
        """
        query = (query or "").strip()
        if not query:
            raise ValidateErrorException("Agent 运行输入不能为空")

        image_urls = image_urls or []
        file_urls = file_urls or []
        agent = runtime["agent"]
        llm = runtime["llm"]
        agent_input = cast(AgentState, {
            "messages": [llm.convert_to_human_message(query, image_urls, file_urls)],
            "long_term_memory": runtime.get("long_term_memory") or "",
        })
        if event_listener is None:
            raw_agent_result = agent.invoke(agent_input)
            agent_result = {
                "status": raw_agent_result.status,
                "answer": raw_agent_result.answer,
                "error": raw_agent_result.error,
                "latency": raw_agent_result.latency,
                "agent_thoughts": raw_agent_result.agent_thoughts,
                "message": raw_agent_result.message,
                "total_token_count": raw_agent_result.total_token_count,
                "total_price": raw_agent_result.total_price,
            }
        else:
            agent_result = ChatServiceService._run_agent_with_event_listener(
                agent,
                agent_input,
                event_listener,
            )

        agent_thoughts = [thought.model_dump(mode="json") for thought in agent_result["agent_thoughts"]]
        skill_usage = [
            thought.get("skill_usage")
            for thought in agent_thoughts
            if thought.get("skill_usage")
        ]
        tool_calls = len([
            thought
            for thought in agent_thoughts
            if thought.get("tool") or thought.get("event") in {QueueEvent.AGENT_ACTION.value, QueueEvent.DATASET_RETRIEVAL.value}
        ])
        raw_status: Any = agent_result["status"]
        status = str(getattr(raw_status, "value", raw_status))
        return {
            "status": status,
            "answer": agent_result["answer"],
            "error": agent_result["error"],
            "latency": agent_result["latency"],
            "agent_thoughts": agent_thoughts,
            "source_app": runtime.get("source_app") or {},
            "message": agent_result["message"],
            "metrics": {
                "tool_calls": tool_calls,
                "skill_calls": len(skill_usage),
                "skills_used": [item for item in skill_usage if item.get("status") == "used"],
                "total_token_count": agent_result["total_token_count"],
                "total_price": agent_result["total_price"],
            },
        }

    @staticmethod
    def _run_agent_with_event_listener(
            agent: Any,
            agent_input: AgentState,
            event_listener: Callable[[dict[str, Any]], None],
    ) -> dict[str, Any]:
        """在保留 BaseAgent.invoke 聚合语义的同时，逐步转发已有 AgentThought。"""
        agent_thoughts: dict[str, AgentThought] = {}
        answer = ""
        status: Any = MessageStatus.NORMAL
        error = ""
        for agent_thought in agent.stream(agent_input):
            thought_data = agent_thought.model_dump(mode="json")
            event_listener(thought_data)
            if agent_thought.event == QueueEvent.PING:
                continue
            event_id = str(agent_thought.id)
            if agent_thought.event == QueueEvent.AGENT_MESSAGE:
                previous = agent_thoughts.get(event_id)
                if previous is None:
                    agent_thoughts[event_id] = agent_thought
                else:
                    agent_thoughts[event_id] = previous.model_copy(update={
                        "thought": previous.thought + agent_thought.thought,
                        "answer": previous.answer + agent_thought.answer,
                        "message": agent_thought.message or previous.message,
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
                answer += agent_thought.answer
                continue
            agent_thoughts[event_id] = agent_thought
            if agent_thought.event in {QueueEvent.STOP, QueueEvent.TIMEOUT, QueueEvent.ERROR}:
                status = agent_thought.event
                error = agent_thought.observation if agent_thought.event == QueueEvent.ERROR else ""

        collected = list(agent_thoughts.values())
        return {
            "status": status,
            "answer": answer,
            "error": error,
            "message": next(
                (thought.message for thought in collected if thought.event == QueueEvent.AGENT_MESSAGE),
                [],
            ),
            "latency": sum(thought.latency for thought in collected),
            "total_token_count": sum(thought.total_token_count for thought in collected),
            "total_price": sum(thought.total_price for thought in collected),
            "agent_thoughts": collected,
        }

    def debug_chat(self, chat_service_id: UUID, req: DebugChatReq, account: Account) -> Generator:
        """根据传递的对话式服务 ID+提问query向特定的应用发起会话调试"""
        # 1.获取对话式服务信息并校验权限
        app = self.get_chat_service(chat_service_id, account)
        self.ensure_chat_service_not_referenced(app.id, "调试")

        # 2.获取对话式服务的最新草稿配置信息
        draft_chat_service_config = self.get_draft_chat_service_config(chat_service_id, account)

        # 3.获取当前对话式服务的调试会话信息
        debug_conversation = app.debug_conversation
        query = req.query.data or ""
        image_urls = req.image_urls.data or []
        file_urls = req.file_urls.data or []

        # 4.新建一条消息记录
        message = self.create(
            Message,
            chat_service_id=chat_service_id,
            conversation_id=debug_conversation.id,
            invoke_from=InvokeFrom.DEBUGGER,
            created_by=account.id,
            query=query,
            image_urls=image_urls,
            file_urls=file_urls,
            status=MessageStatus.NORMAL,
        )

        # 5.从语言模型管理器中加载大语言模型
        model_config = self.language_model_service.resolve_model_config_for_account(
            draft_chat_service_config.get("model_config", {}), cast(UUID, account.id),
        )
        llm = self.language_model_service.load_language_model(model_config)

        # 7.将草稿配置中的tools转换成LangChain工具
        tools = self.chat_service_config_service.get_langchain_tools_by_tools_config(draft_chat_service_config["tools"])

        # 8.检测是否关联了知识库
        if draft_chat_service_config["datasets"]:
            # 9.构建LangChain知识库检索工具
            dataset_retrieval = self.retrieval_service.create_langchain_tool_from_search(
                flask_app=current_app._get_current_object(),
                dataset_ids=[dataset["id"] for dataset in draft_chat_service_config["datasets"]],
                account_id=account.id,
                retrival_source=RetrievalSource.APP,
                **draft_chat_service_config["retrieval_config"],
            )
            tools.append(dataset_retrieval)

        # 10.检测是否关联工作流，如果关联了工作流则将工作流构建成工具添加到tools中
        if draft_chat_service_config["workflows"]:
            workflow_tools = self.chat_service_config_service.get_langchain_tools_by_workflow_ids(
                [workflow["id"] for workflow in draft_chat_service_config["workflows"]]
            )
            tools.extend(workflow_tools)

        skill_index, skill_tools = self.chat_service_skill_service.runtime_context(
            app.id,
            draft_chat_service_config.get("skill_reference_mode", "auto"),
            draft_chat_service_config.get("skill_references") or [],
            require_published=False,
        )
        tools.extend(skill_tools)
        agents_markdown, memory_markdown, memory_tools, memory_backend = self.chat_service_memory_service.runtime_context(
            app.id,
            account,
            enabled=draft_chat_service_config["long_term_memory"]["enable"],
            require_published=False,
            resource_tools=draft_chat_service_config.get("tools") or [],
            resource_workflows=draft_chat_service_config.get("workflows") or [],
            resource_skill_index=skill_index,
        )
        tools.extend(memory_tools)

        # 10.统一使用 LangChain create_agent 的原生 Function Calling 路径。
        agent = AgentRuntime(
            llm=llm,
            agent_config=AgentConfig(
                user_id=account.id,
                invoke_from=InvokeFrom.DEBUGGER,
                thread_id=str(debug_conversation.id),
                preset_prompt="",
                agents_markdown=agents_markdown,
                memory_protocol=self.chat_service_memory_service.memory_protocol(
                    bool(draft_chat_service_config["long_term_memory"]["enable"])
                ),
                memory_backend=memory_backend,
                enable_long_term_memory=draft_chat_service_config["long_term_memory"]["enable"],
                skill_index=skill_index,
                tools=tools,
                review_config=draft_chat_service_config["review_config"],
            ),
        )

        agent_thoughts = {}
        for agent_thought in agent.stream({
            "messages": [llm.convert_to_human_message(query, image_urls, file_urls)],
            "long_term_memory": memory_markdown,
        }):
            # 11.提取thought以及answer
            event_id = str(agent_thought.id)

            # 12.将数据填充到agent_thought，便于存储到数据库服务中
            if agent_thought.event != QueueEvent.PING:
                # 13.除了agent_message数据为叠加，其他均为覆盖
                if agent_thought.event == QueueEvent.AGENT_MESSAGE:
                    if event_id not in agent_thoughts:
                        # 14.初始化智能体消息事件
                        agent_thoughts[event_id] = agent_thought
                    else:
                        # 15.叠加智能体消息
                        agent_thoughts[event_id] = agent_thoughts[event_id].model_copy(update={
                            "thought": agent_thoughts[event_id].thought + agent_thought.thought,
                            # 消息相关数据
                            "message": agent_thought.message,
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
                    # 16.处理其他类型事件的消息
                    agent_thoughts[event_id] = agent_thought
            data = {
                **agent_thought.model_dump(include={
                    "event", "thought", "observation", "tool", "tool_input", "answer",
                    "skill_usage", "total_token_count", "total_price", "latency",
                }),
                "id": event_id,
                "conversation_id": str(debug_conversation.id),
                "message_id": str(message.id),
                "task_id": str(agent_thought.task_id),
            }
            yield f"event: {queue_event_name(agent_thought.event)}\ndata:{json.dumps(data)}\n\n"

        # 22.将消息以及推理过程添加到数据库
        self.conversation_service.save_agent_thoughts(
            account_id=account.id,
            chat_service_id=app.id,
            chat_service_config=draft_chat_service_config,
            conversation_id=debug_conversation.id,
            message_id=message.id,
            agent_thoughts=[agent_thought for agent_thought in agent_thoughts.values()],
        )

    def stop_debug_chat(self, chat_service_id: UUID, task_id: UUID, account: Account) -> None:
        """根据传递的对话式服务 ID+任务id+账号，停止某个对话式服务的调试会话，中断流式事件"""
        # 1.获取对话式服务信息并校验权限
        self.get_chat_service(chat_service_id, account)

        # 2.调用智能体队列管理器停止特定任务
        AgentQueueManager.set_stop_flag(task_id, InvokeFrom.DEBUGGER, account.id)

    def get_debug_conversation_messages_with_page(
            self,
            chat_service_id: UUID,
            req: GetDebugConversationMessagesWithPageReq,
            account: Account
    ) -> tuple[list[Message], Paginator]:
        """根据传递的对话式服务 ID+请求数据，获取调试会话消息列表分页数据"""
        # 1.获取对话式服务信息并校验权限
        app = self.get_chat_service(chat_service_id, account)

        # 2.获取对话式服务的调试会话
        debug_conversation = app.debug_conversation

        # 3.构建分页器并构建游标条件
        paginator = Paginator(db=self.db, req=req)
        filters = []
        if req.created_at.data:
            # 4.将时间戳转换成DateTime
            created_at_datetime = datetime.fromtimestamp(req.created_at.data)
            filters.append(Message.created_at <= created_at_datetime)

        # 5.执行分页并查询数据
        messages = paginator.paginate(
            self.db.session.query(Message).options(joinedload(Message.agent_thoughts)).filter(
                Message.conversation_id == debug_conversation.id,
                Message.status.in_([MessageStatus.STOP, MessageStatus.NORMAL]),
                Message.answer != "",
                *filters,
            ).order_by(desc("created_at"))
        )

        return messages, paginator

    def get_published_config(self, chat_service_id: UUID, account: Account) -> dict[str, Any]:
        """根据传递的对话式服务 ID+账号，获取对话式服务的发布配置"""
        # 1.获取对话式服务信息并校验权限
        app = self.get_chat_service(chat_service_id, account)

        # 2.构建发布配置并返回
        return {
            "web_chat_service": {
                "token": app.token_with_default,
                "status": app.status,
            }
        }

    def regenerate_web_chat_service_token(self, chat_service_id: UUID, account: Account) -> str:
        """根据传递的对话式服务 ID+账号，重新生成WebChatService凭证标识"""
        # 1.获取对话式服务信息并校验权限
        app = self.get_chat_service(chat_service_id, account)
        self.ensure_chat_service_not_referenced(app.id, "重新生成发布凭证")

        # 2.判断应用是否已发布
        if app.status != ChatServiceStatus.PUBLISHED:
            raise FailException("对话式服务未发布，无法生成WebChatService凭证标识")

        # 3.重新生成token并更新数据
        token = generate_random_string(16)
        self.update(app, token=token)

        return token

    def _validate_draft_chat_service_config(self, draft_chat_service_config: dict[str, Any], account: Account) -> dict[str, Any]:
        """校验传递的应用草稿配置信息，返回校验后的数据"""
        # 1.校验上传的草稿配置中对应的字段，至少拥有一个可以更新的配置
        acceptable_fields = [
            "model_config", "dialog_round", "preset_prompt",
            "prompt_reference",
            "tools", "workflows", "datasets", "retrieval_config",
            "long_term_memory", "opening_statement", "opening_questions",
            "speech_to_text", "text_to_speech", "suggested_after_answer", "review_config",
            "skill_reference_mode", "skill_references",
        ]

        # 2.判断传递的草稿配置是否在可接受字段内
        if (
                not draft_chat_service_config
                or not isinstance(draft_chat_service_config, dict)
                or set(draft_chat_service_config.keys()) - set(acceptable_fields)
        ):
            raise ValidateErrorException("草稿配置字段出错，请核实后重试")

        # 3.校验model_config字段，provider/model使用严格校验(出错的时候直接抛出)，parameters使用宽松校验，出错时使用默认值
        if "model_config" in draft_chat_service_config:
            # 3.1 获取模型配置并判断数据是否为字典
            model_config = draft_chat_service_config["model_config"]
            if not isinstance(model_config, dict):
                raise ValidateErrorException("模型配置格式错误，请核实后重试")

            runtime_config_id = model_config.get("runtime_config_id") or model_config.get("config_id")
            if runtime_config_id:
                try:
                    runtime_config = self.db.session.query(UserRuntimeConfig).filter(
                        UserRuntimeConfig.id == UUID(str(runtime_config_id)),
                        UserRuntimeConfig.account_id == account.id,
                        UserRuntimeConfig.config_type == "chat_model",
                    ).one_or_none()
                except ValueError:
                    runtime_config = None

                if not runtime_config:
                    raise ValidateErrorException("用户模型配置不存在或无权限")

                parameters = model_config.get("parameters", {})
                if not isinstance(parameters, dict):
                    parameters = {}
                draft_chat_service_config["model_config"] = {
                    "runtime_config_id": str(runtime_config.id),
                    "account_id": str(account.id),
                    "display_name": runtime_config.display_name,
                    "model": runtime_config.model_name,
                    "provider_style": (runtime_config.extra or {}).get("provider_style", "openai"),
                    "parameters": {
                        "temperature": _coerce_number(parameters.get("temperature"), 0.7, 0, 2),
                        "max_tokens": _coerce_int(parameters.get("max_tokens"), 1024, 1, 128000),
                    },
                }
                model_config = draft_chat_service_config["model_config"]

            # Legacy provider/model branch is retained while runtime_config_id becomes the preferred path.
            elif set(model_config.keys()) != {"provider", "model", "parameters"}:
                raise ValidateErrorException("模型键配置格式错误，请核实后重试")

            # 3.3 判断模型提供者信息是否正确
            elif not model_config["provider"] or not isinstance(model_config["provider"], str):
                raise ValidateErrorException("模型服务提供商类型必须为字符串")
            if not runtime_config_id:
                provider = self.language_model_manager.get_provider(model_config["provider"])
                if not provider:
                    raise ValidateErrorException("该模型服务提供商不存在，请核实后重试")

                # 3.4 判断模型信息是否正确
                if not model_config["model"] or not isinstance(model_config["model"], str):
                    raise ValidateErrorException("模型名字必须是否字符串")
                model_entity = provider.get_model_entity(model_config["model"])
                if not model_entity:
                    raise ValidateErrorException("该服务提供商下不存在该模型，请核实后重试")

                # 3.5 判断传递的parameters是否正确，如果不正确则设置默认值，并剔除多余字段，补全未传递的字段
                parameters = {}
                for parameter in model_entity.parameters:
                    # 3.6 从model_config中获取参数值，如果不存在则设置为默认值
                    parameter_value = model_config["parameters"].get(parameter.name, parameter.default)

                    # 3.7 判断参数是否必填
                    if parameter.required:
                        # 3.8 参数必填，则值不允许为None，如果为None则设置默认值
                        if parameter_value is None:
                            parameter_value = parameter.default
                        else:
                            # 3.9 值非空则校验数据类型是否正确，不正确则设置默认值
                            if get_value_type(parameter_value) != parameter.type.value:
                                parameter_value = parameter.default
                    else:
                        # 3.10 参数非必填，数据非空的情况下需要校验
                        if parameter_value is not None:
                            if get_value_type(parameter_value) != parameter.type.value:
                                parameter_value = parameter.default

                    # 3.11 判断参数是否存在options，如果存在则数值必须在options中选择
                    if parameter.options and parameter_value not in parameter.options:
                        parameter_value = parameter.default

                    # 3.12 参数类型为int/float，如果存在min/max时候需要校验
                    if parameter.type in [ModelParameterType.INT,
                                          ModelParameterType.FLOAT] and parameter_value is not None:
                        # 3.13 校验数值的min/max
                        if (
                                (parameter.min and parameter_value < parameter.min)
                                or (parameter.max and parameter_value > parameter.max)
                        ):
                            parameter_value = parameter.default

                    parameters[parameter.name] = parameter_value

                # 3.13 覆盖Agent配置中的模型配置
                model_config["parameters"] = parameters
                draft_chat_service_config["model_config"] = model_config

        # 4.校验dialog_round上下文轮数，校验数据类型以及范围
        if "dialog_round" in draft_chat_service_config:
            dialog_round = draft_chat_service_config["dialog_round"]
            if not isinstance(dialog_round, int) or not (0 <= dialog_round <= 100):
                raise ValidateErrorException("携带上下文轮数范围为0-100")

        # 5.校验preset_prompt
        if "preset_prompt" in draft_chat_service_config:
            preset_prompt = draft_chat_service_config["preset_prompt"]
            if not isinstance(preset_prompt, str) or len(preset_prompt) > 2000:
                raise ValidateErrorException("人设与回复逻辑必须是字符串，长度在0-2000个字符")

        if "prompt_reference" in draft_chat_service_config:
            prompt_reference, referenced_prompt = self.prompt_service.normalize_reference(
                draft_chat_service_config["prompt_reference"],
                account,
            )
            draft_chat_service_config["prompt_reference"] = prompt_reference
            if prompt_reference.get("enabled"):
                draft_chat_service_config["preset_prompt"] = referenced_prompt

        if "skill_reference_mode" in draft_chat_service_config:
            mode = draft_chat_service_config["skill_reference_mode"]
            if mode not in {"auto", "explicit"}:
                raise ValidateErrorException("Skill 引用模式只支持 auto 或 explicit")
            refs = draft_chat_service_config.get("skill_references", [])
            if not isinstance(refs, list) or len(refs) > 100:
                raise ValidateErrorException("Skill 显式引用列表格式错误")
            for binding_id in refs:
                try:
                    UUID(str(binding_id))
                except Exception as exc:
                    raise ValidateErrorException("Skill 显式引用必须是UUID") from exc
            if len(set(map(str, refs))) != len(refs):
                raise ValidateErrorException("Skill 显式引用不能重复")
            draft_chat_service_config["skill_reference_mode"] = mode
            draft_chat_service_config["skill_references"] = [str(item) for item in refs]

        # 6.校验tools工具
        if "tools" in draft_chat_service_config:
            tools = draft_chat_service_config["tools"]
            validate_tools = []

            # 6.1 tools类型必须为列表，空列表则代表不绑定任何工具
            if not isinstance(tools, list):
                raise ValidateErrorException("工具列表必须是列表型数据")
            # 6.2 tools的长度不能超过5
            if len(tools) > 5:
                raise ValidateErrorException("Agent绑定的工具数不能超过5")
            # 6.3 循环校验工具里的每一个参数
            for tool in tools:
                # 6.4 校验tool非空并且类型为字典
                if not tool or not isinstance(tool, dict):
                    raise ValidateErrorException("绑定插件工具参数出错")
                # 6.5 校验工具的参数是不是type、provider_id、tool_id、params
                if set(tool.keys()) != {"type", "provider_id", "tool_id", "params"}:
                    raise ValidateErrorException("绑定插件工具参数出错")
                # 6.6 外部协议工具统一使用 provider_tool
                if tool["type"] not in ["builtin_tool", "provider_tool"]:
                    raise ValidateErrorException("绑定插件工具参数出错")
                # 6.7 校验provider_id和tool_id
                if (
                        not tool["provider_id"]
                        or not tool["tool_id"]
                        or not isinstance(tool["provider_id"], str)
                        or not isinstance(tool["tool_id"], str)
                ):
                    raise ValidateErrorException("插件提供者或者插件标识参数出错")
                # 6.8 校验params参数，类型为字典
                if not isinstance(tool["params"], dict):
                    raise ValidateErrorException("插件自定义参数格式错误")
                # 6.9 校验对应的工具是否存在
                if tool["type"] == "builtin_tool":
                    builtin_tool = self.builtin_provider_manager.get_tool(tool["provider_id"], tool["tool_id"])
                    if not builtin_tool:
                        continue
                elif tool["type"] == "provider_tool":
                    protocol_tool = self.db.session.query(Tool).filter(
                        Tool.id == tool["tool_id"],
                        Tool.provider_id == tool["provider_id"],
                        Tool.account_id == account.id,
                        Tool.enabled.is_(True),
                        Tool.status == "active",
                    ).one_or_none()
                    if not protocol_tool or not protocol_tool.provider or protocol_tool.provider.status != "active":
                        continue

                validate_tools.append(tool)

            # 6.10 校验绑定的工具是否重复
            check_tools = [f"{tool['provider_id']}_{tool['tool_id']}" for tool in validate_tools]
            if len(set(check_tools)) != len(validate_tools):
                raise ValidateErrorException("绑定插件存在重复")

            # 6.11 重新赋值工具
            draft_chat_service_config["tools"] = validate_tools

        # 7.校验workflow，提取已发布+权限正确的工作流列表进行绑定（更新配置阶段不校验工作流是否可以正常运行）
        if "workflows" in draft_chat_service_config:
            workflows = draft_chat_service_config["workflows"]

            # 7.1 判断workflows是否为列表
            if not isinstance(workflows, list):
                raise ValidateErrorException("绑定工作流列表参数格式错误")
            # 7.2 判断关联的工作流列表是否超过5个
            if len(workflows) > 5:
                raise ValidateErrorException("Agent绑定的工作流数量不能超过5个")
            # 7.3 循环校验工作流的每个参数，类型必须为UUID
            for workflow_id in workflows:
                try:
                    UUID(workflow_id)
                except Exception as _:
                    raise ValidateErrorException("工作流参数必须是UUID")
            # 7.4 判断是否重复关联了工作流
            if len(set(workflows)) != len(workflows):
                raise ValidateErrorException("绑定工作流存在重复")
            # 7.5 校验关联工作流的权限，剔除不属于当前账号，亦或者未发布的工作流
            workflow_records = self.db.session.query(Workflow).filter(
                Workflow.id.in_(workflows),
                Workflow.account_id == account.id,
                Workflow.status == WorkflowStatus.PUBLISHED,
            ).all()
            workflow_sets = set([str(workflow_record.id) for workflow_record in workflow_records])
            draft_chat_service_config["workflows"] = [workflow_id for workflow_id in workflows if workflow_id in workflow_sets]

        # 8.校验datasets知识库列表
        if "datasets" in draft_chat_service_config:
            datasets = draft_chat_service_config["datasets"]

            # 8.1 判断datasets类型是否为列表
            if not isinstance(datasets, list):
                raise ValidateErrorException("绑定知识库列表参数格式错误")
            # 8.2 判断关联的知识库列表是否超过5个
            if len(datasets) > 5:
                raise ValidateErrorException("Agent绑定的知识库数量不能超过5个")
            # 8.3 循环校验知识库的每个参数
            for dataset_id in datasets:
                try:
                    UUID(dataset_id)
                except Exception:
                    raise ValidateErrorException("知识库列表参数必须是UUID")
            # 8.4 判断是否传递了重复的知识库
            if len(set(datasets)) != len(datasets):
                raise ValidateErrorException("绑定知识库存在重复")
            # 8.5 校验绑定的知识库权限，剔除不属于当前账号的知识库
            dataset_records = self.db.session.query(Dataset).filter(
                Dataset.id.in_(datasets),
                Dataset.account_id == account.id,
            ).all()
            dataset_sets = set([str(dataset_record.id) for dataset_record in dataset_records])
            draft_chat_service_config["datasets"] = [dataset_id for dataset_id in datasets if dataset_id in dataset_sets]

        # 9.校验retrieval_config检索配置
        if "retrieval_config" in draft_chat_service_config:
            retrieval_config = draft_chat_service_config["retrieval_config"]

            # 9.1 判断检索配置非空且类型为字典
            if not retrieval_config or not isinstance(retrieval_config, dict):
                raise ValidateErrorException("检索配置格式错误")
            # 9.2 校验检索配置的字段类型
            if set(retrieval_config.keys()) != {"retrieval_strategy", "k", "score"}:
                raise ValidateErrorException("检索配置格式错误")
            # 9.3 校验检索策略是否正确
            if retrieval_config["retrieval_strategy"] not in ["semantic", "full_text", "hybrid"]:
                raise ValidateErrorException("检测策略格式错误")
            # 9.4 校验最大召回数量
            if not isinstance(retrieval_config["k"], int) or not (0 <= retrieval_config["k"] <= 10):
                raise ValidateErrorException("最大召回数量范围为0-10")
            # 9.5 校验得分/最小匹配度
            if not isinstance(retrieval_config["score"], float) or not (0 <= retrieval_config["score"] <= 1):
                raise ValidateErrorException("最小匹配范围为0-1")

        # 10.校验long_term_memory长期记忆配置
        if "long_term_memory" in draft_chat_service_config:
            long_term_memory = draft_chat_service_config["long_term_memory"]

            # 10.1 校验长期记忆格式
            if not long_term_memory or not isinstance(long_term_memory, dict):
                raise ValidateErrorException("长期记忆设置格式错误")
            # 10.2 校验长期记忆属性
            if (
                    set(long_term_memory.keys()) != {"enable"}
                    or not isinstance(long_term_memory["enable"], bool)
            ):
                raise ValidateErrorException("长期记忆设置格式错误")

        # 11.校验opening_statement对话开场白
        if "opening_statement" in draft_chat_service_config:
            opening_statement = draft_chat_service_config["opening_statement"]

            # 11.1 校验对话开场白类型以及长度
            if not isinstance(opening_statement, str) or len(opening_statement) > 2000:
                raise ValidateErrorException("对话开场白的长度范围是0-2000")

        # 12.校验opening_questions开场建议问题列表
        if "opening_questions" in draft_chat_service_config:
            opening_questions = draft_chat_service_config["opening_questions"]

            # 12.1 校验是否为列表，并且长度不超过3
            if not isinstance(opening_questions, list) or len(opening_questions) > 3:
                raise ValidateErrorException("开场建议问题不能超过3个")
            # 12.2 开场建议问题每个元素都是一个字符串
            for opening_question in opening_questions:
                if not isinstance(opening_question, str):
                    raise ValidateErrorException("开场建议问题必须是字符串")

        # 13.校验speech_to_text语音转文本
        if "speech_to_text" in draft_chat_service_config:
            speech_to_text = draft_chat_service_config["speech_to_text"]

            # 13.1 校验语音转文本格式
            if not speech_to_text or not isinstance(speech_to_text, dict):
                raise ValidateErrorException("语音转文本设置格式错误")
            # 13.2 校验语音转文本属性
            if (
                    set(speech_to_text.keys()) != {"enable"}
                    or not isinstance(speech_to_text["enable"], bool)
            ):
                raise ValidateErrorException("语音转文本设置格式错误")

        # 14.校验text_to_speech文本转语音设置
        if "text_to_speech" in draft_chat_service_config:
            text_to_speech = draft_chat_service_config["text_to_speech"]

            # 14.1 校验字典格式
            if not isinstance(text_to_speech, dict):
                raise ValidateErrorException("文本转语音设置格式错误")
            # 14.2 校验字段类型
            if (
                    set(text_to_speech.keys()) != {"enable", "voice", "auto_play"}
                    or not isinstance(text_to_speech["enable"], bool)
                    or text_to_speech["voice"] not in ALLOWED_AUDIO_VOICES
                    or not isinstance(text_to_speech["auto_play"], bool)
            ):
                raise ValidateErrorException("文本转语音设置格式错误")

        # 15.校验回答后生成建议问题
        if "suggested_after_answer" in draft_chat_service_config:
            suggested_after_answer = draft_chat_service_config["suggested_after_answer"]

            # 15.1 校验回答后建议问题格式
            if not suggested_after_answer or not isinstance(suggested_after_answer, dict):
                raise ValidateErrorException("回答后建议问题设置格式错误")
            # 15.2 校验回答后建议问题格式
            if (
                    set(suggested_after_answer.keys()) != {"enable"}
                    or not isinstance(suggested_after_answer["enable"], bool)
            ):
                raise ValidateErrorException("回答后建议问题设置格式错误")

        # 16.校验review_config审核配置
        if "review_config" in draft_chat_service_config:
            review_config = draft_chat_service_config["review_config"]

            # 16.1 校验字段格式，非空
            if not review_config or not isinstance(review_config, dict):
                raise ValidateErrorException("审核配置格式错误")
            # 16.2 校验字段信息
            if set(review_config.keys()) != {"enable", "keywords", "inputs_config", "outputs_config"}:
                raise ValidateErrorException("审核配置格式错误")
            # 16.3 校验enable
            if not isinstance(review_config["enable"], bool):
                raise ValidateErrorException("review.enable格式错误")
            # 16.4 校验keywords
            if (
                    not isinstance(review_config["keywords"], list)
                    or (review_config["enable"] and len(review_config["keywords"]) == 0)
                    or len(review_config["keywords"]) > 100
            ):
                raise ValidateErrorException("review.keywords非空且不能超过100个关键词")
            for keyword in review_config["keywords"]:
                if not isinstance(keyword, str):
                    raise ValidateErrorException("review.keywords敏感词必须是字符串")
            # 16.5 校验inputs_config输入配置
            if (
                    not review_config["inputs_config"]
                    or not isinstance(review_config["inputs_config"], dict)
                    or set(review_config["inputs_config"].keys()) != {"enable", "preset_response"}
                    or not isinstance(review_config["inputs_config"]["enable"], bool)
                    or not isinstance(review_config["inputs_config"]["preset_response"], str)
            ):
                raise ValidateErrorException("review.inputs_config必须是一个字典")
            # 16.6 校验outputs_config输出配置
            if (
                    not review_config["outputs_config"]
                    or not isinstance(review_config["outputs_config"], dict)
                    or set(review_config["outputs_config"].keys()) != {"enable"}
                    or not isinstance(review_config["outputs_config"]["enable"], bool)
            ):
                raise ValidateErrorException("review.outputs_config格式错误")
            # 16.7 在开启审核模块的时候，必须确保inputs_config或者是outputs_config至少有一个是开启的
            if review_config["enable"]:
                if (
                        review_config["inputs_config"]["enable"] is False
                        and review_config["outputs_config"]["enable"] is False
                ):
                    raise ValidateErrorException("输入审核和输出审核至少需要开启一项")

                if (
                        review_config["inputs_config"]["enable"]
                        and review_config["inputs_config"]["preset_response"].strip() == ""
                ):
                    raise ValidateErrorException("输入审核预设响应不能为空")

        return draft_chat_service_config

    def export_chat_service_to_yaml(self, chat_service_id: UUID, account: Account) -> str:
        """导出指定对话式服务为YAML格式

        Args:
            chat_service_id: 对话式服务 ID
            account: 当前账号信息

        Returns:
            str: YAML格式的对话式服务配置
        """
        # 1.获取对话式服务基础信息并校验权限
        app = self.get_chat_service(chat_service_id, account)

        # 2.获取对话式服务配置
        if app.status != ChatServiceStatus.PUBLISHED:
            # 使用草稿配置
            chat_service_config = self.get_draft_chat_service_config(chat_service_id, account)
        else:
            # 使用发布后的配置
            chat_service_config = self.get_draft_chat_service_config(chat_service_id, account)  # 获取草稿也能反映发布配置

        # 3.构建要导出的对话式服务配置
        model_config = chat_service_config.get("model_config", {})
        portable_model_config = {
            "parameters": model_config.get("parameters", {})
            if isinstance(model_config, dict)
            else {},
        }
        yaml_config = {
            "id": str(app.id),
            "category": "chat_service",  # 默认模板分类
            "name": app.name,
            "icon": app.icon,
            "description": app.description,
            # 模型身份属于当前账号运行时配置，不随 YAML 导出，避免跨账号导入
            # 时绑定到创建者本地不存在的 provider/model。
            "model_config": portable_model_config,
            "dialog_round": chat_service_config.get("dialog_round", 0),
            "agents_markdown": self.chat_service_memory_service.read_agents(app.id, account),
            "tools": chat_service_config.get("tools", []),
            "retrieval_config": chat_service_config.get("retrieval_config", {}),
            "long_term_memory": chat_service_config.get("long_term_memory", {"enable": False}),
            "opening_statement": chat_service_config.get("opening_statement", ""),
            "opening_questions": chat_service_config.get("opening_questions", []),
            "speech_to_text": chat_service_config.get("speech_to_text", {"enable": False}),
            "text_to_speech": chat_service_config.get("text_to_speech", {"enable": False, "voice": "echo", "auto_play": False}),
            "suggested_after_answer": chat_service_config.get("suggested_after_answer", {"enable": False}),
            "review_config": chat_service_config.get("review_config", {
                "enable": False,
                "keywords": [],
                "inputs_config": {"enable": False, "preset_response": ""},
                "outputs_config": {"enable": False}
            }),
            "created_at": int(datetime.timestamp(app.created_at)) if app.created_at else int(time.time())
        }

        # 4.转换为YAML格式
        yaml_content = yaml.dump(yaml_config, allow_unicode=True, sort_keys=False)

        return yaml_content

    def import_chat_service_from_yaml(self, yaml_content: str, account: Account) -> ChatService:
        """从YAML文件导入应用

        Args:
            yaml_content: YAML格式的对话式服务配置
            account: 当前账号信息

        Returns:
            ChatService: 导入的对话式服务对象
        """
        try:
            # 1.解析YAML内容为字典
            chat_service_config = yaml.safe_load(yaml_content)

            # 2.提取对话式服务基础信息
            name = chat_service_config.get("name", "")
            icon = chat_service_config.get("icon", "")
            description = chat_service_config.get("description", "")
            imported_model_config = chat_service_config.get("model_config")
            portable_model_config = {
                "parameters": imported_model_config.get("parameters", {})
                if isinstance(imported_model_config, dict)
                else {},
            }
            model_config = self.language_model_service.resolve_model_config_for_account(
                portable_model_config,
                cast(UUID, account.id),
            )

            # 3.防止名称冲突，查询是否存在同名应用
            try:
                check_app = self.db.session.query(ChatService).filter(
                    ChatService.name == name.strip(),
                    ChatService.account_id == account.id,
                ).first()  # 使用first()替代one_or_none()，避免多结果异常
            except Exception as e:
                # 如果查询出现任何异常，默认为存在同名应用
                check_app = True
                import logging
                logging.warning("检查对话式服务名称时出现异常: %(error)s", {"error": str(e)})

            # 如果存在同名应用，为名称添加后缀
            if check_app:
                name = f"{name}_import_{int(time.time())}"

            # 4.创建对话式服务
            with self.db.auto_commit():
                # 创建对话式服务基础信息
                app = ChatService(
                    account_id=account.id,
                    name=name,
                    icon=icon,
                    description=description,
                    status=ChatServiceStatus.DRAFT,
                )
                self.db.session.add(app)
                self.db.session.flush()

                # 创建对话式服务草稿配置
                draft_chat_service_config = ChatServiceConfigVersion(
                    chat_service_id=app.id,
                    version=0,
                    config_type=ChatServiceConfigType.DRAFT,
                    model_config=model_config,
                    dialog_round=chat_service_config.get("dialog_round", 0),
                preset_prompt=chat_service_config.get("preset_prompt", ""),
                    tools=chat_service_config.get("tools", []),
                    retrieval_config=chat_service_config.get("retrieval_config", {}),
                    long_term_memory=chat_service_config.get("long_term_memory", {"enable": False}),
                    opening_statement=chat_service_config.get("opening_statement", ""),
                    opening_questions=chat_service_config.get("opening_questions", []),
                    speech_to_text=chat_service_config.get("speech_to_text", {"enable": False}),
                    text_to_speech=chat_service_config.get("text_to_speech", {"enable": False, "voice": "echo", "auto_play": False}),
                    suggested_after_answer=chat_service_config.get("suggested_after_answer", {"enable": False}),
                    review_config=chat_service_config.get("review_config", {
                        "enable": False,
                        "keywords": [],
                        "inputs_config": {"enable": False, "preset_response": ""},
                        "outputs_config": {"enable": False}
                    }),
                )
                self.db.session.add(draft_chat_service_config)
                self.db.session.flush()

                # 更新对话式服务草稿配置ID
                app.draft_chat_service_config_id = draft_chat_service_config.id

            self.chat_service_memory_service.ensure_workspace(app)
            if isinstance(chat_service_config.get("agents_markdown"), str):
                self.chat_service_memory_service.update_agents(
                    app.id,
                    chat_service_config["agents_markdown"],
                    account,
                )
            return app
        except Exception as e:
            import logging
            logging.exception("导入应用失败: %(error)s", {"error": str(e)})
            raise ValidateErrorException(f"导入应用失败: {str(e)}")
