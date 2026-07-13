#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 10:40
@Author  : Open Source Contributors
@File    : audio.py
"""
import io
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class ASRInput(BaseModel):
    """语音识别(ASR)工具输入参数"""
    audio_file: str = Field(description="音频文件路径或URL，支持mp3、wav等格式")
    model: str = Field(
        default="openai#whisper-1",
        description="语音识别模型，格式为'provider#model_name'"
    )


class TTSInput(BaseModel):
    """语音合成(TTS)工具输入参数"""
    text: str = Field(description="需要转换为语音的文本内容")
    model: str = Field(
        default="openai#tts-1",
        description="语音合成模型，格式为'provider#model_name'"
    )
    voice: str = Field(
        default="alloy",
        description="语音声音类型，如alloy、echo、fable、onyx、nova、shimmer等"
    )


class ASRTool(BaseTool):
    """语音识别(ASR)工具"""
    name: str = "speech_to_text"
    description: str = "一个将语音转换为文本的工具，支持多种语言识别"
    args_schema: type[BaseModel] = ASRInput

    def _run(self, audio_file: str, model: str = "openai#whisper-1") -> str:
        """运行语音识别工具"""
        try:
            # 模拟语音识别过程
            # 实际实现中应当调用相应的语音识别服务
            provider, model_name = model.split("#")

            # 这里是模拟的识别结果
            result = "这是从音频中识别出的文本内容。在实际实现中，应当通过调用相应的语音识别服务来获取结果。"

            return result
        except Exception as e:
            return f"语音识别失败: {str(e)}"


class TTSTool(BaseTool):
    """语音合成(TTS)工具"""
    name: str = "text_to_speech"
    description: str = "一个将文本转换为语音的工具，支持多种语言和声音类型"
    args_schema: type[BaseModel] = TTSInput

    def _run(self, text: str, model: str = "openai#tts-1", voice: str = "alloy") -> str:
        """运行语音合成工具"""
        try:
            # 模拟语音合成过程
            # 实际实现中应当调用相应的语音合成服务
            provider, model_name = model.split("#")

            # 这里返回的应该是音频数据或URL，但这里仅作示例
            audio_url = "https://example.com/audio/generated_speech.wav"

            return f"语音已生成，可以通过以下链接访问: {audio_url}"
        except Exception as e:
            return f"语音合成失败: {str(e)}"


@add_attribute("args_schema", ASRInput)
def speech_to_text(**kwargs) -> BaseTool:
    """返回语音识别(ASR)工具"""
    return ASRTool()


@add_attribute("args_schema", TTSInput)
def text_to_speech(**kwargs) -> BaseTool:
    """返回语音合成(TTS)工具"""
    return TTSTool()
