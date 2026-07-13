#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/13 12:00
@Author  : Open Source Contributors
@File    : stability.py
"""
import base64
import os
from typing import Any, ClassVar, Dict, Type

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class StabilityImageArgsSchema(BaseModel):
    """Stability AI图像生成工具参数"""
    prompt: str = Field(..., description="图像生成提示词，详细描述您想要生成的图像")
    # model: str = Field(default="core", description="模型选择，可选值: sd3, sd3-turbo, core")
    # aspect_ratio: str = Field(default="16:9", description="图像宽高比，如16:9, 1:1, 4:3等")
    # negative_prompt: str = Field(default="", description="反向提示词，描述您不想在图像中出现的内容")
    # seed: int = Field(default=0, description="随机种子，用于控制生成结果的一致性，0表示随机")


class BaseStabilityAuthorization:
    """Stability API授权基类"""

    def generate_authorization_headers(self, credentials: Dict[str, Any]) -> Dict[str, str]:
        """生成认证头信息"""
        api_key = credentials.get("api_key")
        if not api_key:
            raise ValueError("缺少Stability API密钥")

        return {
            "Authorization": f"Bearer {api_key}",
        }

    def sd_validate_credentials(self, credentials: Dict[str, Any]) -> None:
        """验证API凭证有效性"""
        try:
            # 简单的API密钥验证请求
            response = requests.get(
                "https://api.stability.ai/v1/user/account",
                headers=self.generate_authorization_headers(credentials),
            )

            if response.status_code != 200:
                raise ValueError(f"API密钥验证失败: {response.text}")
        except Exception as e:
            raise ValueError(f"无法连接到Stability API: {str(e)}")


class StabilityImageTool(BaseTool):
    """Stability AI图像生成工具"""

    name: str = "stability_image"
    description: str = "使用Stability AI生成高质量图像，支持多种模型和参数调整"
    args_schema: Type[BaseModel] = StabilityImageArgsSchema

    # 模型端点映射
    MODEL_ENDPOINT_MAP: ClassVar[dict[str, str]] = {
        "sd3": "https://api.stability.ai/v2beta/stable-image/generate/sd3",
        "sd3-turbo": "https://api.stability.ai/v2beta/stable-image/generate/sd3",
        "core": "https://api.stability.ai/v2beta/stable-image/generate/core",
    }

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行图像生成"""
        try:
            # 提取参数
            prompt = kwargs.get("prompt", "")
            model = kwargs.get("model", "core")
            aspect_ratio = kwargs.get("aspect_ratio", "16:9")
            negative_prompt = kwargs.get("negative_prompt", "")
            seed = kwargs.get("seed", 0)

            # 验证必要参数
            if not prompt:
                return "提示词不能为空，请提供详细的图像描述"

            if model not in self.MODEL_ENDPOINT_MAP:
                valid_models = ", ".join(self.MODEL_ENDPOINT_MAP.keys())
                return f"不支持的模型类型，有效的选项为: {valid_models}"

            # 获取API密钥
            api_key = os.getenv("STABILITY_API_KEY")
            if not api_key:
                return "未设置Stability API密钥，请设置STABILITY_API_KEY环境变量"

            # 构建请求负载
            payload = {
                "prompt": prompt,
                "aspect_ratio": aspect_ratio,
                "mode": "text-to-image",
                "seed": seed,
                "output_format": "png",
            }

            # 为特定模型添加额外参数
            if model in {"sd3", "sd3-turbo"}:
                payload["model"] = model

            if model != "sd3-turbo":
                payload["negative_prompt"] = negative_prompt

            # 发送请求
            response = requests.post(
                self.MODEL_ENDPOINT_MAP[model],
                headers={
                    "accept": "image/*",
                    "Authorization": f"Bearer {api_key}",
                },
                files={key: (None, str(value)) for key, value in payload.items()},
                timeout=(5, 60),  # 连接超时5秒，读取超时60秒
            )

            # 处理响应
            if response.status_code != 200:
                return f"图像生成失败: {response.text}"

            # 将图像转换为base64编码并返回完整的data URL
            image_base64 = base64.b64encode(response.content).decode('utf-8')
            return f"data:image/png;base64,{image_base64}"

        except requests.exceptions.RequestException as e:
            return f"请求Stability API时出错: {str(e)}"
        except Exception as e:
            return f"图像生成过程中出错: {str(e)}"

    async def _arun(self, *args: Any, **kwargs: Any) -> str:
        """异步执行图像生成（调用同步方法）"""
        return self._run(*args, **kwargs)


@add_attribute("args_schema", StabilityImageArgsSchema)
def stability_image(**kwargs) -> BaseTool:
    """返回Stability AI图像生成工具"""
    return StabilityImageTool()
