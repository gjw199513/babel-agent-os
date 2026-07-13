#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/13 12:10
@Author  : Open Source Contributors
@File    : siliconflow.py
"""
import os
from typing import Any, ClassVar, Type

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class SiliconFlowImageArgsSchema(BaseModel):
    """SiliconFlow图像生成工具参数"""
    prompt: str = Field(..., description="图像生成提示词，详细描述您想要生成的图像")
    # model: str = Field(
    #     default="flux-sd15",
    #     description="模型选择，可选值：flux-sd15、flux-v2-sd15、sd15、sd21、sdxl、flux"
    # )
    # n_images: int = Field(default=1, description="生成图像数量")
    # negative_prompt: str = Field(default="", description="反向提示词，描述您不想在图像中出现的内容")
    # dimensions: str = Field(default="1024x1024", description="图像尺寸，格式为'宽x高'")


class SiliconFlowImageTool(BaseTool):
    """SiliconFlow图像生成工具"""

    name: str = "siliconflow_image"
    description: str = "使用SiliconFlow（硅基流动）生成高质量图像，支持多种模型"
    args_schema: Type[BaseModel] = SiliconFlowImageArgsSchema

    # SiliconFlow API URL
    API_URL: ClassVar[str] = "https://api.siliconflow.cn/v1/image/generations"

    # 支持的模型列表
    SUPPORTED_MODELS: ClassVar[list[str]] = [
        "black-forest-labs/FLUX.1-dev",  # 默认模型
        "flux-v2-sd15",  # Flux V2版本
        "sd15",  # Stable Diffusion 1.5
        "sd21",  # Stable Diffusion 2.1
        "sdxl",  # Stable Diffusion XL
        "flux",  # Flux最新版本
    ]

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行图像生成"""
        try:
            # 提取参数
            prompt = kwargs.get("prompt", "")
            model = kwargs.get("model", "black-forest-labs/FLUX.1-dev")
            n_images = kwargs.get("n_images", 1)
            negative_prompt = kwargs.get("negative_prompt", "")
            dimensions = kwargs.get("dimensions", "1024x1024")

            # 验证必要参数
            if not prompt:
                return "提示词不能为空，请提供详细的图像描述"

            if model not in self.SUPPORTED_MODELS:
                valid_models = ", ".join(self.SUPPORTED_MODELS)
                return f"不支持的模型类型，有效的选项为: {valid_models}"

            # 解析尺寸
            try:
                width, height = map(int, dimensions.split("x"))
                if width <= 0 or height <= 0:
                    return "图像尺寸必须为正数"
            except ValueError:
                return "图像尺寸格式错误，应为'宽x高'，如'1024x1024'"

            # 获取API密钥
            api_key = os.getenv("SILICONFLOW_API_KEY")
            if not api_key:
                return "未设置SiliconFlow API密钥，请设置SILICONFLOW_API_KEY环境变量"

            # 构建请求负载
            payload = {
                "prompt": prompt,
                "model": model,
                "n_images": n_images,
                "dimensions": {
                    "width": width,
                    "height": height
                }
            }

            # 添加负面提示词(如果有)
            if negative_prompt:
                payload["negative_prompt"] = negative_prompt

            # 发送请求
            response = requests.post(
                self.API_URL,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}"
                },
                json=payload,
                timeout=60  # 超时设置为60秒
            )

            # 处理响应
            if response.status_code != 200:
                return f"图像生成失败: {response.text}"

            # 解析响应
            data = response.json()

            # 获取图像数据
            images = data.get("images", [])
            if not images:
                return "未能生成任何图像"

            # 处理单张或多张图像
            if n_images == 1:
                # 返回单张图像的base64直接数据
                return f"data:image/png;base64,{images[0]}"
            else:
                # 返回多张图像的JSON格式数据
                image_urls = [f"data:image/png;base64,{img}" for img in images]
                return str(image_urls)

        except requests.exceptions.RequestException as e:
            return f"请求SiliconFlow API时出错: {str(e)}"
        except Exception as e:
            return f"图像生成过程中出错: {str(e)}"

    async def _arun(self, *args: Any, **kwargs: Any) -> str:
        """异步执行图像生成（调用同步方法）"""
        return self._run(*args, **kwargs)


@add_attribute("args_schema", SiliconFlowImageArgsSchema)
def siliconflow_image(**kwargs) -> BaseTool:
    """返回SiliconFlow图像生成工具"""
    return SiliconFlowImageTool()
