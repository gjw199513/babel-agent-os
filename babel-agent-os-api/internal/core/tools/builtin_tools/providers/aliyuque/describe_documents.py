#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : describe_documents.py
"""
from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from internal.lib.helper import add_attribute
import requests
import os


class DescribeDocumentsArgsSchema(BaseModel):
    book_id: str = Field(description="知识库ID")
    offset: Optional[int] = Field(default=0, description="分页偏移量")
    limit: Optional[int] = Field(default=20, description="每页数量")


@add_attribute("args_schema", DescribeDocumentsArgsSchema)
def describe_documents(**kwargs) -> BaseTool:
    """返回语雀获取文档列表的LangChain工具"""
    class DescribeDocumentsTool(BaseTool):
        name: str = "describe_documents"
        description: str = "获取语雀知识库中的文档列表"
        args_schema: type[BaseModel] = DescribeDocumentsArgsSchema

        def _run(self, book_id: str, offset: int = 0, limit: int = 20) -> str:
            token = os.getenv("ALIYUQUE_API_KEY", kwargs.get("api_key"))
            if not token:
                raise ValueError("ALIYUQUE_API_KEY is required")

            session = requests.Session()
            session.headers.update({
                "Accept": "application/json",
                "X-Auth-Token": token
            })

            response = session.get(
                f"https://www.yuque.com/api/v2/repos/{book_id}/docs",
                params={"offset": offset, "limit": limit}
            )
            response.raise_for_status()
            return response.text

    return DescribeDocumentsTool()
