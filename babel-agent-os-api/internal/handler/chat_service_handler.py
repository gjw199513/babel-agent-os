#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/18 下午6:22
@Author  : Open Source Contributors
@File    : chat_service_handler.py
"""
from dataclasses import dataclass
from uuid import UUID
import datetime
import logging
from io import BytesIO

from flask import request, send_file
from flask_login import login_required, current_user
from injector import inject

from internal.core.language_model import LanguageModelManager
from internal.schema.chat_service_schema import CreateChatServiceReq, GetChatServiceResp, GetPublishHistoriesWithPageReq, \
    GetPublishHistoriesWithPageResp, FallbackHistoryToDraftReq, UpdateDebugConversationSummaryReq, DebugChatReq, \
    GetDebugConversationMessagesWithPageReq, GetDebugConversationMessagesWithPageResp, UpdateChatServiceReq, GetChatServicesWithPageReq, \
    GetChatServicesWithPageResp
from internal.service import ChatServiceService, RetrievalService, ChatServiceMemoryService
from pkg.paginator import PageModel
from pkg.response import validate_error_json, success_json, success_message, compact_generate_response
from internal.exception import ValidateErrorException


@inject
@dataclass
class ChatServiceHandler:
    """对话式服务控制器"""
    chat_service_service: ChatServiceService
    retrieval_service: RetrievalService
    language_model_manager: LanguageModelManager
    chat_service_memory_service: ChatServiceMemoryService

    @login_required
    def create_chat_service(self):
        """调用服务创建新的对话式服务记录"""
        # 1.提取请求并校验
        req = CreateChatServiceReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务创建对话式服务信息
        app = self.chat_service_service.create_chat_service(req, current_user)

        # 3.返回创建成功响应提示
        return success_json({"id": app.id})

    @login_required
    def get_chat_service(self, chat_service_id: UUID):
        """获取指定的对话式服务基础信息"""
        app = self.chat_service_service.get_chat_service(chat_service_id, current_user)
        resp = GetChatServiceResp()
        return success_json({
            **resp.dump(app),
            **self.chat_service_service.get_agent_orchestration_lock_payload(app.id),
        })

    @login_required
    def update_chat_service(self, chat_service_id: UUID):
        """根据传递的信息更新指定的对话式服务"""
        # 1.提取数据并校验
        req = UpdateChatServiceReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务更新数据
        self.chat_service_service.update_chat_service(chat_service_id, current_user, **req.data)

        return success_message("修改对话式服务成功")

    @login_required
    def copy_chat_service(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID快速拷贝该对话式服务"""
        app = self.chat_service_service.copy_chat_service(chat_service_id, current_user)
        return success_json({"id": app.id})

    @login_required
    def delete_chat_service(self, chat_service_id: UUID):
        """根据传递的信息删除指定的对话式服务"""
        self.chat_service_service.delete_chat_service(chat_service_id, current_user)
        return success_message("删除对话式服务成功")

    @login_required
    def get_chat_services_with_page(self):
        """获取当前登录账号的对话式服务分页列表数据"""
        # 1.提取数据并校验
        req = GetChatServicesWithPageReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务获取列表数据以及分页器
        apps, paginator = self.chat_service_service.get_chat_services_with_page(req, current_user)

        # 3.构建响应结构并返回
        resp = GetChatServicesWithPageResp(many=True)

        return success_json(PageModel(list=resp.dump(apps), paginator=paginator))

    @login_required
    def get_draft_chat_service_config(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID获取对话式服务的最新草稿配置"""
        draft_config = self.chat_service_service.get_draft_chat_service_config(chat_service_id, current_user)
        return success_json(draft_config)

    @login_required
    def update_draft_chat_service_config(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID+草稿配置更新对话式服务的最新草稿配置"""
        # 1.获取草稿请求json数据
        draft_chat_service_config = request.get_json(force=True, silent=True) or {}

        # 2.调用服务更新对话式服务的草稿配置
        self.chat_service_service.update_draft_chat_service_config(chat_service_id, draft_chat_service_config, current_user)

        return success_message("更新对话式服务草稿配置成功")

    @login_required
    def publish(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID发布/更新特定的草稿配置信息"""
        self.chat_service_service.publish_draft_chat_service_config(chat_service_id, current_user)
        return success_message("发布/更新对话式服务配置成功")

    @login_required
    def cancel_publish(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID，取消发布指定的对话式服务配置信息"""
        self.chat_service_service.cancel_publish_chat_service_config(chat_service_id, current_user)
        return success_message("取消发布对话式服务配置成功")

    @login_required
    def fallback_history_to_draft(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID+历史配置版本id，退回指定版本到草稿中"""
        # 1.提取数据并校验
        req = FallbackHistoryToDraftReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务回退指定版本到草稿
        self.chat_service_service.fallback_history_to_draft(chat_service_id, req.chat_service_config_version_id.data, current_user)

        return success_message("回退历史配置至草稿成功")

    @login_required
    def get_publish_histories_with_page(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID，获取对话式服务发布历史列表"""
        # 1.获取请求数据并校验
        req = GetPublishHistoriesWithPageReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务获取分页列表数据
        chat_service_config_versions, paginator = self.chat_service_service.get_publish_histories_with_page(chat_service_id, req, current_user)

        # 3.创建响应结构并返回
        resp = GetPublishHistoriesWithPageResp(many=True)

        return success_json(PageModel(list=resp.dump(chat_service_config_versions), paginator=paginator))

    @login_required
    def get_debug_conversation_summary(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID获取调试会话长期记忆"""
        summary = self.chat_service_service.get_debug_conversation_summary(chat_service_id, current_user)
        return success_json({"summary": summary})

    @login_required
    def get_agents_markdown(self, chat_service_id: UUID):
        """获取当前对话服务的 AGENTS.md。"""
        return success_json({
            "filename": "AGENTS.md",
            "content": self.chat_service_memory_service.read_agents(chat_service_id, current_user),
        })

    @login_required
    def update_agents_markdown(self, chat_service_id: UUID):
        payload = request.get_json(force=True, silent=True) or {}
        result = self.chat_service_memory_service.update_agents(
            chat_service_id,
            payload.get("content", ""),
            current_user,
        )
        return success_json(result)

    @login_required
    def get_memory_markdown(self, chat_service_id: UUID):
        result = self.chat_service_memory_service.read_memory(chat_service_id, current_user)
        return success_json({"filename": "MEMORY.md", **result})

    @login_required
    def update_memory_markdown(self, chat_service_id: UUID):
        payload = request.get_json(force=True, silent=True) or {}
        result = self.chat_service_memory_service.update_memory(
            chat_service_id,
            payload.get("content", ""),
            current_user,
        )
        return success_json(result)

    @login_required
    def clear_memory_markdown(self, chat_service_id: UUID):
        return success_json(self.chat_service_memory_service.clear_memory(chat_service_id, current_user))

    @login_required
    def update_debug_conversation_summary(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID+摘要信息更新调试会话长期记忆"""
        # 1.提取数据并校验
        req = UpdateDebugConversationSummaryReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务更新调试会话长期记忆
        self.chat_service_service.update_debug_conversation_summary(chat_service_id, req.summary.data, current_user)

        return success_message("更新对话式服务长期记忆成功")

    @login_required
    def delete_debug_conversation(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID，清空该对话式服务的调试会话记录"""
        self.chat_service_service.delete_debug_conversation(chat_service_id, current_user)
        return success_message("清空对话式服务调试会话记录成功")

    @login_required
    def debug_chat(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID+query，发起调试对话"""
        # 1.提取数据并校验数据
        req = DebugChatReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务发起会话调试
        response = self.chat_service_service.debug_chat(chat_service_id, req, current_user)

        return compact_generate_response(response)

    @login_required
    def stop_debug_chat(self, chat_service_id: UUID, task_id: UUID):
        """根据传递的对话式服务 ID+任务id停止某个对话式服务的指定调试会话"""
        self.chat_service_service.stop_debug_chat(chat_service_id, task_id, current_user)
        return success_message("停止对话式服务调试会话成功")

    @login_required
    def get_debug_conversation_messages_with_page(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID，获取该对话式服务的调试会话分页列表记录"""
        # 1.提取请求并校验数据
        req = GetDebugConversationMessagesWithPageReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务获取数据
        messages, paginator = self.chat_service_service.get_debug_conversation_messages_with_page(chat_service_id, req, current_user)

        # 3.创建响应结构
        resp = GetDebugConversationMessagesWithPageResp(many=True)

        return success_json(PageModel(list=resp.dump(messages), paginator=paginator))

    @login_required
    def get_published_config(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID获取对话式服务的发布配置信息"""
        published_config = self.chat_service_service.get_published_config(chat_service_id, current_user)
        return success_json(published_config)

    @login_required
    def regenerate_web_chat_service_token(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID重新生成WebChatService凭证标识"""
        token = self.chat_service_service.regenerate_web_chat_service_token(chat_service_id, current_user)
        return success_json({"token": token})

    @login_required
    def ping(self):
        return success_json({
            "pong": 'success',
        })

    @login_required
    def export_chat_service_yaml(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID导出应用YAML配置"""
        # 1.调用服务获取应用YAML
        yaml_content = self.chat_service_service.export_chat_service_to_yaml(chat_service_id, current_user)

        # 2.获取应用基本信息用于文件命名
        app = self.chat_service_service.get_chat_service(chat_service_id, current_user)

        # 3.生成带时间戳的文件名（格式：对话式服务名称_年月日时分秒.yaml）
        timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"{app.name}_{timestamp}.yaml"

        # 4.记录日志，方便调试
        logging.info(f"导出应用文件名: {filename}")

        # 5.使用BytesIO创建内存文件
        yaml_io = BytesIO(yaml_content.encode('utf-8'))

        # 6.自定义响应，确保中文文件名能正确传递
        response = send_file(
            yaml_io,
            mimetype='application/x-yaml',
            as_attachment=True,
            download_name=filename
        )

        return response

    @login_required
    def import_chat_service_yaml(self):
        """导入应用YAML文件"""
        # 1.检查文件是否被上传
        if 'file' not in request.files:
            return validate_error_json({'file': '请上传YAML文件'})

        file = request.files['file']

        # 2.检查文件类型
        if not file.filename or not file.filename.endswith(('.yaml', '.yml')):
            return validate_error_json({'file': '请上传有效的YAML文件(.yaml或.yml)'})

        # 3.读取文件内容
        try:
            yaml_content = file.read().decode('utf-8')
        except UnicodeDecodeError:
            return validate_error_json({'file': '无法解析文件内容，请确保文件编码为UTF-8'})

        # 4.调用服务导入应用
        try:
            app = self.chat_service_service.import_chat_service_from_yaml(yaml_content, current_user)
            return success_json({"id": app.id})
        except ValidateErrorException as e:
            return validate_error_json({'file': str(e)})
        except Exception as e:
            return validate_error_json({'file': f'导入失败: {str(e)}'})
