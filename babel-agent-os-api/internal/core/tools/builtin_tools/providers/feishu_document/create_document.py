#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:05
@Author  : Open Source Contributors
@File    : create_document.py
"""
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuCreateDocumentArgsSchema(BaseModel):
    title: str = Field(description="文档标题，只支持纯文本内容，可以为空")
    content: str = Field(description="文档内容，支持markdown语法，可以为空")
    folder_token: Optional[str] = Field(description="文档所在文件夹的Token，不传或传空表示根目录")


@add_attribute("args_schema", FeishuCreateDocumentArgsSchema)
def create_document(**kwargs) -> BaseTool:
    """返回创建飞书文档的LangChain工具"""

    class FeishuCreateDocumentTool(BaseTool):
        """创建飞书文档工具"""
        name: str = "create_document"
        description: str = "创建飞书文档，支持创建空文档和带内容的文档，支持markdown语法"
        args_schema: type[BaseModel] = FeishuCreateDocumentArgsSchema

        def _run(self, title: str = "", content: str = "", folder_token: str = "") \
                -> Dict[str, Any]:
            """运行工具创建飞书文档"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            # 创建API客户端并调用创建文档接口
            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.create_document(title, content, folder_token)
                return result
            except Exception as e:
                return {"error": f"创建飞书文档失败: {str(e)}"}

    return FeishuCreateDocumentTool()
