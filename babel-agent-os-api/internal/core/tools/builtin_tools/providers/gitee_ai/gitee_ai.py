#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 16:00
@Author  : Open Source Contributors
@File    : gitee_ai.py
"""
import json
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GiteeAiCodeArgsSchema(BaseModel):
    query: str = Field(description="代码相关问题或需求描述")
    language: Optional[str] = Field(default=None, description="代码语言，例如：python、java、go等")


class GiteeAiCodeTool(BaseTool):
    """Gitee AI代码助手工具"""
    name: str = "gitee_ai_code"
    description: str = "使用Gitee AI代码助手解决代码问题或生成代码"
    args_schema: Type[BaseModel] = GiteeAiCodeArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """使用Gitee AI生成代码或解答代码问题"""
        try:
            # 获取参数
            query = kwargs.get("query", "")
            language = kwargs.get("language")

            if not query:
                return "问题或需求描述不能为空"

            # 获取API密钥
            api_key = self.credentials.get("gitee_ai_token", "")

            if not api_key:
                return "缺少Gitee AI API凭证信息"

            # 构建查询内容
            prompt = query
            if language:
                prompt = f"使用{language}语言: {query}"

            # 构建API请求
            url = "https://open.gitee.com/api/v5/ai/copilot"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}"
            }

            payload = {
                "model": "copilot_pro",
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            }

            # 发送请求
            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()
            result = response.json()

            # 处理响应结果
            content = result.get("choices", [{}])[0].get("message", {}).get("content", "")

            if not content:
                return "未能获取到有效的回答"

            # 构建结果文本
            result_text = f"Gitee AI回答:\n\n{content}"

            return result_text

        except Exception as e:
            return f"Gitee AI代码助手调用失败: {str(e)}"


@add_attribute("args_schema", GiteeAiCodeArgsSchema)
def gitee_ai_code(**kwargs) -> BaseTool:
    """返回Gitee AI代码助手工具"""
    return GiteeAiCodeTool()
