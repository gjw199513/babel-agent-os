#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 10:28
@Author  : Open Source Contributors
@File    : staticmap.py
"""
import json
from typing import Any

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class StaticMapArgsSchema(BaseModel):
    address: str = Field(description="需要生成静态地图的地址")
    width: int = Field(description="地图宽度(像素)", default=500)
    height: int = Field(description="地图高度(像素)", default=500)
    zoom: int = Field(description="地图缩放级别(1-18)", default=12)


@add_attribute("args_schema", StaticMapArgsSchema)
def staticmap(**kwargs) -> BaseTool:
    """返回天地图静态地图生成工具"""
    from langchain.tools.base import Tool

    def _run(address: str, width: int = 500, height: int = 500, zoom: int = 12) -> str:
        """执行天地图静态地图生成"""
        geocoder_base_url = "http://api.tianditu.gov.cn/geocoder"
        base_url = "http://api.tianditu.gov.cn/staticimage"

        if not address:
            return "Invalid parameter address"

        # 从kwargs中获取api_key
        tk = kwargs.get("tianditu_api_key", "")
        if not tk:
            return "Missing Tianditu API key"

        try:
            # 首先获取地址的经纬度
            geocode_response = requests.get(
                geocoder_base_url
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
            geocode_result = geocode_response.json()

            if "location" not in geocode_result:
                return "Failed to geocode address"

            lon = geocode_result["location"]["lon"]
            lat = geocode_result["location"]["lat"]

            # 生成静态地图URL
            static_map_url = (
                f"{base_url}?center={lon},{lat}&width={width}&height={height}"
                f"&zoom={zoom}&markers=[{{%22x%22:{lon},%22y%22:{lat},%22icon%22:%22red%22}}]&tk={tk}"
            )

            return static_map_url
        except Exception as e:
            return f"Error occurred: {str(e)}"

    return Tool(
        name="staticmap",
        description="天地图静态地图生成工具，可以根据地址生成静态地图链接",
        func=_run,
        args_schema=StaticMapArgsSchema,
    )