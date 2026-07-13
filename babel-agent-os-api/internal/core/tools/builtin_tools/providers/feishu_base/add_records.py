#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:30
@Author  : Open Source Contributors
@File    : add_records.py
"""
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuAddRecordsArgsSchema(BaseModel):
    app_token: str = Field(description="多维表格的token")
    table_id: str = Field(description="数据表ID")
    table_name: Optional[str] = Field(description="数据表名称，与table_id二选一，优先使用table_id", default="")
    records: str = Field(description="要添加的记录列表，JSON数组字符串格式")
    user_id_type: Optional[str] = Field(description="用户ID类型", default="open_id")


@add_attribute("args_schema", FeishuAddRecordsArgsSchema)
def add_records(**kwargs) -> BaseTool:
    """返回新增多条记录的LangChain工具"""

    class FeishuAddRecordsTool(BaseTool):
        """新增多条记录工具"""
        name: str = "add_records"
        description: str = "新增多条记录"
        args_schema: type[BaseModel] = FeishuAddRecordsArgsSchema

        def _run(self, app_token: str, table_id: str, table_name: str = "",
                 records: str = "", user_id_type: str = "open_id") -> Dict[str, Any]:
            """运行工具新增多条记录"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.add_records(app_token, table_id, table_name, records, user_id_type)
                return result
            except Exception as e:
                return {"error": f"新增多条记录失败: {str(e)}"}

    return FeishuAddRecordsTool()
