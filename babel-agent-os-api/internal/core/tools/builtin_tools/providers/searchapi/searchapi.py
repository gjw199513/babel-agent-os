#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/14 09:00
@Author  : Open Source Contributors
@File    : searchapi.py
"""
import os
import json
from typing import Any, ClassVar, Dict, List, Optional, Union

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class SearchAPIGoogleArgsSchema(BaseModel):
    """SearchAPI Google搜索工具参数"""
    query: str = Field(..., description="搜索查询内容")
    result_type: str = Field(default="organic", description="结果类型，可选值: organic, knowledge_graph, people_also_ask, related_searches, images等")
    num_results: int = Field(default=10, description="返回结果数量")
    language: str = Field(default="zh-CN", description="搜索语言")
    country: str = Field(default="cn", description="搜索国家/地区代码")


class SearchAPIGoogleNewArgsSchema(BaseModel):
    """SearchAPI Google新闻搜索工具参数"""
    query: str = Field(..., description="新闻搜索查询内容")
    location: str = Field(default="China", description="搜索位置")
    num_results: int = Field(default=10, description="返回结果数量")
    language: str = Field(default="zh-CN", description="搜索语言")
    country: str = Field(default="cn", description="搜索国家/地区代码")


class SearchAPIGoogleJobsArgsSchema(BaseModel):
    """SearchAPI Google招聘搜索工具参数"""
    query: str = Field(..., description="职位搜索查询内容")
    location: str = Field(default="China", description="搜索位置")
    num_results: int = Field(default=10, description="返回结果数量")
    language: str = Field(default="zh-CN", description="搜索语言")
    country: str = Field(default="cn", description="搜索国家/地区代码")


class SearchAPIYouTubeTranscriptsArgsSchema(BaseModel):
    """SearchAPI YouTube字幕获取工具参数"""
    video_id: str = Field(..., description="YouTube视频ID，通常是URL中的v=后面的部分")
    language: str = Field(default="en", description="字幕语言，例如'en'表示英语，'zh-CN'表示中文")


class SearchAPIBaseTool(BaseTool):
    """SearchAPI基础工具类"""

    API_BASE_URL: ClassVar[str] = "https://www.searchapi.io/api/v1"

    def _get_api_key(self) -> str:
        """获取API密钥"""
        api_key = os.getenv("SEARCHAPI_API_KEY")
        if not api_key:
            raise ValueError("未设置SearchAPI API密钥，请设置SEARCHAPI_API_KEY环境变量")
        return api_key

    def _make_request(self, endpoint: str, params: Dict[str, Any]) -> Dict:
        """发送API请求"""
        api_key = self._get_api_key()

        # 构建请求URL
        url = f"{self.API_BASE_URL}/{endpoint}"

        # 添加API密钥
        params["api_key"] = api_key

        # 发送请求
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"error": f"请求SearchAPI时出错: {str(e)}"}
        except json.JSONDecodeError:
            return {"error": "无效的JSON响应"}


class SearchAPIGoogleTool(SearchAPIBaseTool):
    """SearchAPI Google搜索工具"""

    name: str = "searchapi_google"
    description: str = "使用SearchAPI执行Google搜索，获取各类搜索结果"
    args_schema: type[BaseModel] = SearchAPIGoogleArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> Dict:
        """执行Google搜索"""
        try:
            # 提取参数
            query = kwargs.get("query", "")
            result_type = kwargs.get("result_type", "organic")
            num_results = kwargs.get("num_results", 10)
            language = kwargs.get("language", "zh-CN")
            country = kwargs.get("country", "cn")

            # 验证必要参数
            if not query:
                return {"error": "查询内容不能为空"}

            # 构建请求参数
            params = {
                "engine": "google",
                "q": query,
                "num": num_results,
                "gl": country,
                "hl": language,
            }

            # 发送请求
            results = self._make_request("search", params)

            # 处理响应
            if "error" in results:
                return results

            # 格式化结果
            formatted_results = []

            if result_type == "organic" and "organic" in results:
                for item in results["organic"]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "url": item.get("url", ""),
                        "snippet": item.get("snippet", ""),
                    })
            elif result_type == "knowledge_graph" and "knowledge_graph" in results:
                formatted_results = results["knowledge_graph"]
            elif result_type == "people_also_ask" and "people_also_ask" in results:
                formatted_results = results["people_also_ask"]
            elif result_type == "related_searches" and "related_searches" in results:
                formatted_results = results["related_searches"]
            elif result_type == "images" and "image_results" in results:
                for item in results["image_results"]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "url": item.get("url", ""),
                        "image_url": item.get("image_url", ""),
                    })
            else:
                # 返回全部结果
                return results

            return {"result": formatted_results}
        except Exception as e:
            return {"error": f"Google搜索过程中出错: {str(e)}"}

    async def _arun(self, *args: Any, **kwargs: Any) -> Dict:
        """异步执行Google搜索"""
        return self._run(*args, **kwargs)


class SearchAPIGoogleNewsTool(SearchAPIBaseTool):
    """SearchAPI Google新闻搜索工具"""

    name: str = "searchapi_google_news"
    description: str = "使用SearchAPI执行Google新闻搜索，获取最新新闻报道"
    args_schema: type[BaseModel] = SearchAPIGoogleNewArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> Dict:
        """执行Google新闻搜索"""
        try:
            # 提取参数
            query = kwargs.get("query", "")
            location = kwargs.get("location", "China")
            num_results = kwargs.get("num_results", 10)
            language = kwargs.get("language", "zh-CN")
            country = kwargs.get("country", "cn")

            # 验证必要参数
            if not query:
                return {"error": "查询内容不能为空"}

            # 构建请求参数
            params = {
                "engine": "google_news",
                "q": query,
                "location": location,
                "num": num_results,
                "gl": country,
                "hl": language,
            }

            # 发送请求
            results = self._make_request("search", params)

            # 处理响应
            if "error" in results:
                return results

            # 格式化结果
            formatted_results = []

            if "news_results" in results:
                for item in results["news_results"]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "url": item.get("url", ""),
                        "snippet": item.get("snippet", ""),
                        "source": item.get("source", ""),
                        "date": item.get("date", ""),
                    })

            return {"result": formatted_results}
        except Exception as e:
            return {"error": f"Google新闻搜索过程中出错: {str(e)}"}

    async def _arun(self, *args: Any, **kwargs: Any) -> Dict:
        """异步执行Google新闻搜索"""
        return self._run(*args, **kwargs)


class SearchAPIGoogleJobsTool(SearchAPIBaseTool):
    """SearchAPI Google招聘搜索工具"""

    name: str = "searchapi_google_jobs"
    description: str = "使用SearchAPI执行Google招聘搜索，查找工作机会"
    args_schema: type[BaseModel] = SearchAPIGoogleJobsArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> Dict:
        """执行Google招聘搜索"""
        try:
            # 提取参数
            query = kwargs.get("query", "")
            location = kwargs.get("location", "China")
            num_results = kwargs.get("num_results", 10)
            language = kwargs.get("language", "zh-CN")
            country = kwargs.get("country", "cn")

            # 验证必要参数
            if not query:
                return {"error": "查询内容不能为空"}

            # 构建请求参数
            params = {
                "engine": "google_jobs",
                "q": query,
                "location": location,
                "num": num_results,
                "gl": country,
                "hl": language,
            }

            # 发送请求
            results = self._make_request("search", params)

            # 处理响应
            if "error" in results:
                return results

            # 格式化结果
            formatted_results = []

            if "jobs" in results:
                for item in results["jobs"]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "company": item.get("company", ""),
                        "location": item.get("location", ""),
                        "description": item.get("description", ""),
                        "salary": item.get("salary", ""),
                        "url": item.get("url", ""),
                    })

            return {"result": formatted_results}
        except Exception as e:
            return {"error": f"Google招聘搜索过程中出错: {str(e)}"}

    async def _arun(self, *args: Any, **kwargs: Any) -> Dict:
        """异步执行Google招聘搜索"""
        return self._run(*args, **kwargs)


class SearchAPIYouTubeTranscriptsTool(SearchAPIBaseTool):
    """SearchAPI YouTube字幕获取工具"""

    name: str = "searchapi_youtube_transcripts"
    description: str = "使用SearchAPI获取YouTube视频的字幕内容"
    args_schema: type[BaseModel] = SearchAPIYouTubeTranscriptsArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> Dict:
        """获取YouTube视频字幕"""
        try:
            # 提取参数
            video_id = kwargs.get("video_id", "")
            language = kwargs.get("language", "en")

            # 验证必要参数
            if not video_id:
                return {"error": "视频ID不能为空"}

            # 构建请求参数
            params = {
                "engine": "youtube_transcripts",
                "video_id": video_id,
                "lang": language,
            }

            # 发送请求
            results = self._make_request("search", params)

            # 处理响应
            if "error" in results:
                return results

            return {"result": results}
        except Exception as e:
            return {"error": f"获取YouTube字幕过程中出错: {str(e)}"}

    async def _arun(self, *args: Any, **kwargs: Any) -> Dict:
        """异步获取YouTube视频字幕"""
        return self._run(*args, **kwargs)


@add_attribute("args_schema", SearchAPIGoogleArgsSchema)
def searchapi_google(**kwargs) -> BaseTool:
    """返回SearchAPI Google搜索工具"""
    return SearchAPIGoogleTool()


@add_attribute("args_schema", SearchAPIGoogleNewArgsSchema)
def searchapi_google_news(**kwargs) -> BaseTool:
    """返回SearchAPI Google新闻搜索工具"""
    return SearchAPIGoogleNewsTool()


@add_attribute("args_schema", SearchAPIGoogleJobsArgsSchema)
def searchapi_google_jobs(**kwargs) -> BaseTool:
    """返回SearchAPI Google招聘搜索工具"""
    return SearchAPIGoogleJobsTool()


@add_attribute("args_schema", SearchAPIYouTubeTranscriptsArgsSchema)
def searchapi_youtube_transcripts(**kwargs) -> BaseTool:
    """返回SearchAPI YouTube字幕获取工具"""
    return SearchAPIYouTubeTranscriptsTool()
