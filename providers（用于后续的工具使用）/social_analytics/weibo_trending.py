#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:15
@Author  : gjw199513
@File    : weibo_trending.py
"""
import json
import requests
from typing import Optional, List, Dict, Any
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class WeiboTrendingArgsSchema(BaseModel):
    category: str = Field(description="热搜分类，如'social'(社会)、'entertainment'(娱乐)、'tech'(科技)等", default="all")
    limit: int = Field(description="返回热搜数量", default=20)


class WeiboTrendingTool(BaseTool):
    """微博热搜分析工具实现"""
    name = "weibo_trending"
    description = "一个获取微博热搜榜的工具，可以按分类筛选热搜内容。"
    args_schema = WeiboTrendingArgsSchema
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.api_url = "https://weibo.com/ajax/statuses/hot_band"
        self.category_map = {
            "all": "全部",
            "social": "社会",
            "entertainment": "娱乐",
            "tech": "科技",
            "sports": "体育",
            "finance": "财经",
            "games": "游戏",
        }
        
    def _run(self, category: str = "all", limit: int = 20) -> str:
        """获取微博热搜榜"""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "application/json",
            "Referer": "https://weibo.com/",
        }
        
        try:
            response = requests.get(self.api_url, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            if not data or "data" not in data or "band_list" not in data["data"]:
                return "未找到微博热搜数据"
            
            hot_topics = data["data"]["band_list"]
            
            # 根据分类过滤
            if category != "all":
                category_name = self.category_map.get(category, "全部")
                hot_topics = [topic for topic in hot_topics if category_name in topic.get("category", "")]
            
            # 限制数量
            hot_topics = hot_topics[:min(limit, len(hot_topics))]
            
            result = "微博热搜榜:\n\n"
            for idx, topic in enumerate(hot_topics, 1):
                name = topic.get("word", "未知")
                hot_value = topic.get("raw_hot", "未知")
                category = topic.get("category", "未分类")
                label = topic.get("label_name", "")
                
                # 添加标签（如"新"、"热"、"爆"等）
                label_text = f"[{label}] " if label else ""
                
                result += f"{idx}. {label_text}{name} - 热度: {hot_value} - 分类: {category}\n"
            
            return result
            
        except requests.RequestException as e:
            return f"获取微博热搜失败: {str(e)}"
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            return f"解析微博数据失败: {str(e)}"


@add_attribute("args_schema", WeiboTrendingArgsSchema)
def weibo_trending(**kwargs) -> BaseTool:
    """返回微博热搜分析工具"""
    return WeiboTrendingTool(args_schema=WeiboTrendingArgsSchema, **kwargs) 