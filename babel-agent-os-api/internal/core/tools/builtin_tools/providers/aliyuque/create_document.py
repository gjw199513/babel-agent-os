#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : create_document.py
"""
from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from internal.lib.helper import add_attribute
import requests
import os


class CreateDocumentArgsSchema(BaseModel):
    book_id: str = Field(description="知识库ID")
    title: str = Field(description="文档标题")
    slug: Optional[str] = Field(description="文档路径，不填则自动生成")
    body: str = Field(description="文档内容，支持 Markdown 格式")
    format: str = Field(default="markdown", description="文档格式，支持 markdown 和 lake")
    public: Optional[int] = Field(default=0, description="是否公开，0 为私密，1 为公开")


@add_attribute("args_schema", CreateDocumentArgsSchema)
def create_document(**kwargs) -> BaseTool:
    """返回语雀创建文档的LangChain工具"""
    class CreateDocumentTool(BaseTool):
        name: str = "create_document"
        description: str = "在语雀知识库中创建文档"
        args_schema: type[BaseModel] = CreateDocumentArgsSchema

        def _run(self, book_id: str, title: str, body: str, slug: Optional[str] = None,
                format: str = "markdown", public: int = 0) -> str:
            token = os.getenv("ALIYUQUE_API_KEY", kwargs.get("api_key"))
            if not token:
                raise ValueError("ALIYUQUE_API_KEY is required")

            session = requests.Session()
            session.headers.update({
                "Accept": "application/json",
                "X-Auth-Token": token,
                "Content-Type": "application/json"
            })

            data = {
                "title": title,
                "body": body,
                "format": format,
                "public": public
            }
            if slug:
                data["slug"] = slug

            response = session.post(
                f"https://www.yuque.com/api/v2/repos/{book_id}/docs",
                json=data
            )
            response.raise_for_status()
            return response.text

    return CreateDocumentTool()
