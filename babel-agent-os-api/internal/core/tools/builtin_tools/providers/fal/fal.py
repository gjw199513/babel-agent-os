#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:00
@Author  : Open Source Contributors
@File    : fal.py
"""
from typing import Type, Any

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class FalArgsSchema(BaseModel):
    prompt: str = Field(description="生成图像的文本提示词")
    image_size: str = Field(default="landscape_4_3", description="图像尺寸，可选：square_hd, square, portrait_4_3, portrait_16_9, landscape_4_3, landscape_16_9")
    num_images: int = Field(default=1, description="生成图像的数量，范围1-4")


class FalTool(BaseTool):
    """FAL图像生成工具"""
    name: str = "fal"
    description: str = "使用FAL的FLUX.1模型从文本提示词生成高质量图像"
    args_schema: Type[BaseModel] = FalArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """根据传入的参数调用FAL API来生成图像"""
        try:
            # 获取API密钥
            fal_api_key = self.credentials.get("fal_api_key")
            if not fal_api_key:
                return "FAL API密钥未配置"

            # 准备请求头和请求体
            headers = {
                "Authorization": f"Key {fal_api_key}",
                "Content-Type": "application/json",
            }

            prompt = kwargs.get("prompt", "")
            sanitized_prompt = prompt.replace("\\", "")  # 移除提示词中可能导致错误的反斜杠

            payload = {
                "prompt": sanitized_prompt,
                "image_size": kwargs.get("image_size", "landscape_4_3"),
                "num_inference_steps": 28,
                "guidance_scale": 3.5,
                "num_images": kwargs.get("num_images", 1),
                "enable_safety_checker": True,
                "sync_mode": False,
            }

            url = "https://fal.run/fal-ai/flux/dev"

            # 发送请求
            response = requests.post(url, json=payload, headers=headers)
            response.raise_for_status()

            # 返回结果
            result = response.json()
            return result
        except Exception as e:
            return f"使用FAL生成图像失败: {str(e)}"


@add_attribute("args_schema", FalArgsSchema)
def fal(**kwargs) -> BaseTool:
    """返回FAL图像生成工具"""
    return FalTool()
