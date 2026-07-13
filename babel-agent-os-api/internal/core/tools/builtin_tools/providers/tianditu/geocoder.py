#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 10:25
@Author  : Open Source Contributors
@File    : geocoder.py
"""
import json
from typing import Any

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GeocoderArgsSchema(BaseModel):
    address: str = Field(description="需要查询的地址")


@add_attribute("args_schema", GeocoderArgsSchema)
def geocoder(**kwargs) -> BaseTool:
    """返回天地图地理编码工具"""
    from langchain.tools.base import Tool

    def _run(address: str) -> str:
        """执行天地图地理编码"""
        base_url = "http://api.tianditu.gov.cn/geocoder"

        if not address:
            return "Invalid parameter address"

        # 从kwargs中获取api_key
        tk = kwargs.get("tianditu_api_key", "")
        if not tk:
            return "Missing Tianditu API key"

        try:
            response = requests.get(
                base_url
                + "?ds="
                + json.dumps(
                    {
                        "keyWord": address,
                    },
                    ensure_ascii=False,
                )
                + "&tk="
                + tk
            )

            result = response.json()
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return f"Error occurred: {str(e)}"

    return Tool(
        name="geocoder",
        description="天地图地理编码工具，可以将地址转换为经纬度坐标",
        func=_run,
        args_schema=GeocoderArgsSchema,
    )