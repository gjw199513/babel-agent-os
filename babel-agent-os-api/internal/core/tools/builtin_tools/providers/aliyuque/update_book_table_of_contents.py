#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : update_book_table_of_contents.py
"""
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from internal.lib.helper import add_attribute
import requests
import os


class UpdateBookTableOfContentsArgsSchema(BaseModel):
    book_id: str = Field(description="知识库ID")
    toc: str = Field(description="目录结构，JSON格式")


@add_attribute("args_schema", UpdateBookTableOfContentsArgsSchema)
def update_book_table_of_contents(**kwargs) -> BaseTool:
    """返回语雀更新知识库目录结构的LangChain工具"""
    class UpdateBookTableOfContentsTool(BaseTool):
        name: str = "update_book_table_of_contents"
        description: str = "更新语雀知识库的目录结构"
        args_schema: type[BaseModel] = UpdateBookTableOfContentsArgsSchema

        def _run(self, book_id: str, toc: str) -> str:
            token = os.getenv("ALIYUQUE_API_KEY", kwargs.get("api_key"))
            if not token:
                raise ValueError("ALIYUQUE_API_KEY is required")

            session = requests.Session()
            session.headers.update({
                "Accept": "application/json",
                "X-Auth-Token": token,
                "Content-Type": "application/json"
            })

            response = session.put(
                f"https://www.yuque.com/api/v2/repos/{book_id}/toc",
                json={"toc": toc}
            )
            response.raise_for_status()
            return response.text

    return UpdateBookTableOfContentsTool()
