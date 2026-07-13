#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 10:20
@Author  : Open Source Contributors
@File    : arxiv.py
"""
import logging
from typing import Any, Optional, List, Dict

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class ArxivSearchInput(BaseModel):
    """ArXiv搜索工具的输入参数"""
    query: str = Field(description="搜索查询，可以是论文关键词、作者姓名或ArXiv ID")
    top_k_results: int = Field(default=3, description="返回的最大结果数量")
    doc_content_chars_max: int = Field(default=4000, description="每篇文章摘要的最大字符数")


@add_attribute("args_schema", ArxivSearchInput)
def arxiv_search(*args, **kwargs) -> BaseTool:
    """返回ArXiv搜索工具，实际功能尚未实现"""
    class ArxivSearchTool(BaseTool):
        """ArXiv搜索工具"""
        name: str = "arxiv_search"
        description: str = "一个用于搜索ArXiv学术论文库的工具，可以查找最新的科学研究论文"
        args_schema: type[BaseModel] = ArxivSearchInput

        def _run(
            self,
            query: str,
            top_k_results: int = 3,
            doc_content_chars_max: int = 4000
        ) -> str:
            """运行ArXiv搜索工具（当前仅返回占位信息）"""
            return {
                "message": "ArXiv搜索功能尚未实现，请安装arxiv依赖后使用",
                "query": query,
                "top_k_results": top_k_results,
                "doc_content_chars_max": doc_content_chars_max
            }

    return ArxivSearchTool()
