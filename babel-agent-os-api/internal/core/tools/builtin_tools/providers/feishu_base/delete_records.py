#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:45
@Author  : Open Source Contributors
@File    : delete_records.py
"""
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuDeleteRecordsArgsSchema(BaseModel):
    app_token: str = Field(description="多维表格的token")
    table_id: str = Field(description="数据表ID")
    table_name: Optional[str] = Field(description="数据表名称，与table_id二选一，优先使用table_id", default="")
    record_ids: str = Field(description="要删除的记录ID列表，JSON数组字符串格式")


@add_attribute("args_schema", FeishuDeleteRecordsArgsSchema)
def delete_records(**kwargs) -> BaseTool:
    """返回删除多条记录的LangChain工具"""

    class FeishuDeleteRecordsTool(BaseTool):
        """删除多条记录工具"""
        name: str = "delete_records"
        description: str = "删除多条记录"
        args_schema: type[BaseModel] = FeishuDeleteRecordsArgsSchema

        def _run(self, app_token: str, table_id: str, table_name: str = "", record_ids: str = "") \
                -> Dict[str, Any]:
            """运行工具删除多条记录"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.delete_records(app_token, table_id, table_name, record_ids)
                return result
            except Exception as e:
                return {"error": f"删除多条记录失败: {str(e)}"}

    return FeishuDeleteRecordsTool()
