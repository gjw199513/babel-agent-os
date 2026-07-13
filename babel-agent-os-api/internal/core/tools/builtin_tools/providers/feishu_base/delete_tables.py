#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:25
@Author  : Open Source Contributors
@File    : delete_tables.py
"""
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuDeleteTablesArgsSchema(BaseModel):
    app_token: str = Field(description="多维表格的token")
    table_ids: Optional[str] = Field(description="要删除的表ID列表，JSON数组字符串格式", default="")
    table_names: Optional[str] = Field(description="要删除的表名称列表，JSON数组字符串格式", default="")


@add_attribute("args_schema", FeishuDeleteTablesArgsSchema)
def delete_tables(**kwargs) -> BaseTool:
    """返回删除多个数据表的LangChain工具"""

    class FeishuDeleteTablesTool(BaseTool):
        """删除多个数据表工具"""
        name: str = "delete_tables"
        description: str = "删除多个数据表"
        args_schema: type[BaseModel] = FeishuDeleteTablesArgsSchema

        def _run(self, app_token: str, table_ids: str = "", table_names: str = "") \
                -> Dict[str, Any]:
            """运行工具删除多个数据表"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.delete_tables(app_token, table_ids, table_names)
                return result
            except Exception as e:
                return {"error": f"删除多个数据表失败: {str(e)}"}

    return FeishuDeleteTablesTool()
