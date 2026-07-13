#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 17:00
@Author  : Open Source Contributors
@File    : getimgai.py
"""
import json
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GetimgaiGenerateArgsSchema(BaseModel):
    prompt: str = Field(description="图像生成提示词")
    negative_prompt: Optional[str] = Field(default=None, description="负面提示词，指定不希望出现在图像中的内容")
    width: int = Field(default=1024, description="图像宽度，支持512-2048")
    height: int = Field(default=1024, description="图像高度，支持512-2048")
    num_images: int = Field(default=1, description="生成图像数量，范围1-4")


class GetimgaiGenerateTool(BaseTool):
    """Getimgai图像生成工具"""
    name: str = "getimgai_generate"
    description: str = "使用Getimgai服务生成AI图像"
    args_schema: Type[BaseModel] = GetimgaiGenerateArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """生成AI图像"""
        try:
            # 获取参数
            prompt = kwargs.get("prompt", "")
            negative_prompt = kwargs.get("negative_prompt", "")
            width = kwargs.get("width", 1024)
            height = kwargs.get("height", 1024)
            num_images = kwargs.get("num_images", 1)

            if not prompt:
                return "图像生成提示词不能为空"

            # 验证尺寸
            if width < 512 or width > 2048 or height < 512 or height > 2048:
                return "图像尺寸必须在512-2048之间"

            # 验证图像数量
            if num_images < 1 or num_images > 4:
                return "生成图像数量必须在1-4之间"

            # 获取API密钥
            api_key = self.credentials.get("getimgai_api_key", "")

            if not api_key:
                return "缺少Getimgai API凭证信息"

            # 构建API请求
            url = "https://api.getimg.ai/v1/stable-diffusion/text-to-image"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}"
            }

            payload = {
                "model": "realistic-vision-v5.1",  # 使用真实视觉模型
                "prompt": prompt,
                "width": width,
                "height": height,
                "num_images": num_images
            }

            # 添加负面提示词（如果有）
            if negative_prompt:
                payload["negative_prompt"] = negative_prompt

            # 发送请求
            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()
            result = response.json()

            # 提取图像URL
            image_urls = []
            for image in result.get("images", []):
                image_url = image.get("url", "")
                if image_url:
                    image_urls.append(image_url)

            if not image_urls:
                return "生成图像失败，未获取到图像URL"

            # 构建结果文本
            generation_result = f"成功生成 {len(image_urls)} 张图像:\n\n"

            for i, url in enumerate(image_urls, 1):
                generation_result += f"图像 {i}: {url}\n\n"

            return generation_result

        except Exception as e:
            return f"Getimgai图像生成失败: {str(e)}"


@add_attribute("args_schema", GetimgaiGenerateArgsSchema)
def getimgai_generate(**kwargs) -> BaseTool:
    """返回Getimgai图像生成工具"""
    return GetimgaiGenerateTool()
