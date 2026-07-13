#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : describe_document_content.py
"""
from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from internal.lib.helper import add_attribute
import requests
import os


class DescribeDocumentContentArgsSchema(BaseModel):
    book_id: str = Field(description="知识库ID")
    doc_id: str = Field(description="文档ID")
    raw: Optional[int] = Field(default=0, description="是否返回原始格式，0 为否，1 为是")


@add_attribute("args_schema", DescribeDocumentContentArgsSchema)
def describe_document_content(**kwargs) -> BaseTool:
    """返回语雀获取文档内容的LangChain工具"""
    class DescribeDocumentContentTool(BaseTool):
        name: str = "describe_document_content"
        description: str = "获取语雀知识库中指定文档的内容"
        args_schema: type[BaseModel] = DescribeDocumentContentArgsSchema

        def _run(self, book_id: str, doc_id: str, raw: int = 0) -> str:
            token = os.getenv("ALIYUQUE_API_KEY", kwargs.get("api_key"))
            if not token:
                raise ValueError("ALIYUQUE_API_KEY is required")

            session = requests.Session()
            session.headers.update({
                "Accept": "application/json",
                "X-Auth-Token": token
            })

            response = session.get(
                f"https://www.yuque.com/api/v2/repos/{book_id}/docs/{doc_id}",
                params={"raw": raw}
            )
            response.raise_for_status()
            return response.text

    return DescribeDocumentContentTool()
