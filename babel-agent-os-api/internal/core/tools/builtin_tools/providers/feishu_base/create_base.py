#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:05
@Author  : Open Source Contributors
@File    : create_base.py
"""
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuCreateBaseArgsSchema(BaseModel):
    name: str = Field(description="多维表格App名称")
    folder_token: Optional[str] = Field(description="多维表格App归属文件夹，默认为空表示根目录")


@add_attribute("args_schema", FeishuCreateBaseArgsSchema)
def create_base(**kwargs) -> BaseTool:
    """返回创建飞书多维表格的LangChain工具"""

    class FeishuCreateBaseTool(BaseTool):
        """创建飞书多维表格工具"""
        name: str = "create_base"
        description: str = "在指定目录下创建多维表格"
        args_schema: type[BaseModel] = FeishuCreateBaseArgsSchema

        def _run(self, name: str = "", folder_token: str = "") \
                -> Dict[str, Any]:
            """运行工具创建飞书多维表格"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            # 创建API客户端并调用创建多维表格接口
            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.create_base(name, folder_token)
                return result
            except Exception as e:
                return {"error": f"创建飞书多维表格失败: {str(e)}"}

    return FeishuCreateBaseTool()
