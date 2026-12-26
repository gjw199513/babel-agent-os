#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:10
@Author  : gjw199513
@File    : twitter_trending.py
"""
import json
import requests
from typing import Optional, List, Dict, Any
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class TwitterTrendingArgsSchema(BaseModel):
    location: str = Field(description="获取特定地区的热门话题，如'global'、'us'、'japan'或'china'等", default="global")
    limit: int = Field(description="返回热门话题的数量", default=10)


class TwitterTrendingTool(BaseTool):
    """Twitter热榜分析工具实现"""
    name = "twitter_trending"
    description = "一个获取Twitter/X平台热门话题和热搜的工具，可以按地区筛选。"
    args_schema = TwitterTrendingArgsSchema
    
    def __init__(self, api_key=None, api_secret=None, bearer_token=None, **kwargs):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.api_secret = api_secret
        self.bearer_token = bearer_token
        self.api_url = "https://api.twitter.com/1.1/trends/place.json"
        self.location_ids = {
            "global": 1,  # 全球
            "us": 23424977,  # 美国
            "uk": 23424975,  # 英国
            "japan": 23424856,  # 日本
            "china": 23424781,  # 中国
            "india": 23424848,  # 印度
            "brazil": 23424768,  # 巴西
            "canada": 23424775,  # 加拿大
            "australia": 23424748,  # 澳大利亚
            "germany": 23424829,  # 德国
            "france": 23424819,  # 法国
        }
        
    def _run(self, location: str = "global", limit: int = 10) -> str:
        """获取Twitter热门话题"""
        # 获取地区ID
        location_id = self.location_ids.get(location.lower(), 1)  # 默认为全球
        
        # 准备API请求
        headers = {
            "Authorization": f"Bearer {self.bearer_token}",
            "Content-Type": "application/json"
        }
        
        params = {"id": location_id}
        
        try:
            response = requests.get(self.api_url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            
            if not data or len(data) == 0 or "trends" not in data[0]:
                return "未找到热门话题数据"
            
            trends = data[0]["trends"]
            trends = sorted(trends, key=lambda x: x.get("tweet_volume", 0) or 0, reverse=True)
            trends = trends[:min(limit, len(trends))]
            
            result = f"Twitter热门话题 ({location}):\n\n"
            for idx, trend in enumerate(trends, 1):
                name = trend.get("name", "未知")
                volume = trend.get("tweet_volume", "未知")
                url = trend.get("url", "#")
                result += f"{idx}. {name} - 讨论量: {volume}\n"
            
            return result
            
        except requests.RequestException as e:
            return f"获取Twitter热门话题失败: {str(e)}"
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            return f"解析Twitter数据失败: {str(e)}"


@add_attribute("args_schema", TwitterTrendingArgsSchema)
def twitter_trending(**kwargs) -> BaseTool:
    """返回Twitter热榜分析工具"""
    return TwitterTrendingTool(args_schema=TwitterTrendingArgsSchema, **kwargs) 