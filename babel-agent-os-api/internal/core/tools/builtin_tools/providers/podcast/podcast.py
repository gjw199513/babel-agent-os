#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/13 10:00
@Author  : Open Source Contributors
@File    : podcast.py
"""
import os
from typing import Type, Any, Dict, List, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class PodcastGeneratorArgsSchema(BaseModel):
    script: str = Field(description="播客脚本内容，多个主持人之间的对话以换行分隔")
    host1_voice: str = Field(default="onyx", description="主持人1的声音类型，可选alloy,echo,fable,onyx,nova,shimmer")
    host2_voice: str = Field(default="nova", description="主持人2的声音类型，可选alloy,echo,fable,onyx,nova,shimmer")
    background_music: Optional[str] = Field(default=None, description="背景音乐URL，可选")


class PodcastGeneratorTool(BaseTool):
    """播客生成工具"""
    name: str = "podcast_generator"
    description: str = "将文本脚本转换为播客音频，支持多位主持人对话"
    args_schema: Type[BaseModel] = PodcastGeneratorArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """生成播客音频"""
        try:
            # 获取参数
            script = kwargs.get("script", "").strip()
            host1_voice = kwargs.get("host1_voice", "onyx")
            host2_voice = kwargs.get("host2_voice", "nova")
            background_music = kwargs.get("background_music")

            if not script:
                return "脚本不能为空"

            # 分割脚本为多行
            script_lines = [line for line in script.split("\n") if line.strip()]

            if not script_lines:
                return "脚本解析后为空，请检查格式"

            # 模拟生成播客
            total_lines = len(script_lines)
            return f"播客生成成功，共处理{total_lines}行对话内容（实际语音生成库未安装，这是模拟响应）"

        except Exception as e:
            return f"生成播客时出错: {str(e)}"


@add_attribute("args_schema", PodcastGeneratorArgsSchema)
def podcast_generator(**kwargs) -> BaseTool:
    """返回播客生成工具"""
    return PodcastGeneratorTool()
