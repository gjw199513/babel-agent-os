#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 19:30
@Author  : Open Source Contributors
@File    : crossref.py
"""
import time
from typing import Any, Dict, List, Optional, Union, Literal

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class QueryDOIInput(BaseModel):
    """DOI查询工具输入参数"""
    doi: str = Field(description="文献的DOI标识符")


class QueryTitleInput(BaseModel):
    """标题查询工具输入参数"""
    query: str = Field(description="查询关键词或标题")
    fuzzy_query: bool = Field(
        default=False,
        description="是否使用模糊搜索，模糊搜索返回更多结果，精确搜索仅返回完全匹配的结果"
    )
    rows: int = Field(
        default=3,
        description="返回结果的最大数量",
        ge=1,
        le=1000
    )
    sort: Literal["relevance", "published", "references-count"] = Field(
        default="relevance",
        description="结果排序字段，可选择相关性、发布日期或引用次数"
    )
    order: Literal["desc", "asc"] = Field(
        default="desc",
        description="排序顺序，降序或升序"
    )


def convert_time_str_to_seconds(time_str: str) -> int:
    """
    将时间字符串转换为秒数
    例如: 1s -> 1,  1m30s -> 90, 1h30m -> 5400, 1h30m30s -> 5430
    """
    time_str = time_str.lower().strip().replace(" ", "")
    seconds = 0
    if "h" in time_str:
        hours, time_str = time_str.split("h")
        seconds += int(hours) * 3600
    if "m" in time_str:
        minutes, time_str = time_str.split("m")
        seconds += int(minutes) * 60
    if "s" in time_str:
        seconds += int(time_str.replace("s", ""))
    return seconds


class CrossRefQueryDOITool(BaseTool):
    """CrossRef DOI查询工具"""
    name: str = "crossref_query_doi"
    description: str = "一个通过DOI查询文献信息的工具，可以获取文献的元数据"
    args_schema: type[BaseModel] = QueryDOIInput

    def _run(self, doi: str) -> str:
        """运行DOI查询工具"""
        if not doi:
            return "请提供DOI标识符"

        # 构建请求URL
        url = f"https://api.crossref.org/works/{doi}"

        try:
            # 发送请求
            response = requests.get(url)
            response.raise_for_status()

            # 解析响应
            data = response.json()
            message = data.get("message", {})

            # 提取并格式化重要信息
            title = message.get("title", [""])[0] if message.get("title") else ""
            authors = []
            for author in message.get("author", []):
                given = author.get("given", "")
                family = author.get("family", "")
                authors.append(f"{family} {given}")

            publisher = message.get("publisher", "")
            type_name = message.get("type", "")
            published_date = "-".join([
                str(message.get("published", {}).get("date-parts", [[0, 0, 0]])[0][i])
                for i in range(min(3, len(message.get("published", {}).get("date-parts", [[0, 0, 0]])[0])))
            ])

            # 生成友好的输出
            return f"""查询结果:
标题: {title}
作者: {', '.join(authors)}
发表日期: {published_date}
出版商: {publisher}
类型: {type_name}
DOI: {doi}
"""
        except requests.exceptions.RequestException as e:
            return f"查询失败: {str(e)}"
        except Exception as e:
            return f"处理数据时出错: {str(e)}"


class CrossRefQueryTitleTool(BaseTool):
    """CrossRef标题查询工具"""
    name: str = "crossref_query_title"
    description: str = "一个通过标题或关键词查询文献信息的工具，支持模糊和精确搜索"
    args_schema: type[BaseModel] = QueryTitleInput

    def _run(
        self,
        query: str,
        fuzzy_query: bool = False,
        rows: int = 3,
        sort: str = "relevance",
        order: str = "desc"
    ) -> str:
        """运行标题查询工具"""
        if not query:
            return "请提供查询关键词或标题"

        try:
            # 获取API凭证
            mailto = "example@example.com"  # 实际应用中应从凭证获取

            # 构建请求URL
            url = f"https://api.crossref.org/works?query.bibliographic={query}&rows={rows}&sort={sort}&order={order}&mailto={mailto}"

            # 发送请求
            response = requests.get(url)
            response.raise_for_status()

            # 解析响应
            data = response.json()

            if data.get("status") != "ok":
                return "查询失败，请稍后再试"

            items = data.get("message", {}).get("items", [])

            if not items:
                return "未找到相关文献"

            # 处理搜索结果
            if not fuzzy_query:
                # 精确搜索，只返回标题完全匹配的结果
                exact_matches = []
                for item in items:
                    title = item.get("title", [""])[0] if item.get("title") else ""
                    if title.lower() == query.lower():
                        exact_matches.append(item)
                items = exact_matches

                if not items:
                    return "未找到标题完全匹配的文献"

            # 格式化输出结果
            results = []
            for item in items:
                title = item.get("title", [""])[0] if item.get("title") else ""

                authors = []
                for author in item.get("author", []):
                    given = author.get("given", "")
                    family = author.get("family", "")
                    authors.append(f"{family} {given}")

                doi = item.get("DOI", "")
                publisher = item.get("publisher", "")
                type_name = item.get("type", "")

                published_date = "-".join([
                    str(item.get("published", {}).get("date-parts", [[0, 0, 0]])[0][i])
                    for i in range(min(3, len(item.get("published", {}).get("date-parts", [[0, 0, 0]])[0])))
                ])

                results.append(f"""
标题: {title}
作者: {', '.join(authors)}
发表日期: {published_date}
出版商: {publisher}
类型: {type_name}
DOI: {doi}
""")

            return f"找到 {len(results)} 条结果:\n{'---------------------------'.join(results)}"

        except requests.exceptions.RequestException as e:
            return f"查询失败: {str(e)}"
        except Exception as e:
            return f"处理数据时出错: {str(e)}"


@add_attribute("args_schema", QueryDOIInput)
def crossref_query_doi(**kwargs) -> BaseTool:
    """返回CrossRef DOI查询工具"""
    return CrossRefQueryDOITool()


@add_attribute("args_schema", QueryTitleInput)
def crossref_query_title(**kwargs) -> BaseTool:
    """返回CrossRef标题查询工具"""
    return CrossRefQueryTitleTool()
