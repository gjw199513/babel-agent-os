#!/usr/bin/env python
# -*- coding: utf-8 -*-
import json
from typing import Any


class AgentSeekChatMessageUsageAdapter:
    """AgentSeek 风格的对话消息 usage 采集适配器。

    AgentSeek 负责把不同模型/LangChain返回的 usage 元数据归一化成
    Babel Agent OS 消息统计字段；真实 token 数据仍以模型供应商或 LangChain
    暴露的 metadata 为准。
    """

    collector = "agentseek"
    source = "chat_message_usage"

    @classmethod
    def count_message_tokens(
            cls,
            llm: Any,
            input_messages: list[Any],
            output_message: Any,
    ) -> tuple[int, int]:
        """优先使用provider usage，拿不到时回退到LangChain token counting。"""
        usage_input_tokens, usage_output_tokens, usage_total_tokens = cls.extract_langchain_usage(output_message)

        input_token_count = usage_input_tokens
        output_token_count = usage_output_tokens

        if input_token_count == 0:
            try:
                input_token_count = int(llm.get_num_tokens_from_messages(input_messages) or 0)
            except Exception:
                input_token_count = 0
        if input_token_count == 0:
            input_token_count = cls._estimate_messages_tokens(input_messages)

        if output_token_count == 0:
            if usage_total_tokens > 0 and input_token_count > 0:
                output_token_count = max(usage_total_tokens - input_token_count, 0)
            else:
                try:
                    output_token_count = int(llm.get_num_tokens_from_messages([output_message]) or 0)
                except Exception:
                    output_token_count = 0
        if output_token_count == 0:
            output_token_count = cls._estimate_messages_tokens([output_message])

        return input_token_count, output_token_count

    @classmethod
    def extract_langchain_usage(cls, message: Any) -> tuple[int, int, int]:
        """从 LangChain AIMessage/AIMessageChunk metadata 中提取 token usage。"""
        usage_metadata = getattr(message, "usage_metadata", None)
        if isinstance(usage_metadata, dict):
            tokens = cls._read_usage_dict(usage_metadata)
            if tokens[2] > 0:
                return tokens

        response_metadata = getattr(message, "response_metadata", None)
        if isinstance(response_metadata, dict):
            for key in ("token_usage", "usage", "usage_metadata"):
                usage = response_metadata.get(key)
                if isinstance(usage, dict):
                    tokens = cls._read_usage_dict(usage)
                    if tokens[2] > 0:
                        return tokens

            tokens = cls._read_usage_dict(response_metadata)
            if tokens[2] > 0:
                return tokens

        return 0, 0, 0

    @classmethod
    def build_usage_metadata(
            cls,
            prompt_tokens: int,
            completion_tokens: int,
    ) -> dict[str, Any]:
        total_tokens = int(prompt_tokens or 0) + int(completion_tokens or 0)
        return {
            "collector": cls.collector,
            "source": cls.source,
            "prompt_tokens": int(prompt_tokens or 0),
            "completion_tokens": int(completion_tokens or 0),
            "total_tokens": total_tokens,
            "agentseek_mode": "local_chat_message_usage",
        }

    @classmethod
    def _read_usage_dict(cls, usage: dict[str, Any]) -> tuple[int, int, int]:
        input_tokens = cls._to_int(
            usage.get("input_tokens")
            or usage.get("prompt_tokens")
            or usage.get("prompt_eval_count")
        )
        output_tokens = cls._to_int(
            usage.get("output_tokens")
            or usage.get("completion_tokens")
            or usage.get("eval_count")
        )
        total_tokens = cls._to_int(usage.get("total_tokens"))
        if total_tokens == 0:
            total_tokens = input_tokens + output_tokens
        return input_tokens, output_tokens, total_tokens

    @staticmethod
    def _to_int(value: Any) -> int:
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0

    @classmethod
    def _estimate_messages_tokens(cls, messages: list[Any]) -> int:
        text = "".join(cls._message_text(message) for message in messages)
        if not text:
            return 0
        cjk_count = sum(1 for char in text if cls._is_cjk_char(char))
        ascii_text_count = sum(1 for char in text if char.isascii() and char.isalnum())
        other_count = sum(1 for char in text if not char.isspace()) - cjk_count - ascii_text_count
        return max(1, cjk_count + (ascii_text_count + 3) // 4 + (other_count + 1) // 2)

    @classmethod
    def _message_text(cls, message: Any) -> str:
        content = getattr(message, "content", message)
        tool_calls = getattr(message, "tool_calls", None)
        tool_text = json.dumps(tool_calls, ensure_ascii=False, default=str) if tool_calls else ""
        if isinstance(content, str):
            return content + tool_text
        if isinstance(content, list):
            parts: list[str] = []
            for chunk in content:
                if isinstance(chunk, str):
                    parts.append(chunk)
                elif isinstance(chunk, dict):
                    value = chunk.get("text") or chunk.get("content") or ""
                    if isinstance(value, str):
                        parts.append(value)
            return "".join(parts) + tool_text
        return str(content or "") + tool_text

    @staticmethod
    def _is_cjk_char(char: str) -> bool:
        return "\u4e00" <= char <= "\u9fff"
