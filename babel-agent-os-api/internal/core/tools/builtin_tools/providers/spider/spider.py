#!/usr/bin/env python
# -*- coding: utf-8 -*-

# ctime: 2023-06-09
# mtime: 2023-06-09 16:00:00
# author: AI
# file: spider/spider.py

import base64
import os
from typing import Any, Dict, List, Optional, Union

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class ScraperArgsSchema(BaseModel):
    url: str = Field(..., description="要抓取的网页URL")
    mode: str = Field("crawl", description="抓取模式，可选值：crawl (爬取多个页面) 或 scrape (只抓取指定页面)")
    limit: int = Field(0, description="最大抓取页面数，0表示不限制")
    depth: int = Field(0, description="最大抓取深度，0表示不限制")
    blacklist: str = Field("", description="要排除的URL路径模式，使用逗号分隔")
    whitelist: str = Field("", description="要包含的URL路径模式，使用逗号分隔")
    readability: bool = Field(False, description="是否预处理内容以提高可读性")


class SpiderApp:
    """Spider API应用封装"""

    def __init__(self, api_key: Optional[str] = None):
        """初始化Spider应用"""
        self.api_key = api_key or os.getenv("SPIDER_API_KEY")
        if not self.api_key:
            raise ValueError("Spider API密钥未提供")

        self.base_url = "https://api.spider.com/v1"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def scrape_url(self, url: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
        """
        抓取单个URL的内容

        Args:
            url: 要抓取的URL
            params: 抓取参数

        Returns:
            抓取结果列表
        """
        data = {
            "url": url,
            **(params or {})
        }
        return self._post_request("scrape", data)

    def crawl_url(self, url: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
        """
        爬取从URL开始的多个页面

        Args:
            url: 起始URL
            params: 爬取参数

        Returns:
            爬取结果列表
        """
        data = {
            "url": url,
            **(params or {})
        }
        return self._post_request("crawl", data)

    def _post_request(self, endpoint: str, data: Dict[str, Any]) -> Any:
        """发送POST请求到Spider API"""
        url = f"{self.base_url}/{endpoint}"

        response = requests.post(url, headers=self.headers, json=data)

        if response.status_code == 200:
            return response.json()
        else:
            try:
                error_msg = response.json().get("error", "未知错误")
            except:
                error_msg = f"状态码: {response.status_code}"
            raise Exception(f"Spider API请求失败: {error_msg}")


class SpiderScraperTool(BaseTool):
    """网页抓取爬虫工具"""

    name: str = "spider_scraper"
    args_schema: type[BaseModel] = ScraperArgsSchema
    description: str = "抓取和爬取网页内容的工具，可用于获取指定URL或多个页面的内容"

    def _run(self, url: str, mode: str = "crawl", limit: int = 0, depth: int = 0,
             blacklist: str = "", whitelist: str = "", readability: bool = False) -> str:
        """
        运行Spider爬虫工具

        Args:
            url: 要抓取的URL
            mode: 抓取模式 (crawl/scrape)
            limit: 最大页面数
            depth: 最大深度
            blacklist: 要排除的URL模式
            whitelist: 要包含的URL模式
            readability: 是否提高可读性

        Returns:
            抓取的文本内容
        """
        # 检查URL
        if not url:
            raise ValueError("请提供有效的URL")

        # 确保URL格式正确
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"

        # 获取API密钥
        api_key = os.getenv("SPIDER_API_KEY")
        if not api_key:
            raise ValueError("未找到SPIDER_API_KEY环境变量")

        # 配置爬取参数
        options = {
            "limit": limit,
            "depth": depth,
            "readability": readability
        }

        # 处理黑名单和白名单
        if blacklist:
            options["blacklist"] = blacklist.split(",")
        if whitelist:
            options["whitelist"] = whitelist.split(",")

        # 初始化Spider应用
        app = SpiderApp(api_key=api_key)

        try:
            # 根据模式执行抓取操作
            if mode == "scrape":
                results = app.scrape_url(url=url, params=options)
            else:  # crawl
                results = app.crawl_url(url=url, params=options)

            # 格式化结果
            formatted_result = ""
            for item in results:
                formatted_result += f"URL: {item.get('url', '')}\n"
                formatted_result += f"内容:\n{item.get('content', '')}\n\n"

            return formatted_result.strip() or "未找到内容"

        except Exception as e:
            return f"抓取过程中出错: {str(e)}"

    async def _arun(self, url: str, mode: str = "crawl", limit: int = 0, depth: int = 0,
                   blacklist: str = "", whitelist: str = "", readability: bool = False) -> str:
        """异步执行爬虫工具（调用同步方法）"""
        return self._run(url, mode, limit, depth, blacklist, whitelist, readability)


@add_attribute("args_schema", ScraperArgsSchema)
def spider_scraper(**kwargs) -> BaseTool:
    """返回网页抓取爬虫工具"""
    return SpiderScraperTool()
