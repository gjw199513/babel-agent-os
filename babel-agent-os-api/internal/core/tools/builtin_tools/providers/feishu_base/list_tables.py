#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:10
@Author  : Open Source Contributors
@File    : list_tables.py
"""
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuListTablesArgsSchema(BaseModel):
    app_token: str = Field(description="多维表格的token")
    page_token: Optional[str] = Field(description="分页标记，第一次请求不填，表示从头开始遍历", default="")
    page_size: Optional[int] = Field(description="分页大小，默认值为20，最大值为100", default=20)


@add_attribute("args_schema", FeishuListTablesArgsSchema)
def list_tables(**kwargs) -> BaseTool:
    """返回列出多维表格下的全部数据表的LangChain工具"""

    class FeishuListTablesTool(BaseTool):
        """列出多维表格下的全部数据表工具"""
        name: str = "list_tables"
        description: str = "列出多维表格下的全部数据表"
        args_schema: type[BaseModel] = FeishuListTablesArgsSchema

        def _run(self, app_token: str, page_token: str = "", page_size: int = 20) \
                -> Dict[str, Any]:
            """运行工具列出多维表格下的全部数据表"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.list_tables(app_token, page_token, page_size)
                return result
            except Exception as e:
                return {"error": f"列出多维表格下的全部数据表失败: {str(e)}"}

    return FeishuListTablesTool()
