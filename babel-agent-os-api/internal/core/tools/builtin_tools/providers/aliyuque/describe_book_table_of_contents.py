#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : describe_book_table_of_contents.py
"""
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from internal.lib.helper import add_attribute
import requests
import os


class DescribeBookTableOfContentsArgsSchema(BaseModel):
    book_id: str = Field(description="知识库ID")


@add_attribute("args_schema", DescribeBookTableOfContentsArgsSchema)
def describe_book_table_of_contents(**kwargs) -> BaseTool:
    """返回语雀获取知识库目录结构的LangChain工具"""
    class DescribeBookTableOfContentsTool(BaseTool):
        name: str = "describe_book_table_of_contents"
        description: str = "获取语雀知识库的目录结构"
        args_schema: type[BaseModel] = DescribeBookTableOfContentsArgsSchema

        def _run(self, book_id: str) -> str:
            token = os.getenv("ALIYUQUE_API_KEY", kwargs.get("api_key"))
            if not token:
                raise ValueError("ALIYUQUE_API_KEY is required")

            session = requests.Session()
            session.headers.update({
                "Accept": "application/json",
                "X-Auth-Token": token
            })

            response = session.get(
                f"https://www.yuque.com/api/v2/repos/{book_id}/toc"
            )
            response.raise_for_status()
            return response.text

    return DescribeBookTableOfContentsTool()
