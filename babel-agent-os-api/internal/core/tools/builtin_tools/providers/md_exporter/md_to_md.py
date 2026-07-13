#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_md.py
"""

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute


class MdToMdArgsSchema(BaseModel):
    md_text: str = Field(description="要处理的Markdown文本内容")


@add_attribute("args_schema", MdToMdArgsSchema)
def md_to_md(**kwargs) -> BaseTool:
    """返回处理Markdown文本的工具"""
    return MdToMdTool()


class MdToMdTool(BaseTool):
    name: str = "md_to_md"
    description: str = "一个处理Markdown文本的工具，返回格式化后的Markdown"
    args_schema: type[BaseModel] = MdToMdArgsSchema

    def _run(self, md_text: str, **kwargs) -> str:
        try:
            # 只有在工具被调用时才导入
            import re

            if not md_text:
                raise ValueError("输入的Markdown文本为空")

            # 这是一个简单的实现，我们可以添加更多的格式化功能
            # 例如：统一标题格式、处理链接、表格格式化等

            # 去除多余的空行
            md_text = re.sub(r'\n{3,}', '\n\n', md_text)

            # 确保标题前后有空行
            md_text = re.sub(r'([^\n])(#{1,6} )', r'\1\n\2', md_text)
            md_text = re.sub(r'(#{1,6} .+?)(\n[^#\n])', r'\1\n\2', md_text)

            # 确保代码块前后有空行
            md_text = re.sub(r'([^\n])(```)', r'\1\n\2', md_text)
            md_text = re.sub(r'(```\s*\n)([^`\n])', r'\1\n\2', md_text)

            return md_text

        except Exception as e:
            raise ToolException(f"处理Markdown文本失败: {str(e)}")
