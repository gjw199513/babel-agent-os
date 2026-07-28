#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/18 下午6:24
@Author  : Open Source Contributors
@File    : router.py
"""

from dataclasses import dataclass

from flask import Flask, Blueprint
from injector import inject

from internal.handler import (
    ChatServiceHandler,
    BuiltinToolHandler,
    ApiToolHandler,
    McpToolHandler,
    UploadFileHandler,
    DatasetHandler,
    DocumentHandler,
    SegmentHandler,
    OAuthHandler,
    AccountHandler,
    AuthHandler,
    AIHandler,
    ApiKeyHandler,
    OpenAPIHandler,
    BuiltinChatServiceHandler,
    WorkflowHandler,
    LanguageModelHandler,
    AssistantAgentHandler,
    AnalysisHandler,
    WebChatServiceHandler,
    ConversationHandler,
    AudioHandler,
    PlatformHandler,
    PromptHandler,
    SkillHandler,
    RuntimeHandler,
    UserConfigurationHandler,
    FileArtifactHandler,
    SpecToGraphHandler,
    CodeFirstProjectHandler,
    WechatHandler,
    BuiltinWorkflowHandler,
    StructuredServiceHandler,
    DataAssetHandler,
    ChatServiceSkillHandler,
    WorkbenchHandler,
    ToolHandler,
    CLIHandler,
    OfficialPackageHandler,
)
from internal.core.agentic_projects.http import register_agentic_project_routes


@inject
@dataclass
class Router:
    """路由"""
    chat_service_handler: ChatServiceHandler
    builtin_tool_handler: BuiltinToolHandler
    api_tool_handler: ApiToolHandler
    mcp_tool_handler: McpToolHandler
    upload_file_handler: UploadFileHandler
    dataset_handler: DatasetHandler
    document_handler: DocumentHandler
    segment_handler: SegmentHandler
    oauth_handler: OAuthHandler
    account_handler: AccountHandler
    auth_handler: AuthHandler
    ai_handler: AIHandler
    api_key_handler: ApiKeyHandler
    openapi_handler: OpenAPIHandler
    builtin_chat_service_handler: BuiltinChatServiceHandler
    workflow_handler: WorkflowHandler
    language_model_handler: LanguageModelHandler
    assistant_agent_handler: AssistantAgentHandler
    analysis_handler: AnalysisHandler
    web_chat_service_handler: WebChatServiceHandler
    conversation_handler: ConversationHandler
    audio_handler: AudioHandler
    platform_handler: PlatformHandler
    prompt_handler: PromptHandler
    skill_handler: SkillHandler
    runtime_handler: RuntimeHandler
    user_configuration_handler: UserConfigurationHandler
    file_artifact_handler: FileArtifactHandler
    spec_to_graph_handler: SpecToGraphHandler
    code_first_project_handler: CodeFirstProjectHandler
    wechat_handler: WechatHandler
    builtin_workflow_handler: BuiltinWorkflowHandler
    structured_service_handler: StructuredServiceHandler
    data_asset_handler: DataAssetHandler
    chat_service_skill_handler: ChatServiceSkillHandler
    workbench_handler: WorkbenchHandler
    tool_handler: ToolHandler
    cli_handler: CLIHandler
    official_package_handler: OfficialPackageHandler

    def register_router(self, app: Flask):
        """注册路由"""
        register_agentic_project_routes(app)
        # 1.创建一个蓝图
        bp = Blueprint("babel-agent-os", __name__, url_prefix="")
        openapi_bp = Blueprint("openapi", __name__, url_prefix="")

        # 2.将url与对应的控制器方法做绑定
        bp.add_url_rule("/ping", view_func=self.chat_service_handler.ping)
        bp.add_url_rule("/data-assets", endpoint="data_asset_list", view_func=self.data_asset_handler.list_assets)
        bp.add_url_rule("/data-assets/append", endpoint="data_asset_append", methods=["POST"], view_func=self.data_asset_handler.append_rows)
        bp.add_url_rule("/data-assets/<uuid:asset_id>", endpoint="data_asset_get", view_func=self.data_asset_handler.get_asset)
        bp.add_url_rule("/data-assets/<uuid:asset_id>/rows", endpoint="data_asset_rows", view_func=self.data_asset_handler.get_rows)
        bp.add_url_rule("/data-assets/<uuid:asset_id>/references", endpoint="data_asset_references", view_func=self.data_asset_handler.get_references)
        bp.add_url_rule("/data-assets/<uuid:asset_id>/rows", endpoint="data_asset_row_create", methods=["POST"], view_func=self.data_asset_handler.create_row)
        bp.add_url_rule("/data-assets/<uuid:asset_id>/rows/<string:row_id>", endpoint="data_asset_row_update", methods=["PATCH"], view_func=self.data_asset_handler.update_row)
        bp.add_url_rule("/data-assets/<uuid:asset_id>/rows/<string:row_id>", endpoint="data_asset_row_delete", methods=["DELETE"], view_func=self.data_asset_handler.delete_row)
        bp.add_url_rule("/data-assets/<uuid:asset_id>/schema/fields", endpoint="data_asset_field_add", methods=["POST"], view_func=self.data_asset_handler.add_field)
        bp.add_url_rule("/data-assets/<uuid:asset_id>/schema/fields/<string:field_name>", endpoint="data_asset_field_rename", methods=["PATCH"], view_func=self.data_asset_handler.rename_field)
        bp.add_url_rule("/data-assets/<uuid:asset_id>/schema/fields/<string:field_name>", endpoint="data_asset_field_delete", methods=["DELETE"], view_func=self.data_asset_handler.delete_field)
        bp.add_url_rule("/chat-services", view_func=self.chat_service_handler.get_chat_services_with_page)

        bp.add_url_rule("/chat-services", methods=["POST"], view_func=self.chat_service_handler.create_chat_service)
        ## uuid:变量类型，id:变量名
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>", view_func=self.chat_service_handler.get_chat_service)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>", methods=["POST"], view_func=self.chat_service_handler.update_chat_service)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/delete", methods=["POST"], view_func=self.chat_service_handler.delete_chat_service)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/copy", methods=["POST"], view_func=self.chat_service_handler.copy_chat_service)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/draft-chat-service-config", view_func=self.chat_service_handler.get_draft_chat_service_config)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/skills", view_func=self.chat_service_skill_handler.list)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/skills/from-asset", methods=["POST"], view_func=self.chat_service_skill_handler.add_from_asset)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/skills/upload", methods=["POST"], view_func=self.chat_service_skill_handler.upload)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/skills/<uuid:binding_id>/delete", methods=["POST"], view_func=self.chat_service_skill_handler.remove)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/skills/<uuid:binding_id>/sync", methods=["POST"], view_func=self.chat_service_skill_handler.sync)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/agent-files/agents", view_func=self.chat_service_handler.get_agents_markdown)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/agent-files/agents", methods=["POST"], view_func=self.chat_service_handler.update_agents_markdown)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/agent-files/memory", view_func=self.chat_service_handler.get_memory_markdown)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/agent-files/memory", methods=["POST"], view_func=self.chat_service_handler.update_memory_markdown)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/agent-files/memory/clear", methods=["POST"], view_func=self.chat_service_handler.clear_memory_markdown)
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/draft-chat-service-config",
            methods=["POST"],
            view_func=self.chat_service_handler.update_draft_chat_service_config,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/publish",
            methods=["POST"],
            view_func=self.chat_service_handler.publish,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/cancel-publish",
            methods=["POST"],
            view_func=self.chat_service_handler.cancel_publish,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/publish-histories",
            view_func=self.chat_service_handler.get_publish_histories_with_page,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/fallback-history",
            methods=["POST"],
            view_func=self.chat_service_handler.fallback_history_to_draft,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/summary",
            view_func=self.chat_service_handler.get_debug_conversation_summary,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/summary",
            methods=["POST"],
            view_func=self.chat_service_handler.update_debug_conversation_summary,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/conversations/delete-debug-conversation",
            methods=["POST"],
            view_func=self.chat_service_handler.delete_debug_conversation,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/conversations",
            methods=["POST"],
            view_func=self.chat_service_handler.debug_chat,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/conversations/tasks/<uuid:task_id>/stop",
            methods=["POST"],
            view_func=self.chat_service_handler.stop_debug_chat,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/conversations/messages",
            view_func=self.chat_service_handler.get_debug_conversation_messages_with_page,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/published-config",
            view_func=self.chat_service_handler.get_published_config,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/published-config/regenerate-web-chat-service-token",
            methods=["POST"],
            view_func=self.chat_service_handler.regenerate_web_chat_service_token,
        )
        bp.add_url_rule(
            "/chat-services/<uuid:chat_service_id>/export-yaml",
            view_func=self.chat_service_handler.export_chat_service_yaml,
        )
        bp.add_url_rule(
            "/chat-services/import-yaml",
            methods=["POST"],
            view_func=self.chat_service_handler.import_chat_service_yaml,
        )

        # 3.内置插件广场模块
        bp.add_url_rule("/builtin-tools", view_func=self.builtin_tool_handler.get_builtin_tools)
        bp.add_url_rule("/tools", endpoint="tool_provider_list", view_func=self.tool_handler.list_providers)
        bp.add_url_rule("/tools/validate", endpoint="tool_provider_validate", methods=["POST"], view_func=self.tool_handler.validate_schema)
        bp.add_url_rule("/tools", endpoint="tool_provider_create", methods=["POST"], view_func=self.tool_handler.create_provider)
        bp.add_url_rule("/tools/<uuid:provider_id>", endpoint="tool_provider_get", view_func=self.tool_handler.get_provider)
        bp.add_url_rule("/tools/<uuid:provider_id>", endpoint="tool_provider_update", methods=["POST"], view_func=self.tool_handler.update_provider)
        bp.add_url_rule("/tools/<uuid:provider_id>/delete", endpoint="tool_provider_delete", methods=["POST"], view_func=self.tool_handler.delete_provider)
        bp.add_url_rule("/tools/<uuid:provider_id>/status", endpoint="tool_provider_status", methods=["POST"], view_func=self.tool_handler.set_status)
        bp.add_url_rule("/tools/items/<uuid:tool_id>", endpoint="tool_get", view_func=self.tool_handler.get_tool)
        bp.add_url_rule("/cli-tools/discover", endpoint="cli_discover", view_func=self.cli_handler.discover)
        bp.add_url_rule("/cli-tools/<uuid:provider_id>/run", methods=["POST"], endpoint="cli_run", view_func=self.cli_handler.run)
        bp.add_url_rule("/packages/import", methods=["POST"], endpoint="package_import", view_func=self.official_package_handler.import_package)
        bp.add_url_rule("/packages/redeem", methods=["POST"], endpoint="package_redeem", view_func=self.official_package_handler.redeem)
        bp.add_url_rule("/packages/recover", methods=["POST"], endpoint="package_recover", view_func=self.official_package_handler.recover)
        bp.add_url_rule("/packages/installed", endpoint="package_installed", view_func=self.official_package_handler.list_installed)
        bp.add_url_rule("/packages/<uuid:package_install_id>/components", endpoint="package_components", view_func=self.official_package_handler.components)
        bp.add_url_rule("/packages/<uuid:package_install_id>/authorize", methods=["POST"], endpoint="package_authorize", view_func=self.official_package_handler.authorize)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/cli-policy", endpoint="cli_policy_get", view_func=self.cli_handler.get_policy)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/cli-policy", methods=["POST"], endpoint="cli_policy_update", view_func=self.cli_handler.update_policy)
        bp.add_url_rule("/chat-services/<uuid:chat_service_id>/cli-policy/select-folders", methods=["POST"], endpoint="cli_policy_select_folders", view_func=self.cli_handler.choose_policy_folders)
        bp.add_url_rule(
            "/builtin-tools/<string:provider_name>/tools/<string:tool_name>",
            view_func=self.builtin_tool_handler.get_provider_tool,
        )
        bp.add_url_rule(
            "/builtin-tools/categories",
            view_func=self.builtin_tool_handler.get_categories,
        )

        # 4.自定义API插件模块
        bp.add_url_rule(
            "/api-tools",
            view_func=self.api_tool_handler.get_api_tool_providers_with_page,
        )
        bp.add_url_rule(
            "/api-tools/validate-openapi-schema",
            methods=["POST"],
            view_func=self.api_tool_handler.validate_openapi_schema,
        )
        bp.add_url_rule(
            "/api-tools",
            methods=["POST"],
            view_func=self.api_tool_handler.create_api_tool_provider,
        )
        bp.add_url_rule(
            "/api-tools/<uuid:provider_id>",
            view_func=self.api_tool_handler.get_api_tool_provider,
        )
        bp.add_url_rule(
            "/api-tools/<uuid:provider_id>",
            methods=["POST"],
            view_func=self.api_tool_handler.update_api_tool_provider,
        )
        bp.add_url_rule(
            "/api-tools/<uuid:provider_id>/tools/<string:tool_name>",
            view_func=self.api_tool_handler.get_api_tool,
        )
        bp.add_url_rule(
            "/api-tools/<uuid:provider_id>/delete",
            methods=["POST"],
            view_func=self.api_tool_handler.delete_api_tool_provider,
        )

        # 4.1 MCP插件模块
        bp.add_url_rule(
            "/mcp-tools",
            view_func=self.mcp_tool_handler.get_mcp_tool_providers_with_page,
        )
        bp.add_url_rule(
            "/mcp-tools/validate-mcp-schema",
            methods=["POST"],
            view_func=self.mcp_tool_handler.validate_mcp_schema,
        )
        bp.add_url_rule(
            "/mcp-tools",
            methods=["POST"],
            view_func=self.mcp_tool_handler.create_mcp_tool_provider,
        )
        bp.add_url_rule(
            "/mcp-tools/<uuid:provider_id>",
            view_func=self.mcp_tool_handler.get_mcp_tool_provider,
        )
        bp.add_url_rule(
            "/mcp-tools/<uuid:provider_id>",
            methods=["POST"],
            view_func=self.mcp_tool_handler.update_mcp_tool_provider,
        )
        bp.add_url_rule(
            "/mcp-tools/<uuid:provider_id>/tools/<string:tool_name>",
            view_func=self.mcp_tool_handler.get_mcp_tool,
        )
        bp.add_url_rule(
            "/mcp-tools/<uuid:provider_id>/delete",
            methods=["POST"],
            view_func=self.mcp_tool_handler.delete_mcp_tool_provider,
        )

        # 4.上传文件模块
        bp.add_url_rule("/upload-files/file", methods=["POST"], view_func=self.upload_file_handler.upload_file)
        bp.add_url_rule("/upload-files/image", methods=["POST"], view_func=self.upload_file_handler.upload_image)
        bp.add_url_rule("/upload-files/preview", view_func=self.upload_file_handler.preview_external_file)
        bp.add_url_rule("/upload-files/check-image-text", view_func=self.upload_file_handler.check_image_text)
        bp.add_url_rule("/upload-files/recognize-image-text", view_func=self.upload_file_handler.recognize_image_text)
        bp.add_url_rule("/upload-files/extract-document-text", view_func=self.upload_file_handler.extract_document_text)

        # 5.知识库模块
        bp.add_url_rule("/datasets", view_func=self.dataset_handler.get_datasets_with_page)
        bp.add_url_rule("/datasets", methods=["POST"], view_func=self.dataset_handler.create_dataset)
        bp.add_url_rule("/datasets/<uuid:dataset_id>", view_func=self.dataset_handler.get_dataset)
        bp.add_url_rule("/datasets/<uuid:dataset_id>", methods=["POST"], view_func=self.dataset_handler.update_dataset)
        bp.add_url_rule("/datasets/<uuid:dataset_id>/queries", view_func=self.dataset_handler.get_dataset_queries)
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/delete",
            methods=["POST"],
            view_func=self.dataset_handler.delete_dataset,
        )

        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents",
            view_func=self.document_handler.get_documents_with_page,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents",
            methods=["POST"],
            view_func=self.document_handler.create_documents,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>",
            view_func=self.document_handler.get_document,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/name",
            methods=["POST"],
            view_func=self.document_handler.update_document_name,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/enabled",
            methods=["POST"],
            view_func=self.document_handler.update_document_enabled,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/delete",
            methods=["POST"],
            view_func=self.document_handler.delete_document,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/batch/<string:batch>",
            view_func=self.document_handler.get_documents_status,
        )

        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments",
            view_func=self.segment_handler.get_segments_with_page,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments",
            methods=["POST"],
            view_func=self.segment_handler.create_segment,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments/<uuid:segment_id>",
            view_func=self.segment_handler.get_segment,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments/<uuid:segment_id>",
            methods=["POST"],
            view_func=self.segment_handler.update_segment,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments/<uuid:segment_id>/enabled",
            methods=["POST"],
            view_func=self.segment_handler.update_segment_enabled,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments/<uuid:segment_id>/delete",
            methods=["POST"],
            view_func=self.segment_handler.delete_segment,
        )
        bp.add_url_rule(
            "/datasets/<uuid:dataset_id>/hit",
            methods=["POST"],
            view_func=self.dataset_handler.hit,
        )

        # 6.授权认证模块
        bp.add_url_rule(
            "/oauth/<string:provider_name>",
            view_func=self.oauth_handler.provider,
        )
        bp.add_url_rule(
            "/oauth/authorize/<string:provider_name>",
            methods=["POST"],
            view_func=self.oauth_handler.authorize,
        )
        bp.add_url_rule(
            "/auth/register",
            methods=["POST"],
            view_func=self.auth_handler.register,
        )
        bp.add_url_rule(
            "/auth/password-login",
            methods=["POST"],
            view_func=self.auth_handler.password_login,
        )
        bp.add_url_rule(
            "/auth/logout",
            methods=["POST"],
            view_func=self.auth_handler.logout,
        )
        bp.add_url_rule(
            "/runtime/bootstrap-status",
            view_func=self.runtime_handler.get_bootstrap_status,
        )

        # 7.账号设置模块
        bp.add_url_rule("/account", view_func=self.account_handler.get_current_user)
        bp.add_url_rule("/account/password", methods=["POST"], view_func=self.account_handler.update_password)
        bp.add_url_rule("/account/name", methods=["POST"], view_func=self.account_handler.update_name)
        bp.add_url_rule("/account/avatar", methods=["POST"], view_func=self.account_handler.update_avatar)
        bp.add_url_rule("/runtime/configs", view_func=self.runtime_handler.get_user_runtime_configs)
        bp.add_url_rule(
            "/runtime/configs",
            methods=["POST"],
            view_func=self.runtime_handler.create_user_runtime_config,
        )
        bp.add_url_rule(
            "/runtime/configs/<uuid:config_id>",
            methods=["POST"],
            view_func=self.runtime_handler.update_user_runtime_config,
        )
        bp.add_url_rule(
            "/runtime/configs/<uuid:config_id>/delete",
            methods=["POST"],
            view_func=self.runtime_handler.delete_user_runtime_config,
        )
        bp.add_url_rule("/configurations/templates", view_func=self.user_configuration_handler.list_templates)
        bp.add_url_rule("/configurations/profiles", view_func=self.user_configuration_handler.list_profiles)
        bp.add_url_rule("/configurations/profiles", methods=["POST"], view_func=self.user_configuration_handler.create_profile)
        bp.add_url_rule(
            "/configurations/profiles/<uuid:profile_id>",
            methods=["POST"],
            view_func=self.user_configuration_handler.update_profile,
        )
        bp.add_url_rule(
            "/configurations/profiles/<uuid:profile_id>/delete",
            methods=["POST"],
            view_func=self.user_configuration_handler.delete_profile,
        )
        bp.add_url_rule("/artifacts/<uuid:artifact_id>/download", view_func=self.file_artifact_handler.download)

        # 8.AI辅助模块
        bp.add_url_rule("/ai/optimize-prompt", methods=["POST"], view_func=self.ai_handler.optimize_prompt)
        bp.add_url_rule(
            "/ai/suggested-questions", methods=["POST"],
            view_func=self.ai_handler.generate_suggested_questions,
        )

        # 9.API秘钥模块
        bp.add_url_rule("/openapi/api-keys", view_func=self.api_key_handler.get_api_keys_with_page)
        bp.add_url_rule(
            "/openapi/api-keys",
            methods=["POST"],
            view_func=self.api_key_handler.create_api_key,
        )
        bp.add_url_rule(
            "/openapi/api-keys/<uuid:api_key_id>",
            methods=["POST"],
            view_func=self.api_key_handler.update_api_key,
        )
        bp.add_url_rule(
            "/openapi/api-keys/<uuid:api_key_id>/is-active",
            methods=["POST"],
            view_func=self.api_key_handler.update_api_key_is_active,
        )
        bp.add_url_rule(
            "/openapi/api-keys/<uuid:api_key_id>/delete",
            methods=["POST"],
            view_func=self.api_key_handler.delete_api_key,
        )
        openapi_bp.add_url_rule(
            "/openapi/chat",
            methods=["POST"],
            view_func=self.openapi_handler.chat,
        )

        # 10.内置对话式服务模板模块
        bp.add_url_rule("/builtin-chat-services/categories", view_func=self.builtin_chat_service_handler.get_builtin_chat_service_categories)
        bp.add_url_rule("/builtin-chat-services", view_func=self.builtin_chat_service_handler.get_builtin_chat_services)
        bp.add_url_rule(
            "/builtin-chat-services/add-builtin-chat-service-to-space",
            methods=["POST"],
            view_func=self.builtin_chat_service_handler.add_builtin_chat_service_to_space,
        )

        # 11.内置工作流模块
        bp.add_url_rule("/builtin-workflows/categories",
                        view_func=self.builtin_workflow_handler.get_builtin_workflow_categories)
        bp.add_url_rule("/builtin-workflow", view_func=self.builtin_workflow_handler.get_builtin_workflows)
        bp.add_url_rule(
            "/builtin-workflows/add-to-space",
            methods=["POST"],
            view_func=self.builtin_workflow_handler.add_builtin_workflow_to_space,
        )

        # 12.工作流模块
        bp.add_url_rule("/workflows", view_func=self.workflow_handler.get_workflows_with_page)
        bp.add_url_rule("/workflows", methods=["POST"], view_func=self.workflow_handler.create_workflow)
        bp.add_url_rule("/workflows/<uuid:workflow_id>", view_func=self.workflow_handler.get_workflow)
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>",
            methods=["POST"],
            view_func=self.workflow_handler.update_workflow,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/delete",
            methods=["POST"],
            view_func=self.workflow_handler.delete_workflow,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/draft-graph",
            methods=["POST"],
            view_func=self.workflow_handler.update_draft_graph,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/draft-graph",
            view_func=self.workflow_handler.get_draft_graph,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/graph",
            view_func=self.workflow_handler.get_graph,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/graph-versions",
            view_func=self.workflow_handler.get_graph_versions,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/graph-versions/diff",
            view_func=self.workflow_handler.diff_graph_versions,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/graph-versions/<uuid:version_id>",
            view_func=self.workflow_handler.get_graph_version,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/graph-versions/<uuid:version_id>/rollback",
            methods=["POST"],
            view_func=self.workflow_handler.rollback_graph_version,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/graph-patches/preview",
            methods=["POST"],
            view_func=self.workflow_handler.preview_graph_patch,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/graph-patches/apply",
            methods=["POST"],
            view_func=self.workflow_handler.apply_graph_patch,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/debug",
            methods=["POST"],
            view_func=self.workflow_handler.debug_workflow,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/run-traces",
            view_func=self.workflow_handler.get_workflow_run_traces,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/run-traces/<uuid:trace_id>",
            view_func=self.workflow_handler.get_workflow_run_trace_detail,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/run-traces/<uuid:trace_id>/cancel",
            methods=["POST"],
            view_func=self.workflow_handler.cancel_workflow_run,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/debug-nodes/pins",
            view_func=self.workflow_handler.get_pinned_node_debug_records,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/debug-nodes/<string:node_id>/run",
            methods=["POST"],
            view_func=self.workflow_handler.debug_workflow_node,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/debug-nodes/<string:node_id>/histories",
            view_func=self.workflow_handler.get_node_debug_histories,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/debug-nodes/<string:node_id>/pin",
            methods=["POST"],
            view_func=self.workflow_handler.pin_node_debug_record,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/debug-nodes/<string:node_id>/unpin",
            methods=["POST"],
            view_func=self.workflow_handler.unpin_node_debug_record,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/model-comparisons",
            view_func=self.workflow_handler.get_model_comparisons,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/model-comparisons/nodes/<string:node_id>/run",
            methods=["POST"],
            view_func=self.workflow_handler.run_model_comparison,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/model-comparisons/<uuid:comparison_id>/pin",
            methods=["POST"],
            view_func=self.workflow_handler.pin_model_comparison,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/model-comparisons/<uuid:comparison_id>/default-model",
            methods=["POST"],
            view_func=self.workflow_handler.apply_model_comparison_default,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/publish",
            methods=["POST"],
            # 函数名不能相同，即使类名不同也不行
            view_func=self.workflow_handler.publish_workflow,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/cancel-publish",
            methods=["POST"],
            view_func=self.workflow_handler.cancel_publish_workflow,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/export-yaml",
            view_func=self.workflow_handler.export_workflow_yaml,
        )
        bp.add_url_rule(
            "/workflows/import-yaml",
            methods=["POST"],
            view_func=self.workflow_handler.import_workflow_yaml,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/templates",
            view_func=self.workflow_handler.get_multi_agent_templates,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations",
            view_func=self.workflow_handler.get_multi_agent_orchestrations_with_page,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>",
            view_func=self.workflow_handler.get_multi_agent_orchestration,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/versions",
            view_func=self.workflow_handler.get_multi_agent_graph_versions,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/versions/<uuid:version_id>",
            view_func=self.workflow_handler.get_multi_agent_graph_version,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/versions/<uuid:version_id>/rollback",
            methods=["POST"],
            view_func=self.workflow_handler.rollback_multi_agent_graph_version,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/draft-graph",
            methods=["POST"],
            view_func=self.workflow_handler.update_multi_agent_orchestration_draft_graph,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/draft-graph/preview",
            methods=["POST"],
            view_func=self.workflow_handler.preview_multi_agent_orchestration_draft_graph,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/run",
            methods=["POST"],
            view_func=self.workflow_handler.run_multi_agent_orchestration,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/run/stream",
            methods=["POST"],
            view_func=self.workflow_handler.stream_multi_agent_orchestration,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:workflow_id>/trace",
            view_func=self.workflow_handler.get_multi_agent_run_trace,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/delete",
            methods=["POST"],
            view_func=self.workflow_handler.delete_multi_agent_orchestration,
        )
        bp.add_url_rule(
            "/agentos/multi-agent/templates/<string:mode>/create-orchestration",
            methods=["POST"],
            view_func=self.workflow_handler.create_multi_agent_orchestration_from_template,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/multi-agent/trace",
            view_func=self.workflow_handler.get_multi_agent_run_trace,
        )

        # 12.1 AgentOS Spec-to-Graph 模块
        bp.add_url_rule(
            "/agentos/sop-import/sessions",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.create_sop_import_session,
        )
        bp.add_url_rule(
            "/agentos/sop-import/materials",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.import_sop_material,
        )
        bp.add_url_rule(
            "/agentos/sop-import/sessions/<uuid:session_id>",
            view_func=self.spec_to_graph_handler.get_sop_import_session,
        )
        bp.add_url_rule(
            "/agentos/sop-import/sessions/<uuid:session_id>/chat",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.chat_sop_import_session,
        )
        bp.add_url_rule(
            "/agentos/sop-import/sessions/<uuid:session_id>/preview",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.create_sop_import_preview,
        )
        bp.add_url_rule(
            "/agentos/sop-import/sessions/<uuid:session_id>/experience",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.run_sop_import_experience,
        )
        bp.add_url_rule(
            "/agentos/sop-import/sessions/<uuid:session_id>/confirm",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.confirm_sop_import_session,
        )
        bp.add_url_rule(
            "/agentos/spec-to-graph/preflight",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.preflight,
        )
        bp.add_url_rule(
            "/agentos/spec-to-graph/preview",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.preview,
        )
        bp.add_url_rule(
            "/agentos/spec-to-graph/preview-tasks",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.create_preview_task,
        )
        bp.add_url_rule(
            "/agentos/spec-to-graph/preview-tasks/<uuid:task_id>",
            view_func=self.spec_to_graph_handler.get_preview_task,
        )
        bp.add_url_rule(
            "/agentos/spec-to-graph/preview-tasks/<uuid:task_id>/resume",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.resume_preview_task,
        )
        bp.add_url_rule(
            "/agentos/spec-to-graph/preview-tasks/<uuid:task_id>/revise",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.revise_preview_task,
        )
        bp.add_url_rule(
            "/agentos/spec-to-graph/preview-tasks/<uuid:task_id>/nodes/<string:node_id>/regenerate",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.regenerate_preview_node,
        )
        bp.add_url_rule(
            "/agentos/spec-to-graph/confirm",
            methods=["POST"],
            view_func=self.spec_to_graph_handler.confirm,
        )
        bp.add_url_rule(
            "/agentos/solution-assets",
            view_func=self.spec_to_graph_handler.get_assets_with_page,
        )
        bp.add_url_rule(
            "/agentos/solution-assets/<uuid:asset_id>",
            view_func=self.spec_to_graph_handler.get_asset,
        )
        bp.add_url_rule(
            "/agentos/solution-assets/<uuid:asset_id>/versions",
            view_func=self.spec_to_graph_handler.get_asset_versions,
        )
        bp.add_url_rule(
            "/workflows/<uuid:workflow_id>/solution-asset",
            view_func=self.spec_to_graph_handler.get_workflow_asset,
        )
        # Code-first path: code and tests are the source of truth; Graph is
        # compiled only after the fixed HTML demo has a successful run.
        bp.add_url_rule(
            "/agentos/code-projects",
            methods=["POST"],
            view_func=self.code_first_project_handler.create_project,
        )
        bp.add_url_rule(
            "/agentos/code-projects/<uuid:project_id>",
            view_func=self.code_first_project_handler.get_project,
        )
        bp.add_url_rule(
            "/agentos/code-projects/<uuid:project_id>/messages",
            methods=["POST"],
            view_func=self.code_first_project_handler.send_project_message,
        )
        bp.add_url_rule(
            "/agentos/code-projects/<uuid:project_id>/demo",
            view_func=self.code_first_project_handler.demo,
        )
        bp.add_url_rule(
            "/agentos/code-projects/<uuid:project_id>/demo/execute",
            methods=["POST"],
            view_func=self.code_first_project_handler.execute_demo,
        )
        bp.add_url_rule(
            "/agentos/code-projects/<uuid:project_id>/demo/feedback",
            methods=["POST"],
            view_func=self.code_first_project_handler.submit_demo_feedback,
        )
        bp.add_url_rule(
            "/agentos/code-projects/<uuid:project_id>/confirm",
            methods=["POST"],
            view_func=self.code_first_project_handler.confirm_project,
        )

        # 13.语言模型模块
        bp.add_url_rule("/language-models", view_func=self.language_model_handler.get_language_models)
        bp.add_url_rule(
            "/language-models/<string:provider_name>/<string:model_name>",
            view_func=self.language_model_handler.get_language_model,
        )
        bp.add_url_rule(
            "/language-models/<string:provider_name>/icon",
            view_func=self.language_model_handler.get_language_model_icon,
        )

        # 14.辅助Agent模块
        bp.add_url_rule(
            "/assistant-agent/chat",
            methods=["POST"],
            view_func=self.assistant_agent_handler.assistant_agent_chat,
        )
        bp.add_url_rule(
            "/assistant-agent/chat/<uuid:task_id>/stop",
            methods=["POST"],
            view_func=self.assistant_agent_handler.stop_assistant_agent_chat,
        )
        bp.add_url_rule(
            "/assistant-agent/messages",
            view_func=self.assistant_agent_handler.get_assistant_agent_messages_with_page,
        )
        bp.add_url_rule(
            "/assistant-agent/delete-conversation",
            methods=["POST"],
            view_func=self.assistant_agent_handler.delete_assistant_agent_conversation,
        )

        # 15.对话式服务统计模块
        bp.add_url_rule(
            "/analysis/<uuid:chat_service_id>",
            view_func=self.analysis_handler.get_chat_service_analysis,
        )

        # 16.WebChatService模块
        bp.add_url_rule("/web-chat-services/<string:token>", view_func=self.web_chat_service_handler.get_web_chat_service)
        bp.add_url_rule(
            "/web-chat-services/<string:token>/chat",
            methods=["POST"],
            view_func=self.web_chat_service_handler.web_chat_service_chat,
        )
        bp.add_url_rule(
            "/web-chat-services/<string:token>/chat/<uuid:task_id>/stop",
            methods=["POST"],
            view_func=self.web_chat_service_handler.stop_web_chat_service_chat,
        )
        bp.add_url_rule("/web-chat-services/<string:token>/conversations", view_func=self.web_chat_service_handler.get_conversations)

        # 17.会话模块
        bp.add_url_rule(
            "/conversations/<uuid:conversation_id>/messages",
            view_func=self.conversation_handler.get_conversation_messages_with_page,
        )
        bp.add_url_rule(
            "/conversations/<uuid:conversation_id>/delete",
            methods=["POST"],
            view_func=self.conversation_handler.delete_conversation,
        )
        bp.add_url_rule(
            "/conversations/<uuid:conversation_id>/messages/<uuid:message_id>/delete",
            methods=["POST"],
            view_func=self.conversation_handler.delete_message,
        )
        bp.add_url_rule(
            "/conversations/<uuid:conversation_id>/messages/<uuid:message_id>",
            endpoint="delete_message_frontend_alias",
            methods=["POST"],
            view_func=self.conversation_handler.delete_message,
        )
        bp.add_url_rule(
            "/conversations/<uuid:conversation_id>/name",
            view_func=self.conversation_handler.get_conversation_name,
        )
        bp.add_url_rule(
            "/conversations/<uuid:conversation_id>/name",
            methods=["POST"],
            view_func=self.conversation_handler.update_conversation_name,
        )
        bp.add_url_rule(
            "/conversations/<uuid:conversation_id>/is-pinned",
            methods=["POST"],
            view_func=self.conversation_handler.update_conversation_is_pinned,
        )

        # 18.语音转换模块
        bp.add_url_rule(
            "/audio/audio-to-text",
            methods=["POST"],
            view_func=self.audio_handler.audio_to_text,
        )
        bp.add_url_rule(
            "/audio/message-to-audio",
            methods=["POST"],
            view_func=self.audio_handler.message_to_audio,
        )

        # 19.第三方平台配置模块
        bp.add_url_rule(
            "/platform/<uuid:chat_service_id>/wechat-config",
            view_func=self.platform_handler.get_wechat_config,
        )
        bp.add_url_rule(
            "/platform/<uuid:chat_service_id>/wechat-config",
            methods=["POST"],
            view_func=self.platform_handler.update_wechat_config,
        )
        bp.add_url_rule(
            "/platform/<uuid:chat_service_id>/channels",
            view_func=self.platform_handler.get_channels,
        )
        bp.add_url_rule(
            "/platform/<uuid:chat_service_id>/channels/<channel_key>/config",
            view_func=self.platform_handler.get_channel_config,
        )
        bp.add_url_rule(
            "/platform/<uuid:chat_service_id>/channels/<channel_key>/config",
            methods=["POST"],
            view_func=self.platform_handler.update_channel_config,
        )
        bp.add_url_rule(
            "/platform/<uuid:chat_service_id>/channels/<channel_key>/enable",
            methods=["POST"],
            view_func=self.platform_handler.enable_channel,
        )
        bp.add_url_rule(
            "/platform/<uuid:chat_service_id>/channels/<channel_key>/disable",
            methods=["POST"],
            view_func=self.platform_handler.disable_channel,
        )
        bp.add_url_rule(
            "/platform/<uuid:chat_service_id>/channels/<channel_key>/test",
            methods=["POST"],
            view_func=self.platform_handler.test_channel,
        )
        bp.add_url_rule(
            "/channels/<channel_key>/<uuid:chat_service_id>/callback",
            methods=["GET", "POST"],
            view_func=self.platform_handler.channel_callback,
        )
        bp.add_url_rule(
            "/wechat/<uuid:chat_service_id>",
            methods=["GET", "POST"],
            view_func=self.wechat_handler.wechat,
        )

        # 20.结构化服务模块
        bp.add_url_rule("/structured-services", view_func=self.structured_service_handler.get_structured_services_with_page, methods=["GET"])
        bp.add_url_rule("/structured-services", view_func=self.structured_service_handler.create_structured_service, methods=["POST"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>", view_func=self.structured_service_handler.get_structured_service, methods=["GET"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>", view_func=self.structured_service_handler.update_structured_service, methods=["POST"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>/delete", view_func=self.structured_service_handler.delete_structured_service, methods=["POST"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>/draft-config", view_func=self.structured_service_handler.update_draft_config, methods=["POST"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>/publish", view_func=self.structured_service_handler.publish_structured_service, methods=["POST"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>/cancel-publish", view_func=self.structured_service_handler.cancel_publish_structured_service, methods=["POST"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>/execute", view_func=self.structured_service_handler.create_execution, methods=["POST"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>/executions", view_func=self.structured_service_handler.get_executions_with_page, methods=["GET"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>/executions/<uuid:execution_id>", view_func=self.structured_service_handler.get_execution, methods=["GET"])
        bp.add_url_rule("/structured-services/<uuid:structured_service_id>/statistics", view_func=self.structured_service_handler.get_statistics, methods=["GET"])

        # 21.Prompt 管理模块
        bp.add_url_rule("/prompts", view_func=self.prompt_handler.get_prompts_with_page, methods=["GET"])
        bp.add_url_rule("/prompts", view_func=self.prompt_handler.create_prompt, methods=["POST"])
        bp.add_url_rule("/prompts/<uuid:prompt_id>", view_func=self.prompt_handler.get_prompt, methods=["GET"])
        bp.add_url_rule("/prompts/<uuid:prompt_id>", view_func=self.prompt_handler.update_prompt, methods=["POST"])
        bp.add_url_rule("/prompts/<uuid:prompt_id>/archive", view_func=self.prompt_handler.archive_prompt, methods=["POST"])
        bp.add_url_rule("/prompts/<uuid:prompt_id>/draft", view_func=self.prompt_handler.save_draft, methods=["POST"])
        bp.add_url_rule("/prompts/<uuid:prompt_id>/versions", view_func=self.prompt_handler.get_versions, methods=["GET"])
        bp.add_url_rule("/prompts/<uuid:prompt_id>/versions", view_func=self.prompt_handler.commit_version, methods=["POST"])
        bp.add_url_rule(
            "/prompts/<uuid:prompt_id>/versions/<uuid:version_id>/default",
            view_func=self.prompt_handler.set_default_version,
            methods=["POST"],
        )
        bp.add_url_rule("/prompts/<uuid:prompt_id>/diff", view_func=self.prompt_handler.diff_versions, methods=["GET"])

        # 22.Skill 资产管理模块（与 PromptOps 独立）
        bp.add_url_rule("/skills", endpoint="skill_get_skills", view_func=self.skill_handler.get_skills, methods=["GET"])
        bp.add_url_rule("/skills", endpoint="skill_create_skill", view_func=self.skill_handler.create_skill, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>", endpoint="skill_get_skill", view_func=self.skill_handler.get_skill, methods=["GET"])
        bp.add_url_rule("/skills/<uuid:skill_id>", endpoint="skill_update_skill", view_func=self.skill_handler.update_skill, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/open-folder", endpoint="skill_open_folder", view_func=self.skill_handler.open_folder, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/archive", endpoint="skill_archive_skill", view_func=self.skill_handler.archive_skill, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/delete", endpoint="skill_delete_skill", view_func=self.skill_handler.delete_skill, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/draft", endpoint="skill_save_draft", view_func=self.skill_handler.save_draft, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/versions", endpoint="skill_get_versions", view_func=self.skill_handler.get_versions, methods=["GET"])
        bp.add_url_rule("/skills/<uuid:skill_id>/versions", endpoint="skill_commit_version", view_func=self.skill_handler.commit_version, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/versions/<uuid:version_id>/default", endpoint="skill_set_default", view_func=self.skill_handler.set_default, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/versions/<uuid:version_id>/rollback", endpoint="skill_rollback_version", view_func=self.skill_handler.rollback_version, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/diff", endpoint="skill_diff", view_func=self.skill_handler.diff, methods=["GET"])
        bp.add_url_rule("/skills/<uuid:skill_id>/scan/static", endpoint="skill_scan_static", view_func=self.skill_handler.scan_static, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/scan/llm", endpoint="skill_scan_llm", view_func=self.skill_handler.scan_llm, methods=["POST"])
        bp.add_url_rule("/skills/<uuid:skill_id>/export", endpoint="skill_export", view_func=self.skill_handler.export_skill, methods=["GET"])
        bp.add_url_rule("/skills/<uuid:skill_id>/versions/<uuid:version_id>/export", endpoint="skill_version_export", view_func=self.skill_handler.export_skill, methods=["GET"])
        bp.add_url_rule("/skills/<uuid:skill_id>/files/<path:path>", endpoint="skill_get_file", view_func=self.skill_handler.get_file, methods=["GET"])

        # 23.首页工作台：项目、收藏和按资产类型隔离的分类
        bp.add_url_rule("/workbench/projects", endpoint="workbench_project_list", view_func=self.workbench_handler.list_projects, methods=["GET"])
        bp.add_url_rule("/workbench/projects", endpoint="workbench_project_create", view_func=self.workbench_handler.create_project, methods=["POST"])
        bp.add_url_rule("/workbench/projects/<uuid:project_id>", endpoint="workbench_project_get", view_func=self.workbench_handler.get_project, methods=["GET"])
        bp.add_url_rule("/workbench/projects/<uuid:project_id>", endpoint="workbench_project_update", view_func=self.workbench_handler.update_project, methods=["PATCH", "POST"])
        bp.add_url_rule("/workbench/projects/<uuid:project_id>/archive", endpoint="workbench_project_archive", view_func=self.workbench_handler.archive_project, methods=["POST"])
        bp.add_url_rule("/workbench/projects/<uuid:project_id>/pin", endpoint="workbench_project_pin", view_func=self.workbench_handler.pin_project, methods=["POST"])
        bp.add_url_rule("/workbench/projects/<uuid:project_id>/assets", endpoint="workbench_project_assets_replace", view_func=self.workbench_handler.replace_project_assets, methods=["PUT", "POST"])
        bp.add_url_rule("/workbench/assets/search", endpoint="workbench_asset_search", view_func=self.workbench_handler.search_assets, methods=["GET"])
        bp.add_url_rule("/workbench/favorites", endpoint="workbench_favorite_list", view_func=self.workbench_handler.list_favorites, methods=["GET"])
        bp.add_url_rule("/workbench/favorites/<string:asset_type>/<uuid:asset_id>", endpoint="workbench_favorite_set", view_func=self.workbench_handler.set_favorite, methods=["PUT", "POST"])
        bp.add_url_rule("/workbench/favorites/<string:asset_type>/<uuid:asset_id>", endpoint="workbench_favorite_delete", view_func=self.workbench_handler.delete_favorite, methods=["DELETE"])
        bp.add_url_rule("/workbench/categories/<string:asset_type>", endpoint="workbench_category_list", view_func=self.workbench_handler.list_categories, methods=["GET"])
        bp.add_url_rule("/workbench/categories/<string:asset_type>", endpoint="workbench_category_create", view_func=self.workbench_handler.create_category, methods=["POST"])
        bp.add_url_rule("/workbench/categories/<uuid:category_id>", endpoint="workbench_category_update", view_func=self.workbench_handler.update_category, methods=["PATCH", "POST"])
        bp.add_url_rule("/workbench/categories/<uuid:category_id>/delete", endpoint="workbench_category_delete", view_func=self.workbench_handler.delete_category, methods=["POST", "DELETE"])
        bp.add_url_rule("/workbench/categories/<uuid:category_id>/assets", endpoint="workbench_category_assets_replace", view_func=self.workbench_handler.replace_category_assets, methods=["PUT", "POST"])

        # 22.在应用上注册蓝图
        app.register_blueprint(bp)
        app.register_blueprint(openapi_bp)
