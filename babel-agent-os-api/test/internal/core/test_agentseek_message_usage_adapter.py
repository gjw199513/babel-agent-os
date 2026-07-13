#!/usr/bin/env python
# -*- coding: utf-8 -*-
from internal.core.app.monitoring import AgentSeekChatMessageUsageAdapter


class FakeLLM:
    def get_num_tokens_from_messages(self, messages):
        return 999


class ZeroTokenLLM:
    def get_num_tokens_from_messages(self, messages):
        return 0


class OpenAIStyleMessage:
    usage_metadata = {
        "input_tokens": 11,
        "output_tokens": 5,
        "total_tokens": 16,
    }
    response_metadata = {}


class OllamaStyleMessage:
    usage_metadata = None
    response_metadata = {
        "prompt_eval_count": 12,
        "eval_count": 7,
    }


def test_agentseek_message_usage_adapter_reads_langchain_usage_metadata():
    assert AgentSeekChatMessageUsageAdapter.count_message_tokens(
        FakeLLM(),
        ["hello"],
        OpenAIStyleMessage(),
    ) == (11, 5)


def test_agentseek_message_usage_adapter_reads_ollama_response_metadata():
    assert AgentSeekChatMessageUsageAdapter.count_message_tokens(
        FakeLLM(),
        ["hello"],
        OllamaStyleMessage(),
    ) == (12, 7)


def test_agentseek_message_usage_adapter_builds_usage_metadata():
    assert AgentSeekChatMessageUsageAdapter.build_usage_metadata(3, 4) == {
        "collector": "agentseek",
        "source": "chat_message_usage",
        "prompt_tokens": 3,
        "completion_tokens": 4,
        "total_tokens": 7,
        "agentseek_mode": "local_chat_message_usage",
    }


def test_agentseek_message_usage_adapter_falls_back_to_text_estimate():
    assert AgentSeekChatMessageUsageAdapter.count_message_tokens(
        ZeroTokenLLM(),
        ["hello world"],
        "answer text",
    ) == (3, 3)


def test_agentseek_message_usage_adapter_estimates_cjk_text():
    assert AgentSeekChatMessageUsageAdapter.count_message_tokens(
        ZeroTokenLLM(),
        ["这是一个中文问题"],
        "这是一个中文回答",
    ) == (8, 8)
