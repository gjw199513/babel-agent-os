#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 15:30
@Author  : Open Source Contributors
@File    : cogview.py
"""
import random
from typing import Any, Dict, List, Optional, Union, Literal

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class CogView3Input(BaseModel):
    """CogView3工具输入参数"""
    prompt: str = Field(description="图像生成提示词，请尽可能详细地描述您想要生成的图像")
    size: Literal[
        "cogview_3", "square", "vertical_768", "vertical_864",
        "horizontal_1344", "horizontal_1152", "widescreen_1440", "tallscreen_720"
    ] = Field(
        default="square",
        description="图像尺寸"
    )
    quality: Literal["standard", "hd"] = Field(
        default="standard",
        description="图像质量，标准或高清"
    )
    style: Literal["vivid", "natural"] = Field(
        default="vivid",
        description="图像风格，生动或自然"
    )
    n: int = Field(
        default=1,
        description="生成图像的数量",
        ge=1,
        le=4
    )
    seed_id: Optional[str] = Field(
        default=None,
        description="随机种子ID，用于复现结果"
    )


class CogView3Tool(BaseTool):
    """CogView3图像生成工具"""
    name: str = "cogview3"
    description: str = "一个强大的文本到图像生成工具，可以根据提示词生成高质量图像"
    args_schema: type[BaseModel] = CogView3Input

    def _run(
        self,
        prompt: str,
        size: str = "square",
        quality: str = "standard",
        style: str = "vivid",
        n: int = 1,
        seed_id: Optional[str] = None
    ) -> str:
        """运行CogView3工具"""
        # 验证参数
        if not prompt:
            return "请提供图像生成提示词"

        if quality not in {"standard", "hd"}:
            return "无效的质量参数，请选择 'standard' 或 'hd'"

        if style not in {"natural", "vivid"}:
            return "无效的风格参数，请选择 'natural' 或 'vivid'"

        # 尺寸映射
        size_mapping = {
            "square": "1024x1024",
            "vertical_768": "768x1344",
            "vertical_864": "864x1152",
            "horizontal_1344": "1344x768",
            "horizontal_1152": "1152x864",
            "widescreen_1440": "1440x720",
            "tallscreen_720": "720x1440",
        }

        # 生成随机种子ID
        if not seed_id:
            seed_id = self._generate_random_id(8)

        # 这里应该调用实际的CogView API
        # 由于没有实际的API访问，返回一个模拟结果

        return f"""由于当前环境限制，无法调用实际的智谱AI CogView API。如需使用，请配置以下参数：

提示词: {prompt}
尺寸: {size_mapping.get(size, size) if size != "cogview_3" else "cogview-3 默认尺寸"}
数量: {n}
质量: {quality}
风格: {style}
种子ID: {seed_id}

您需要配置智谱AI API凭证才能使用此功能。"""

    @staticmethod
    def _generate_random_id(length=8) -> str:
        """生成随机ID"""
        characters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
        random_id = "".join(random.choices(characters, k=length))
        return random_id


@add_attribute("args_schema", CogView3Input)
def cogview3(**kwargs) -> BaseTool:
    """返回CogView3工具"""
    return CogView3Tool()
