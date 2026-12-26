#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:11
@Author  : gjw199513
@File    : eleven_labs_tts.py
"""
from langchain_community.tools import ElevenLabsTextToSpeechTool
from langchain_core.pydantic_v1 import BaseModel
from langchain.tools import Tool


class ElevenLabsTTSInput(BaseModel):
    text: str = "要转换的文本"
    voice_id: str = "声音ID"


def eleven_labs_tts() -> Tool:
    """A tool for converting text to speech using Eleven Labs."""
    return Tool(
        name="eleven_labs_tts",
        description="一个用于将文本转换为语音的工具。",
        func=ElevenLabsTextToSpeechTool().run,
        args_schema=ElevenLabsTTSInput
    ) 