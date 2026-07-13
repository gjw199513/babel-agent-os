#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 10:22
@Author  : Open Source Contributors
@File    : poisearch.py
"""
import json
from typing import Any

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class PoiSearchArgsSchema(BaseModel):
    keyword: str = Field(description="搜索关键词")
    baseAddress: str = Field(description="基准位置，用于计算附近的POI")


@add_attribute("args_schema", PoiSearchArgsSchema)
def poisearch(**kwargs) -> BaseTool:
    """返回天地图POI搜索工具"""
    from langchain.tools.base import Tool

    def _run(keyword: str, baseAddress: str) -> str:
        """执行天地图POI搜索"""
        geocoder_base_url = "http://api.tianditu.gov.cn/geocoder"
        base_url = "http://api.tianditu.gov.cn/v2/search"

        if not keyword:
            return "Invalid parameter keyword"

        if not baseAddress:
            return "Invalid parameter baseAddress"

        # 从kwargs中获取api_key
        tk = kwargs.get("tianditu_api_key", "")
        if not tk:
            return "Missing Tianditu API key"

        try:
            base_coords_response = requests.get(
                geocoder_base_url
                + "?ds="
                + json.dumps(
                    {
                        "keyWord": baseAddress,
                    },
                    ensure_ascii=False,
                )
                + "&tk="
                + tk
            )
            base_coords = base_coords_response.json()

            params = {
                "keyWord": keyword,
                "queryRadius": 5000,
                "queryType": 3,
                "pointLonlat": base_coords["location"]["lon"] + "," + base_coords["location"]["lat"],
                "start": 0,
                "count": 100,
            }

            result = requests.get(
                base_url + "?postStr=" + json.dumps(params, ensure_ascii=False) + "&type=query&tk=" + tk
            ).json()

            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return f"Error occurred: {str(e)}"

    return Tool(
        name="poisearch",
        description="天地图POI搜索工具，可以搜索指定位置附近的兴趣点",
        func=_run,
        args_schema=PoiSearchArgsSchema,
    )