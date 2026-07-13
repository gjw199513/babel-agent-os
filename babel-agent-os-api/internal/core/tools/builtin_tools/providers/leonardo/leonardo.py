#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/14 15:20
@Author  : Open Source Contributors
@File    : leonardo.py
"""
from typing import Type, Any, Dict, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class LeonardoGenerateArgsSchema(BaseModel):
    prompt: str = Field(description="生成图像的提示词")
    negative_prompt: Optional[str] = Field(default=None, description="负面提示词，描述不希望在图像中出现的内容")
    num_images: int = Field(default=1, description="生成图像的数量")
    width: int = Field(default=512, description="图像宽度")
    height: int = Field(default=512, description="图像高度")


class LeonardoGenerateTool(BaseTool):
    """Leonardo AI 图像生成工具"""
    name: str = "leonardo_generate"
    description: str = "使用Leonardo AI生成图像"
    args_schema: Type[BaseModel] = LeonardoGenerateArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """生成图像"""
        try:
            # 获取参数
            prompt = kwargs.get("prompt", "")

            if not prompt:
                return "提示词不能为空"

            # 获取API密钥
            api_key = self.credentials.get("leonardo_api_key", "")

            if not api_key:
                return "缺少Leonardo API密钥"

            # 模拟API调用
            return f"已提交图像生成请求，提示词: {prompt}。实际接口尚未实现，请完善代码。"

        except Exception as e:
            return f"图像生成失败: {str(e)}"


@add_attribute("args_schema", LeonardoGenerateArgsSchema)
def leonardo_generate(**kwargs) -> BaseTool:
    """返回Leonardo AI图像生成工具"""
    return LeonardoGenerateTool()
