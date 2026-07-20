#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/1/7 21:24
@Author  : Open Source Contributors
@File    : language_model_service.py
"""

import mimetypes
import os
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID

from flask import current_app
from injector import inject
from pydantic import SecretStr

from internal.core.language_model import LanguageModelManager
from internal.core.language_model.entities.model_entity import (
    BaseLanguageModel,
    ModelFeature,
    SUPPORTED_CHAT_MODEL_PROVIDER_STYLES,
)
from internal.core.language_model.providers.anthropic.chat import Chat as AnthropicChatModel
from internal.core.language_model.providers.gemini.chat import Chat as GeminiChatModel
from internal.core.language_model.providers.ollama.chat import Chat as OllamaChatModel
from internal.core.language_model.providers.openai.chat import Chat as OpenAIChatModel
from internal.exception import NotFoundException
from internal.lib.helper import convert_model_to_dict
from internal.model import UserRuntimeConfig
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService


@inject
@dataclass
class LanguageModelService(BaseService):
    """语言模型服务"""
    db: SQLAlchemy
    language_model_manager: LanguageModelManager

    def get_language_models(self) -> list[dict[str, Any]]:
        """获取Babel Agent OS项目中的所有模型列表信息"""
        # 1.调用语言模型管理器获取提供商列表
        providers = self.language_model_manager.get_providers()

        # 2.构建语言模型列表，循环读取数据
        language_models = []
        for provider in providers:
            # 3.获取提供商实体和模型实体列表
            provider_entity = provider.provider_entity
            model_entities = provider.get_model_entities()

            # 4.构建响应字典结构
            language_model = {
                "name": provider_entity.name,
                "position": provider.position,
                "label": provider_entity.label,
                "icon": provider_entity.icon,
                "description": provider_entity.description,
                "background": provider_entity.background,
                "support_model_types": provider_entity.supported_model_types,
                "models": convert_model_to_dict(model_entities),
            }
            language_models.append(language_model)

        return language_models

    def get_language_model(self, provider_name: str, model_name: str) -> dict[str, Any]:
        """根据传递的提供者名字+模型名字获取模型详细信息"""
        # 1.获取提供者+模型实体信息
        provider = self.language_model_manager.get_provider(provider_name)
        if not provider:
            raise NotFoundException("该服务提供者不存在")

        # 2.获取模型实体
        model_entity = provider.get_model_entity(model_name)
        if not model_entity:
            raise NotFoundException("该模型不存在")

        # 3.构建数据并响应
        language_model = {
            "model": model_entity.model_name,
            "label": model_entity.label,
            "model_type": model_entity.model_type,
            "context_window": model_entity.context_window,
            "max_output_tokens": model_entity.max_output_tokens,
            "features": model_entity.features,
            "attributes": model_entity.attributes,
            "metadata": model_entity.metadata,
            "parameters": [{
                "name": parameter.name,
                "label": parameter.label,
                "type": parameter.type.value,
                "help": parameter.help,
                "required": parameter.required,
                "default": parameter.default,
                "min": parameter.min,
                "max": parameter.max,
                "precision": parameter.precision,
                "options": [{"label": option.label, "value": option.value} for option in parameter.options],
            } for parameter in model_entity.parameters],
        }

        return language_model

    def get_language_model_icon(self, provider_name: str) -> tuple[bytes, str]:
        """根据传递的提供者名字获取提供商对应的图标信息"""
        # 1.获取提供者信息
        provider = self.language_model_manager.get_provider(provider_name)
        if not provider:
            raise NotFoundException("该服务提供者不存在")

        # 2.获取项目的根路径信息
        root_path = os.path.dirname(os.path.dirname(current_app.root_path))

        # 3.拼接得到提供者所在的文件夹
        provider_path = os.path.join(
            root_path,
            "internal", "core", "language_model", "providers", provider_name,
        )

        # 4.拼接得到icon对应的路径
        icon_path = os.path.join(provider_path, "_asset", provider.provider_entity.icon)

        # 5.检测icon是否存在
        if not os.path.exists(icon_path):
            raise NotFoundException("该模型提供者_asset下未提供图标")

        # 6.读取icon的类型
        mimetype, _ = mimetypes.guess_type(icon_path)
        mimetype = mimetype or "application/octet-stream"

        # 7.读取icon的字节数据
        with open(icon_path, "rb") as f:
            byte_data = f.read()
            return byte_data, mimetype

    def load_language_model(self, model_config: dict[str, Any]) -> BaseLanguageModel:
        """根据传递的模型配置加载大语言模型，并返回其实例"""
        runtime_llm = self._load_user_runtime_language_model(model_config)
        if runtime_llm:
            return runtime_llm

        provider_name = str(model_config.get("provider", "")).strip().lower()
        model_name = str(model_config.get("model", "")).strip()
        parameters = model_config.get("parameters", {})
        if provider_name not in SUPPORTED_CHAT_MODEL_PROVIDER_STYLES or not model_name:
            raise NotFoundException(
                "模型配置无效或模型不存在；请先在模型配置中选择 OpenAI、Anthropic、Gemini 或 Ollama 模型"
            )
        provider = self.language_model_manager.get_provider(provider_name)
        if not provider:
            raise NotFoundException(f"模型提供商不存在: {provider_name}")
        model_entity = provider.get_model_entity(model_name)
        if not model_entity:
            raise NotFoundException(f"模型不存在: {provider_name}/{model_name}")
        model_class = provider.get_model_class(model_entity.model_type)
        if not model_class:
            raise NotFoundException(f"模型类不存在: {provider_name}/{model_name}")
        return model_class(
            **model_entity.attributes,
            **(parameters if isinstance(parameters, dict) else {}),
            features=model_entity.features,
            metadata=model_entity.metadata,
        )

    def resolve_model_config_for_account(
            self,
            model_config: dict[str, Any] | None,
            account_id: UUID,
    ) -> dict[str, Any]:
        """将可移植的模型配置绑定到目标账号当前的聊天模型配置。

        内置对话服务、工作流和跨账号导入资产不能携带创建者本地的模型
        provider/model 或 runtime_config_id。未指定有效配置时，使用目标账号
        最近更新的聊天模型配置，并把实际模型信息作为派生展示字段返回。
        """
        origin = dict(model_config or {})
        runtime_config_id = origin.get("runtime_config_id") or origin.get("config_id")
        query = self.db.session.query(UserRuntimeConfig).filter(
            UserRuntimeConfig.account_id == account_id,
            UserRuntimeConfig.config_type == "chat_model",
        )
        if runtime_config_id:
            try:
                runtime_config = query.filter(
                    UserRuntimeConfig.id == UUID(str(runtime_config_id)),
                ).one_or_none()
            except (TypeError, ValueError) as exc:
                raise NotFoundException("模型运行配置ID格式错误") from exc
            if not runtime_config:
                raise NotFoundException("模型运行配置不存在或无权限访问")
        else:
            runtime_config = query.order_by(
                UserRuntimeConfig.updated_at.desc(),
                UserRuntimeConfig.created_at.desc(),
            ).first()
        if not runtime_config:
            raise NotFoundException("请先配置聊天模型后再导入或运行该资产")

        parameters = origin.get("parameters")
        if not isinstance(parameters, dict):
            parameters = {}
        extra = cast(dict[str, Any], runtime_config.extra or {})
        provider_style = _normalize_runtime_provider_style(extra.get("provider_style"))
        if provider_style not in SUPPORTED_CHAT_MODEL_PROVIDER_STYLES:
            raise NotFoundException(
                "聊天模型仅支持 OpenAI、Anthropic、Gemini 和 Ollama"
            )
        return {
            "runtime_config_id": str(runtime_config.id),
            "account_id": str(account_id),
            "display_name": runtime_config.display_name,
            "model": runtime_config.model_name,
            "provider_style": provider_style,
            "parameters": parameters,
        }

    def _load_user_runtime_language_model(self, model_config: dict[str, Any]) -> BaseLanguageModel | None:
        """根据用户运行配置加载聊天模型。"""
        runtime_config_id = model_config.get("runtime_config_id") or model_config.get("config_id")
        account_id = model_config.get("account_id")
        if not runtime_config_id and not account_id:
            return None

        query = self.db.session.query(UserRuntimeConfig).filter(
            UserRuntimeConfig.config_type == "chat_model",
        )
        if runtime_config_id:
            try:
                query = query.filter(UserRuntimeConfig.id == UUID(str(runtime_config_id)))
            except (TypeError, ValueError) as exc:
                raise NotFoundException("用户模型配置ID格式错误") from exc
        if account_id:
            query = query.filter(UserRuntimeConfig.account_id == UUID(str(account_id)))
        runtime_config = (
            query.one_or_none()
            if runtime_config_id
            else query.order_by(
                UserRuntimeConfig.updated_at.desc(),
                UserRuntimeConfig.created_at.desc(),
            ).first()
        )
        if not runtime_config:
            raise NotFoundException("用户模型配置不存在")

        parameters = model_config.get("parameters", {}) or {}
        extra = cast(dict[str, Any], runtime_config.extra or {})
        provider_style = _normalize_runtime_provider_style(extra.get("provider_style"))
        if provider_style not in SUPPORTED_CHAT_MODEL_PROVIDER_STYLES:
            raise NotFoundException(
                "聊天模型仅支持 OpenAI、Anthropic、Gemini 和 Ollama"
            )

        if provider_style == "ollama":
            return self._load_ollama_runtime_language_model(runtime_config, parameters)
        if provider_style == "anthropic":
            return self._load_anthropic_runtime_language_model(runtime_config, parameters)
        if provider_style == "gemini":
            return self._load_gemini_runtime_language_model(runtime_config, parameters)

        default_headers = extra.get("default_headers") or extra.get("extra_headers") or {}
        model_name = str(runtime_config.model_name or "")
        api_key = str(runtime_config.api_key or "")
        base_url = str(runtime_config.url or "")

        return OpenAIChatModel(
            model=model_name,
            api_key=SecretStr(api_key) if api_key else None,
            base_url=base_url or None,
            default_headers=default_headers or None,
            temperature=parameters.get("temperature", extra.get("temperature", 0.7)),
            max_completion_tokens=parameters.get(
                "max_tokens",
                extra.get("max_tokens", 1024),
            ),
            features=_build_runtime_model_features(extra, model_name, provider_style),
            metadata={
                "runtime_config_id": str(runtime_config.id),
                "provider_style": provider_style,
                "pricing": extra.get("pricing") or {},
            },
        )

    def _load_anthropic_runtime_language_model(
            self,
            runtime_config: UserRuntimeConfig,
            parameters: dict[str, Any],
    ) -> BaseLanguageModel:
        """根据用户运行配置加载Anthropic聊天模型。"""
        extra = cast(dict[str, Any], runtime_config.extra or {})
        api_key = str(runtime_config.api_key or "")
        base_url = str(runtime_config.url or "")
        return AnthropicChatModel(
            model_name=str(runtime_config.model_name or ""),
            api_key=SecretStr(api_key),
            base_url=base_url or None,
            temperature=parameters.get("temperature", extra.get("temperature")),
            top_p=parameters.get("top_p", extra.get("top_p")),
            max_tokens_to_sample=parameters.get("max_tokens", extra.get("max_tokens", 1024)),
            timeout=extra.get("timeout"),
            stop=extra.get("stop"),
            features=_build_runtime_model_features(
                extra,
                str(runtime_config.model_name or ""),
                "anthropic",
            ),
            metadata={
                "runtime_config_id": str(runtime_config.id),
                "provider_style": "anthropic",
                "pricing": extra.get("pricing") or {},
            },
        )

    def _load_gemini_runtime_language_model(
            self,
            runtime_config: UserRuntimeConfig,
            parameters: dict[str, Any],
    ) -> BaseLanguageModel:
        """根据用户运行配置加载Gemini聊天模型。"""
        extra = cast(dict[str, Any], runtime_config.extra or {})
        url = str(runtime_config.url or "")
        api_key = str(runtime_config.api_key or "")
        client_options = {"api_endpoint": url} if url else None
        return GeminiChatModel(
            model=str(runtime_config.model_name or ""),
            api_key=SecretStr(api_key) if api_key else None,
            client_options=client_options,
            temperature=parameters.get("temperature", extra.get("temperature", 0.7)),
            top_p=parameters.get("top_p", extra.get("top_p")),
            max_tokens=parameters.get("max_tokens", extra.get("max_tokens", 1024)),
            features=_build_runtime_model_features(
                extra,
                str(runtime_config.model_name or ""),
                "gemini",
            ),
            metadata={
                "runtime_config_id": str(runtime_config.id),
                "provider_style": "gemini",
                "pricing": extra.get("pricing") or {},
            },
        )

    def _load_ollama_runtime_language_model(
            self,
            runtime_config: UserRuntimeConfig,
            parameters: dict[str, Any],
    ) -> BaseLanguageModel:
        """根据用户运行配置加载Ollama原生聊天模型。"""
        extra = cast(dict[str, Any], runtime_config.extra or {})
        base_url = _normalize_ollama_base_url(str(runtime_config.url or ""))
        api_key = str(runtime_config.api_key or "")
        client_kwargs = {}
        if api_key:
            client_kwargs["headers"] = {"Authorization": f"Bearer {api_key}"}

        return OllamaChatModel(
            model=str(runtime_config.model_name or ""),
            base_url=base_url,
            client_kwargs=client_kwargs,
            temperature=parameters.get("temperature", extra.get("temperature", 0.7)),
            top_p=parameters.get("top_p", extra.get("top_p")),
            num_predict=parameters.get("num_predict", parameters.get("max_tokens", extra.get("max_tokens", 1024))),
            features=_build_runtime_model_features(
                extra,
                str(runtime_config.model_name or ""),
                "ollama",
            ),
            metadata={
                "runtime_config_id": str(runtime_config.id),
                "provider_style": "ollama",
                "pricing": extra.get("pricing") or {},
            },
        )

def _normalize_ollama_base_url(url: str | None) -> str:
    """将 OpenAI-compatible Ollama URL 归一为原生 Ollama 服务根地址。"""
    if not url:
        return "http://localhost:11434"
    normalized = url.rstrip("/")
    if normalized.endswith("/api"):
        return normalized[:-4]
    if normalized.endswith("/v1"):
        return normalized[:-3]
    return normalized


def _normalize_runtime_provider_style(value: Any) -> str:
    """Normalize provider aliases left by older runtime-config UI versions."""
    normalized = str(value or "openai").strip().lower()
    # Older UI versions persisted the Ollama option as ``llama``. Keep old
    # user configurations runnable while the supported public provider set
    # remains OpenAI, Anthropic, Gemini, and Ollama.
    return "ollama" if normalized == "llama" else normalized


def _build_runtime_model_features(
        extra: dict[str, Any],
        model_name: str = "",
        provider_style: str = "",
) -> list[ModelFeature]:
    features = [
        ModelFeature.AGENT_THOUGHT,
    ]
    # AgentOS Agent 统一使用原生 function/tool calling，旧 ReAct 兼容路径已移除。
    features.append(ModelFeature.TOOL_CALL)
    if _runtime_model_supports_image_input(extra, model_name, provider_style):
        features.append(ModelFeature.IMAGE_INPUT)
    return features


def _runtime_model_supports_image_input(
        extra: dict[str, Any],
        model_name: str = "",
        provider_style: str = "",
) -> bool:
    """根据运行配置显式字段和常见视觉模型名判断是否支持图片输入。"""
    if "image_input" in extra:
        return bool(extra.get("image_input"))
    if "vision" in extra:
        return bool(extra.get("vision"))
    if "multimodal" in extra:
        return bool(extra.get("multimodal"))

    normalized_model = str(model_name or "").lower()
    normalized_provider = str(provider_style or "").lower()

    if normalized_provider == "gemini":
        return True

    vision_markers = (
        "gpt-4o",
        "gpt-4.1",
        "gpt-5",
        "o3",
        "o4",
        "claude-3",
        "claude-4",
        "gemini",
        "qwen-vl",
        "qwen2-vl",
        "qwen2.5-vl",
        "qwen-omni",
        "glm-4v",
        "glm-4.5v",
        "llava",
        "vision",
        "pixtral",
        "minicpm-v",
        "internvl",
    )
    return any(marker in normalized_model for marker in vision_markers)
