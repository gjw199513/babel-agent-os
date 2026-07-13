#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/13 11:00
@Author  : Open Source Contributors
@File    : serper.py
"""
import json
from typing import Any, ClassVar, Dict, List, Optional, Type, Union

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class SerperSearchArgsSchema(BaseModel):
    query: str = Field(description="搜索查询语句")
    gl: str = Field(default="us", description="搜索所在国家代码，如us、cn等")
    hl: str = Field(default="en", description="搜索结果的语言，如en、zh-cn等")
    num: int = Field(default=10, description="返回的搜索结果数量，默认为10条")


class SerperSearchTool(BaseTool):
    """Serper谷歌搜索工具"""
    name: str = "serper_search"
    description: str = "使用Serper API查询Google搜索引擎，获取实时搜索结果"
    args_schema: Type[BaseModel] = SerperSearchArgsSchema

    # Serper API URL
    SERPER_API_URL: ClassVar[str] = "https://google.serper.dev/search"

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行Serper搜索"""
        try:
            # 获取参数
            query = kwargs.get("query", "")
            gl = kwargs.get("gl", "us")
            hl = kwargs.get("hl", "en")
            num = kwargs.get("num", 10)

            # 验证必要参数
            if not query:
                return "搜索查询不能为空"

            # 获取API密钥
            import os
            api_key = os.getenv("SERPER_API_KEY")
            if not api_key:
                return "未设置Serper API密钥，请设置SERPER_API_KEY环境变量"

            # 构建搜索参数
            params = {
                "q": query,
                "gl": gl,
                "hl": hl,
                "num": num
            }

            # 设置请求头
            headers = {
                "X-API-KEY": api_key,
                "Content-Type": "application/json"
            }

            # 发送请求
            response = requests.get(
                url=self.SERPER_API_URL,
                params=params,
                headers=headers
            )
            response.raise_for_status()

            # 解析响应
            search_results = self._parse_response(response.json())

            # 如果没有结果，返回提示信息
            if not search_results:
                return "未找到相关搜索结果"

            # 格式化输出结果
            return self._format_results(search_results)

        except requests.exceptions.RequestException as e:
            return f"搜索请求失败: {str(e)}"
        except Exception as e:
            return f"执行搜索过程中出错: {str(e)}"

    def _parse_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """解析搜索响应"""
        result = {}

        # 提取知识图谱信息
        if "knowledgeGraph" in response:
            result["knowledge_graph"] = {
                "title": response["knowledgeGraph"].get("title", ""),
                "description": response["knowledgeGraph"].get("description", ""),
                "attributes": response["knowledgeGraph"].get("attributes", {})
            }

        # 提取有机搜索结果
        if "organic" in response:
            result["organic"] = [
                {
                    "title": item.get("title", ""),
                    "link": item.get("link", ""),
                    "snippet": item.get("snippet", ""),
                    "position": idx + 1
                }
                for idx, item in enumerate(response["organic"])
            ]

        # 提取问答结果
        if "answerBox" in response:
            answer_box = response["answerBox"]
            result["answer_box"] = {
                "title": answer_box.get("title", ""),
                "answer": answer_box.get("answer", ""),
                "snippet": answer_box.get("snippet", "")
            }

        # 提取相关搜索
        if "relatedSearches" in response:
            result["related_searches"] = [
                item.get("query", "") for item in response["relatedSearches"]
            ]

        return result

    def _format_results(self, results: Dict[str, Any]) -> str:
        """格式化搜索结果"""
        output = []

        # 添加知识图谱信息
        if "knowledge_graph" in results:
            kg = results["knowledge_graph"]
            output.append("## 知识图谱")
            output.append(f"标题: {kg['title']}")
            output.append(f"描述: {kg['description']}")

            if kg.get("attributes"):
                output.append("属性:")
                for key, value in kg["attributes"].items():
                    output.append(f"- {key}: {value}")

            output.append("")

        # 添加问答结果
        if "answer_box" in results:
            ab = results["answer_box"]
            output.append("## 快速回答")
            if ab.get("title"):
                output.append(f"标题: {ab['title']}")
            if ab.get("answer"):
                output.append(f"回答: {ab['answer']}")
            if ab.get("snippet"):
                output.append(f"摘要: {ab['snippet']}")

            output.append("")

        # 添加有机搜索结果
        if "organic" in results:
            output.append("## 搜索结果")
            for item in results["organic"]:
                output.append(f"{item['position']}. {item['title']}")
                output.append(f"   链接: {item['link']}")
                output.append(f"   摘要: {item['snippet']}")
                output.append("")

        # 添加相关搜索
        if "related_searches" in results:
            output.append("## 相关搜索")
            for query in results["related_searches"]:
                output.append(f"- {query}")

        return "\n".join(output)


@add_attribute("args_schema", SerperSearchArgsSchema)
def serper_search(**kwargs) -> BaseTool:
    """返回Serper搜索工具"""
    return SerperSearchTool()
