#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:20
@Author  : Open Source Contributors
@File    : create_table.py
"""
from typing import Any, Dict

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuCreateTableArgsSchema(BaseModel):
    app_token: str = Field(description="多维表格的token")
    table_name: str = Field(description="数据表名称")
    default_view_name: str = Field(description="数据表默认视图名称")
    fields: str = Field(description="字段配置列表，JSON字符串格式")


@add_attribute("args_schema", FeishuCreateTableArgsSchema)
def create_table(**kwargs) -> BaseTool:
    """返回新增数据表的LangChain工具"""

    class FeishuCreateTableTool(BaseTool):
        """新增数据表工具"""
        name: str = "create_table"
        description: str = "新增一个数据表"
        args_schema: type[BaseModel] = FeishuCreateTableArgsSchema

        def _run(self, app_token: str, table_name: str, default_view_name: str, fields: str) \
                -> Dict[str, Any]:
            """运行工具新增数据表"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.create_table(app_token, table_name, default_view_name, fields)
                return result
            except Exception as e:
                return {"error": f"新增数据表失败: {str(e)}"}

    return FeishuCreateTableTool()
