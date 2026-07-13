#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:05
@Author  : Open Source Contributors
@File    : write_document.py
"""
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuWriteDocumentArgsSchema(BaseModel):
    document_id: str = Field(description="飞书文档ID")
    content: str = Field(description="要写入的文档内容")
    position: Optional[str] = Field(description="写入位置，start或end", default="end")


@add_attribute("args_schema", FeishuWriteDocumentArgsSchema)
def write_document(**kwargs) -> BaseTool:
    """返回写入飞书文档内容的LangChain工具"""

    class FeishuWriteDocumentTool(BaseTool):
        """写入飞书文档内容工具"""
        name: str = "write_document"
        description: str = "写入飞书文档内容"
        args_schema: type[BaseModel] = FeishuWriteDocumentArgsSchema

        def _run(self, document_id: str, content: str, position: str = "end") -> Dict[str, Any]:
            """运行工具写入飞书文档内容"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.write_document(document_id, content, position)
                return result
            except Exception as e:
                return {"error": f"写入飞书文档内容失败: {str(e)}"}

    return FeishuWriteDocumentTool()
