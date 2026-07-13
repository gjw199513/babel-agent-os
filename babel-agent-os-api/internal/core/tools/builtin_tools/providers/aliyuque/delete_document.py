#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : delete_document.py
"""
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from internal.lib.helper import add_attribute
import requests
import os


class DeleteDocumentArgsSchema(BaseModel):
    book_id: str = Field(description="知识库ID")
    doc_id: str = Field(description="文档ID")


@add_attribute("args_schema", DeleteDocumentArgsSchema)
def delete_document(**kwargs) -> BaseTool:
    """返回语雀删除文档的LangChain工具"""
    class DeleteDocumentTool(BaseTool):
        name: str = "delete_document"
        description: str = "删除语雀知识库中的文档"
        args_schema: type[BaseModel] = DeleteDocumentArgsSchema

        def _run(self, book_id: str, doc_id: str) -> str:
            token = os.getenv("ALIYUQUE_API_KEY", kwargs.get("api_key"))
            if not token:
                raise ValueError("ALIYUQUE_API_KEY is required")

            session = requests.Session()
            session.headers.update({
                "Accept": "application/json",
                "X-Auth-Token": token
            })

            response = session.delete(
                f"https://www.yuque.com/api/v2/repos/{book_id}/docs/{doc_id}"
            )
            response.raise_for_status()
            return response.text

    return DeleteDocumentTool()
