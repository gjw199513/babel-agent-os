#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : update_document.py
"""
from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from internal.lib.helper import add_attribute
import requests
import os


class UpdateDocumentArgsSchema(BaseModel):
    book_id: str = Field(description="知识库ID")
    doc_id: str = Field(description="文档ID")
    title: Optional[str] = Field(description="文档标题")
    slug: Optional[str] = Field(description="文档路径")
    body: Optional[str] = Field(description="文档内容")
    format: Optional[str] = Field(description="文档格式")
    public: Optional[int] = Field(description="是否公开")


@add_attribute("args_schema", UpdateDocumentArgsSchema)
def update_document(**kwargs) -> BaseTool:
    """返回语雀更新文档的LangChain工具"""
    class UpdateDocumentTool(BaseTool):
        name: str = "update_document"
        description: str = "更新语雀知识库中的文档"
        args_schema: type[BaseModel] = UpdateDocumentArgsSchema

        def _run(self, book_id: str, doc_id: str, title: Optional[str] = None,
                slug: Optional[str] = None, body: Optional[str] = None,
                format: Optional[str] = None, public: Optional[int] = None) -> str:
            token = os.getenv("ALIYUQUE_API_KEY", kwargs.get("api_key"))
            if not token:
                raise ValueError("ALIYUQUE_API_KEY is required")

            session = requests.Session()
            session.headers.update({
                "Accept": "application/json",
                "X-Auth-Token": token,
                "Content-Type": "application/json"
            })

            data = {}
            if title is not None:
                data["title"] = title
            if slug is not None:
                data["slug"] = slug
            if body is not None:
                data["body"] = body
            if format is not None:
                data["format"] = format
            if public is not None:
                data["public"] = public

            response = session.put(
                f"https://www.yuque.com/api/v2/repos/{book_id}/docs/{doc_id}",
                json=data
            )
            response.raise_for_status()
            return response.text

    return UpdateDocumentTool()
