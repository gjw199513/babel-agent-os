#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:05
@Author  : Open Source Contributors
@File    : list_document_blocks.py
"""
from typing import Any, Dict

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuListDocumentBlocksArgsSchema(BaseModel):
    document_id: str = Field(description="飞书文档ID")


@add_attribute("args_schema", FeishuListDocumentBlocksArgsSchema)
def list_document_blocks(**kwargs) -> BaseTool:
    """返回获取飞书文档块列表的LangChain工具"""

    class FeishuListDocumentBlocksTool(BaseTool):
        """获取飞书文档块列表工具"""
        name: str = "list_document_blocks"
        description: str = "获取飞书文档块列表"
        args_schema: type[BaseModel] = FeishuListDocumentBlocksArgsSchema

        def _run(self, document_id: str) -> Dict[str, Any]:
            """运行工具获取飞书文档块列表"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.list_document_blocks(document_id)
                return result
            except Exception as e:
                return {"error": f"获取飞书文档块列表失败: {str(e)}"}

    return FeishuListDocumentBlocksTool()
