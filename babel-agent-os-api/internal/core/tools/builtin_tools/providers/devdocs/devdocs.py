#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 21:30
@Author  : Open Source Contributors
@File    : devdocs.py
"""
from typing import Any, Dict, List, Optional, Union

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class SearchDevDocsInput(BaseModel):
    """DevDocs查询工具输入参数"""
    doc: str = Field(description="文档名称，例如'python~3.12'、'css'等")
    topic: str = Field(description="主题路径，例如'library/code'")


class SearchDevDocsTool(BaseTool):
    """DevDocs查询工具"""
    name: str = "searchDevDocs"
    description: str = "一个从DevDocs获取官方开发者文档的工具"
    args_schema: type[BaseModel] = SearchDevDocsInput

    def _run(self, doc: str, topic: str) -> str:
        """运行DevDocs查询工具"""
        # 验证参数
        if not doc:
            return "请提供文档名称"

        if not topic:
            return "请提供主题路径"

        # 构建请求URL
        url = f"https://documents.devdocs.io/{doc}/{topic}.html"

        try:
            # 发送请求
            response = requests.get(url)
            response.raise_for_status()

            # 提取并处理内容
            content = response.text

            # 由于原始文档内容可能很长，这里只返回一个简短的摘要
            # 在实际应用中，可能需要进行更高级的文档处理
            max_length = 1000
            if len(content) > max_length:
                summary = content[:max_length] + "...(内容已截断，完整内容请访问DevDocs)"
            else:
                summary = content

            return f"已找到文档内容：\n\n{summary}"

        except requests.exceptions.RequestException as e:
            return f"获取文档失败: {str(e)}"
        except Exception as e:
            return f"处理文档时出错: {str(e)}"


@add_attribute("args_schema", SearchDevDocsInput)
def searchDevDocs(**kwargs) -> BaseTool:
    """返回DevDocs查询工具"""
    return SearchDevDocsTool()
