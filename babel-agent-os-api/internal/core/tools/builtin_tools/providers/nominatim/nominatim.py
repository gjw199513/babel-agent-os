#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 21:30
@Author  : Open Source Contributors
@File    : nominatim.py
"""
import json
import re
import requests
from typing import Type, Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class NominatimGeocodeArgsSchema(BaseModel):
    query: str = Field(description="地址或位置查询")
    limit: int = Field(default=5, description="返回结果数量限制")
    language: str = Field(default="zh", description="结果语言，如zh、en等")


class NominatimGeocodeTool(BaseTool):
    """Nominatim地理编码工具"""
    name: str = "nominatim_geocode"
    description: str = "将地址或位置名称转换为地理坐标(经纬度)"
    args_schema: Type[BaseModel] = NominatimGeocodeArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行地理编码查询"""
        try:
            # 获取参数
            query = kwargs.get("query", "").strip()
            limit = min(kwargs.get("limit", 5), 10)  # 最多返回10个结果
            language = kwargs.get("language", "zh")

            if not query:
                return "查询不能为空"

            # 构建API请求
            base_url = "https://nominatim.openstreetmap.org/search"
            params = {
                "q": query,
                "format": "json",
                "limit": limit,
                "addressdetails": 1,
                "accept-language": language
            }

            headers = {
                "User-Agent": "NominatimGeocodeTool/1.0"
            }

            # 发送请求
            response = requests.get(base_url, params=params, headers=headers)

            if response.status_code != 200:
                return f"API请求失败: {response.status_code} - {response.text}"

            # 解析结果
            results = response.json()

            if not results:
                return f"未找到与 '{query}' 匹配的位置"

            # 格式化结果
            formatted_results = self._format_results(results, language)

            return formatted_results

        except Exception as e:
            return f"地理编码查询失败: {str(e)}"

    def _format_results(self, results: List[Dict], language: str) -> str:
        """格式化地理编码结果"""
        output = f"找到 {len(results)} 个结果:\n\n"

        for i, result in enumerate(results, 1):
            name = result.get("display_name", "未知位置")
            lat = result.get("lat", "N/A")
            lon = result.get("lon", "N/A")
            importance = result.get("importance", 0)
            importance_percent = round(importance * 100)

            # 提取地址详情
            address = result.get("address", {})
            address_parts = []

            # 按语言优先处理不同地址组件
            if language.startswith("zh"):
                # 中文格式的地址信息
                country = address.get("country", "")
                state = address.get("state", "")
                city = address.get("city", address.get("town", address.get("village", "")))
                district = address.get("suburb", address.get("district", ""))
                road = address.get("road", "")
                house_number = address.get("house_number", "")

                if country:
                    address_parts.append(f"国家: {country}")
                if state:
                    address_parts.append(f"省/州: {state}")
                if city:
                    address_parts.append(f"城市: {city}")
                if district:
                    address_parts.append(f"区域: {district}")
                if road:
                    address_parts.append(f"道路: {road}")
                if house_number:
                    address_parts.append(f"门牌号: {house_number}")
            else:
                # 其他语言格式
                for key, value in address.items():
                    if key not in ["country_code", "postcode"]:
                        address_parts.append(f"{key}: {value}")

            # 构建输出
            output += f"结果 {i}:\n"
            output += f"  名称: {name}\n"
            output += f"  经度: {lon}\n"
            output += f"  纬度: {lat}\n"
            output += f"  相关度: {importance_percent}%\n"

            if address_parts:
                output += "  地址信息:\n"
                for part in address_parts:
                    output += f"    {part}\n"

            # 添加OpenStreetMap链接
            osm_link = f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}"
            output += f"  在地图上查看: {osm_link}\n\n"

        return output


@add_attribute("args_schema", NominatimGeocodeArgsSchema)
def nominatim_geocode(**kwargs) -> BaseTool:
    """返回Nominatim地理编码工具"""
    return NominatimGeocodeTool()
