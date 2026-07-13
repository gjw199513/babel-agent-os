#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/7 22:51
@Author  : Open Source Contributors
@File    : jina_tokenizer.py
"""
import os
import json
import requests
from typing import Any, ClassVar, Dict, Optional
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute


class JinaTokenizerArgsSchema(BaseModel):
    content: str = Field(description="要进行分词的文本内容")
    return_chunks: bool = Field(default=False, description="是否返回文本块")
    return_tokens: bool = Field(default=False, description="是否返回令牌信息")
    tokenizer: Optional[str] = Field(default=None, description="指定使用的分词器")


class JinaTokenizerTool(BaseTool):
    name: str = "jina_tokenizer"
    description: str = "用于文本分词的工具，可以计算令牌数量并返回令牌信息。"
    args_schema: type[BaseModel] = JinaTokenizerArgsSchema
    _jina_tokenizer_endpoint: ClassVar[str] = "https://tokenize.jina.ai/"

    def _run(self, content: str, return_chunks: bool = False, return_tokens: bool = False,
            tokenizer: Optional[str] = None) -> str:
        body = {"content": content}
        headers = {"Content-Type": "application/json"}

        # 首先尝试从环境变量获取 API 密钥
        api_key = os.environ.get("JINA_API_KEY", "")

        # 如果环境变量中没有，则检查是否作为参数传入
        if not api_key and hasattr(self, 'api_key') and self.api_key:
            api_key = self.api_key

        # 如果有 API 密钥，则添加到请求头中
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        else:
            # 如果没有 API 密钥，可能会返回 401 错误
            print("警告: 未提供 Jina API 密钥，请求可能会失败")

        if return_chunks:
            body["return_chunks"] = True
        if return_tokens:
            body["return_tokens"] = True
        if tokenizer:
            body["tokenizer"] = tokenizer

        try:
            response = requests.post(
                self._jina_tokenizer_endpoint,
                headers=headers,
                json=body
            )
            response.raise_for_status()
            return json.dumps(response.json(), ensure_ascii=False)
        except Exception as e:
            raise ToolException(f"Error with Jina Tokenizer: {str(e)}")


@add_attribute("args_schema", JinaTokenizerArgsSchema)
def jina_tokenizer(**kwargs) -> BaseTool:
    """返回Jina Tokenizer的LangChain工具"""
    tool = JinaTokenizerTool()

    # 从参数中获取 API 密钥
    if "JINA_API_KEY" in kwargs and kwargs.get("JINA_API_KEY"):
        tool.api_key = kwargs.get("JINA_API_KEY")

    return tool
