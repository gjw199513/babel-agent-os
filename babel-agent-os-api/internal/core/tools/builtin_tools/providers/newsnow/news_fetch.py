#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/10 10:00
@Author  : Open Source Contributors
@File    : news_fetch.py
"""
import json
import os
from typing import Any, Dict, List, Type

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class NewsFetchArgsSchema(BaseModel):
    """用于获取热门新闻的参数"""
    source: str = Field(
        description="要获取的新闻源平台，可选值包括: zhihu(知乎), weibo(微博), bilibili(B站), github(GitHub), toutiao(今日头条), v2ex, pcbeta(远景论坛), sputniknewscn(俄罗斯卫星通讯社), fastbull(快牛财经), ghxi(果核剥壳), kaopu(靠谱), kuaishou(快手), linuxdo(Linux中国), nowcoder(牛客网), _36kr(36氪), cankaoxiaoxi(参考消息), producthunt(Product Hunt), smzdm(什么值得买), solidot(Solidot), thepaper(澎湃新闻), tieba(百度贴吧), wallstreetcn(华尔街见闻), xueqiu(雪球), zaobao(联合早报), douyin(抖音), gelonghui(格隆汇), hackernews(Hacker News), ithome(IT之家), jin10(金十数据), baidu(百度)等",
        default="zhihu"
    )
    count: int = Field(
        description="需要获取的新闻条数，默认10条",
        default=10
    )


class NewsFetchTool(BaseTool):
    """获取各大平台热门新闻的工具"""
    name: str = "news_fetch"
    description: str = "获取来自各大热门网站的实时热门新闻，包括知乎、微博、B站、GitHub等多个平台"
    args_schema: Type[BaseModel] = NewsFetchArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """根据传入的新闻源获取热门新闻"""
        try:
            # 获取API密钥（如果有的话）
            api_key = os.getenv("NEWSNOW_API_KEY", "")

            # 获取参数
            source = kwargs.get("source", "zhihu")
            count = kwargs.get("count", 10)

            # 根据不同的新闻源调用不同的获取函数
            if source == "zhihu":
                news = self._fetch_zhihu()
            elif source == "weibo":
                news = self._fetch_weibo()
            elif source == "bilibili":
                news = self._fetch_bilibili()
            elif source == "github":
                news = self._fetch_github()
            elif source == "toutiao":
                news = self._fetch_toutiao()
            elif source == "v2ex":
                news = self._fetch_v2ex()
            elif source == "pcbeta":
                news = self._fetch_pcbeta()
            elif source == "sputniknewscn":
                news = self._fetch_sputniknewscn()
            elif source == "fastbull":
                news = self._fetch_fastbull()
            elif source == "ghxi":
                news = self._fetch_ghxi()
            elif source == "kaopu":
                news = self._fetch_kaopu()
            elif source == "kuaishou":
                news = self._fetch_kuaishou()
            elif source == "linuxdo":
                news = self._fetch_linuxdo()
            elif source == "nowcoder":
                news = self._fetch_nowcoder()
            elif source == "_36kr":
                news = self._fetch_36kr()
            elif source == "cankaoxiaoxi":
                news = self._fetch_cankaoxiaoxi()
            elif source == "producthunt":
                news = self._fetch_producthunt()
            elif source == "smzdm":
                news = self._fetch_smzdm()
            elif source == "solidot":
                news = self._fetch_solidot()
            elif source == "thepaper":
                news = self._fetch_thepaper()
            elif source == "tieba":
                news = self._fetch_tieba()
            elif source == "wallstreetcn":
                news = self._fetch_wallstreetcn()
            elif source == "xueqiu":
                news = self._fetch_xueqiu()
            elif source == "zaobao":
                news = self._fetch_zaobao()
            elif source == "douyin":
                news = self._fetch_douyin()
            elif source == "gelonghui":
                news = self._fetch_gelonghui()
            elif source == "hackernews":
                news = self._fetch_hackernews()
            elif source == "ithome":
                news = self._fetch_ithome()
            elif source == "jin10":
                news = self._fetch_jin10()
            elif source == "baidu":
                news = self._fetch_baidu()
            else:
                return f"不支持的新闻源: {source}，请选择zhihu、weibo、bilibili、github、toutiao、v2ex等支持的平台"

            # 限制返回的新闻条数
            news = news[:min(count, len(news))]

            # 格式化结果
            result = {
                "source": source,
                "total": len(news),
                "news": news
            }

            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            return f"获取新闻失败: {str(e)}"

    def _fetch_zhihu(self) -> List[Dict[str, Any]]:
        """获取知乎热榜"""
        try:
            url = "https://www.zhihu.com/api/v3/feed/topstory/hot-lists/total?limit=50&desktop=true"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", []):
                target = item.get("target", {})
                news_list.append({
                    "title": target.get("title", ""),
                    "url": f"https://www.zhihu.com/question/{target.get('id', '')}",
                    "hot": target.get("metrics", {}).get("heat", {}).get("value", 0),
                    "excerpt": target.get("excerpt", "")
                })

            return news_list
        except Exception as e:
            print(f"获取知乎热榜失败: {str(e)}")
            return []

    def _fetch_weibo(self) -> List[Dict[str, Any]]:
        """获取微博热搜"""
        try:
            url = "https://weibo.com/ajax/side/hotSearch"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("realtime", []):
                if item.get("is_ad"):
                    continue

                keyword = item.get("word_scheme", f"#{item.get('word', '')}#")
                news_list.append({
                    "title": item.get("word", ""),
                    "url": f"https://s.weibo.com/weibo?q={keyword}",
                    "hot": item.get("num", 0),
                    "icon_type": item.get("small_icon_desc", "")
                })

            return news_list
        except Exception as e:
            print(f"获取微博热搜失败: {str(e)}")
            return []

    def _fetch_bilibili(self) -> List[Dict[str, Any]]:
        """获取B站热门视频"""
        try:
            url = "https://api.bilibili.com/x/web-interface/popular?ps=20&pn=1"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("list", []):
                news_list.append({
                    "title": item.get("title", ""),
                    "url": f"https://www.bilibili.com/video/{item.get('bvid', '')}",
                    "views": item.get("stat", {}).get("view", 0),
                    "author": item.get("owner", {}).get("name", ""),
                    "cover": item.get("pic", "")
                })

            return news_list
        except Exception as e:
            print(f"获取B站热门视频失败: {str(e)}")
            return []

    def _fetch_github(self) -> List[Dict[str, Any]]:
        """获取GitHub趋势项目"""
        try:
            url = "https://github.com/trending?spoken_language_code="
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()

            import re
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")
            articles = soup.select("main .Box div[data-hpc] > article")

            news_list = []
            for article in articles:
                title_element = article.select_one("h2 a")
                if not title_element:
                    continue

                title = title_element.text.strip().replace('\n', '').replace(' ', '')
                url = title_element.get("href", "")
                star_element = article.select_one("[href$=stargazers]")
                star = star_element.text.strip().replace('\n', '').replace(' ', '') if star_element else ""
                desc_element = article.select_one("p")
                desc = desc_element.text.strip() if desc_element else ""

                news_list.append({
                    "title": title,
                    "url": f"https://github.com{url}",
                    "stars": star,
                    "description": desc
                })

            return news_list
        except Exception as e:
            print(f"获取GitHub趋势项目失败: {str(e)}")
            return []

    def _fetch_toutiao(self) -> List[Dict[str, Any]]:
        """获取今日头条热榜"""
        try:
            url = "https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", []):
                news_list.append({
                    "title": item.get("Title", ""),
                    "url": f"https://www.toutiao.com/trending/{item.get('ClusterIdStr', '')}",
                    "hot": item.get("HotValue", 0),
                    "label": item.get("LabelDesc", "")
                })

            return news_list
        except Exception as e:
            print(f"获取今日头条热榜失败: {str(e)}")
            return []

    def _fetch_v2ex(self) -> List[Dict[str, Any]]:
        """获取V2EX热门话题"""
        try:
            url = "https://v2ex.com/api/topics/hot.json"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data:
                news_list.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "replies": item.get("replies", 0),
                    "node": item.get("node", {}).get("title", ""),
                    "content": item.get("content", "")
                })

            return news_list
        except Exception as e:
            print(f"获取V2EX热门话题失败: {str(e)}")
            return []

    def _fetch_pcbeta(self) -> List[Dict[str, Any]]:
        """获取远景论坛热门帖子"""
        try:
            url = "https://bbs.pcbeta.com/forum.php?mod=guide&view=hot"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            response.encoding = "utf-8"

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")
            news_items = soup.select(".threadlist tbody tr")

            news_list = []
            for item in news_items:
                title_element = item.select_one("th.new a")
                if not title_element:
                    continue

                title = title_element.text.strip()
                url = title_element.get("href", "")
                if url and not url.startswith("http"):
                    url = f"https://bbs.pcbeta.com/{url}"

                author_element = item.select_one("td.by cite a")
                author = author_element.text.strip() if author_element else ""

                time_element = item.select_one("td.by em")
                time = time_element.text.strip() if time_element else ""

                news_list.append({
                    "title": title,
                    "url": url,
                    "author": author,
                    "time": time
                })

            return news_list
        except Exception as e:
            print(f"获取远景论坛热门帖子失败: {str(e)}")
            return []

    def _fetch_sputniknewscn(self) -> List[Dict[str, Any]]:
        """获取俄罗斯卫星通讯社中文网热门新闻"""
        try:
            url = "https://sputniknews.cn/api/v2/news"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            params = {
                "limit": 20,
                "offset": 0,
                "sort": "date",
                "language": "zh"
            }
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", []):
                news_list.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "time": item.get("date", ""),
                    "summary": item.get("description", ""),
                    "image": item.get("image", "")
                })

            return news_list
        except Exception as e:
            print(f"获取俄罗斯卫星通讯社中文网热门新闻失败: {str(e)}")
            return []

    def _fetch_fastbull(self) -> List[Dict[str, Any]]:
        """获取快牛财经热门资讯"""
        try:
            url = "https://www.fastbull.cn/api/v1/news/list"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            params = {
                "page": 1,
                "size": 20,
                "category": "all"
            }
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("list", []):
                news_list.append({
                    "title": item.get("title", ""),
                    "url": f"https://www.fastbull.cn/news/{item.get('id', '')}",
                    "time": item.get("publishTime", ""),
                    "summary": item.get("summary", ""),
                    "source": item.get("source", "")
                })

            return news_list
        except Exception as e:
            print(f"获取快牛财经热门资讯失败: {str(e)}")
            return []

    def _fetch_ghxi(self) -> List[Dict[str, Any]]:
        """获取果核剥壳热门文章"""
        try:
            url = "https://www.ghxi.com/wp-json/wp/v2/posts"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            params = {
                "per_page": 20,
                "page": 1
            }
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data:
                news_list.append({
                    "title": item.get("title", {}).get("rendered", ""),
                    "url": item.get("link", ""),
                    "time": item.get("date", ""),
                    "summary": item.get("excerpt", {}).get("rendered", "").replace("<p>", "").replace("</p>", ""),
                    "author": item.get("_embedded", {}).get("author", [{}])[0].get("name", "")
                })

            return news_list
        except Exception as e:
            print(f"获取果核剥壳热门文章失败: {str(e)}")
            return []

    def _fetch_kaopu(self) -> List[Dict[str, Any]]:
        """获取靠谱热门文章"""
        try:
            url = "https://kaopu.info/api/posts"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            params = {
                "page": 1,
                "per_page": 20
            }
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", []):
                news_list.append({
                    "title": item.get("title", ""),
                    "url": f"https://kaopu.info/post/{item.get('slug', '')}",
                    "time": item.get("created_at", ""),
                    "summary": item.get("excerpt", ""),
                    "author": item.get("author", {}).get("name", "")
                })

            return news_list
        except Exception as e:
            print(f"获取靠谱热门文章失败: {str(e)}")
            return []

    def _fetch_kuaishou(self) -> List[Dict[str, Any]]:
        """获取快手热门视频"""
        try:
            url = "https://www.kuaishou.com/graphql"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
                "Content-Type": "application/json"
            }
            data = {
                "operationName": "visionHotVideo",
                "variables": {
                    "page": "hot",
                    "pcursor": "",
                    "pageSize": 20
                },
                "query": "query visionHotVideo($page: String, $pcursor: String, $pageSize: Int) { visionHotVideo(page: $page, pcursor: $pcursor, pageSize: $pageSize) { result pcursor feeds { currentPcursor work { id caption coverUrl photoUrl viewCount likeCount commentCount timestamp } } } }"
            }
            response = requests.post(url, headers=headers, json=data)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("visionHotVideo", {}).get("feeds", []):
                work = item.get("work", {})
                news_list.append({
                    "title": work.get("caption", ""),
                    "url": f"https://www.kuaishou.com/short-video/{work.get('id', '')}",
                    "views": work.get("viewCount", 0),
                    "likes": work.get("likeCount", 0),
                    "comments": work.get("commentCount", 0),
                    "cover": work.get("coverUrl", "")
                })

            return news_list
        except Exception as e:
            print(f"获取快手热门视频失败: {str(e)}")
            return []

    def _fetch_linuxdo(self) -> List[Dict[str, Any]]:
        """获取Linux中国热门文章"""
        try:
            url = "https://linux.cn/portal.php"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            response.encoding = "utf-8"

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")
            news_items = soup.select(".bm_c .xw0")

            news_list = []
            for item in news_items:
                title_element = item.select_one("a")
                if not title_element:
                    continue

                title = title_element.text.strip()
                url = title_element.get("href", "")
                if url and not url.startswith("http"):
                    url = f"https://linux.cn/{url}"

                news_list.append({
                    "title": title,
                    "url": url
                })

            return news_list
        except Exception as e:
            print(f"获取Linux中国热门文章失败: {str(e)}")
            return []

    def _fetch_nowcoder(self) -> List[Dict[str, Any]]:
        """获取牛客网热门帖子"""
        try:
            url = "https://www.nowcoder.com/discuss/experience"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")
            news_items = soup.select(".discuss-main .discuss-list .discuss-item")

            news_list = []
            for item in news_items:
                title_element = item.select_one(".discuss-title a")
                if not title_element:
                    continue

                title = title_element.text.strip()
                url = title_element.get("href", "")
                if url and not url.startswith("http"):
                    url = f"https://www.nowcoder.com{url}"

                author_element = item.select_one(".discuss-user .user-name")
                author = author_element.text.strip() if author_element else ""

                time_element = item.select_one(".discuss-time")
                time = time_element.text.strip() if time_element else ""

                news_list.append({
                    "title": title,
                    "url": url,
                    "author": author,
                    "time": time
                })

            return news_list
        except Exception as e:
            print(f"获取牛客网热门帖子失败: {str(e)}")
            return []

    def _fetch_36kr(self) -> List[Dict[str, Any]]:
        """获取36氪热门文章"""
        try:
            url = "https://www.36kr.com/api/newsflash"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            params = {
                "page": 1,
                "page_size": 20
            }
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("itemList", []):
                news_list.append({
                    "title": item.get("title", ""),
                    "url": f"https://www.36kr.com/p/{item.get('id', '')}",
                    "time": item.get("published_at", ""),
                    "summary": item.get("description", ""),
                    "source": item.get("source", "")
                })

            return news_list
        except Exception as e:
            print(f"获取36氪热门文章失败: {str(e)}")
            return []

    def _fetch_cankaoxiaoxi(self) -> List[Dict[str, Any]]:
        """获取参考消息热门文章"""
        try:
            url = "https://www.cankaoxiaoxi.com/"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            response.encoding = "utf-8"

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")
            news_items = soup.select(".news-list li")

            news_list = []
            for item in news_items:
                title_element = item.select_one("a")
                if not title_element:
                    continue

                title = title_element.text.strip()
                url = title_element.get("href", "")
                if url and not url.startswith("http"):
                    url = f"https://www.cankaoxiaoxi.com{url}"

                time_element = item.select_one(".time")
                time = time_element.text.strip() if time_element else ""

                news_list.append({
                    "title": title,
                    "url": url,
                    "time": time
                })

            return news_list
        except Exception as e:
            print(f"获取参考消息热门文章失败: {str(e)}")
            return []

    def _fetch_producthunt(self) -> List[Dict[str, Any]]:
        """获取Product Hunt热门产品"""
        try:
            url = "https://api.producthunt.com/v2/api/graphql"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            data = {
                "query": """
                query {
                  posts(first: 20) {
                    edges {
                      node {
                        id
                        name
                        tagline
                        url
                        thumbnail
                        votesCount
                        website
                        createdAt
                        makers {
                          name
                          username
                        }
                      }
                    }
                  }
                }
                """
            }
            response = requests.post(url, headers=headers, json=data)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for edge in data.get("data", {}).get("posts", {}).get("edges", []):
                node = edge.get("node", {})
                makers = node.get("makers", [])
                maker_names = [maker.get("name", "") for maker in makers if maker.get("name")]

                news_list.append({
                    "title": node.get("name", ""),
                    "url": node.get("url", ""),
                    "tagline": node.get("tagline", ""),
                    "votes": node.get("votesCount", 0),
                    "website": node.get("website", ""),
                    "makers": maker_names,
                    "thumbnail": node.get("thumbnail", "")
                })

            return news_list
        except Exception as e:
            print(f"获取Product Hunt热门产品失败: {str(e)}")
            return []

    def _fetch_smzdm(self) -> List[Dict[str, Any]]:
        """获取什么值得买热门好价"""
        try:
            url = "https://www.smzdm.com/homepage/json_more?p=1&filter=h"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("articles", []):
                news_list.append({
                    "title": item.get("article_title", ""),
                    "url": item.get("article_url", ""),
                    "price": item.get("article_price", ""),
                    "mall": item.get("article_mall", ""),
                    "worth": item.get("worth", 0),
                    "unworth": item.get("unworth", 0),
                    "time": item.get("article_pubdate", "")
                })

            return news_list
        except Exception as e:
            print(f"获取什么值得买热门好价失败: {str(e)}")
            return []

    def _fetch_solidot(self) -> List[Dict[str, Any]]:
        """获取Solidot奇客资讯"""
        try:
            url = "https://www.solidot.org/"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            response.encoding = "utf-8"

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")
            news_items = soup.select("#center .block_m")

            news_list = []
            for item in news_items:
                title_element = item.select_one("div.bg_htit h2 a")
                if not title_element:
                    continue

                title = title_element.text.strip()
                url = title_element.get("href", "")
                if url and not url.startswith("http"):
                    url = f"https://www.solidot.org{url}"

                content_element = item.select_one("div.p_content")
                content = content_element.text.strip() if content_element else ""

                news_list.append({
                    "title": title,
                    "url": url,
                    "content": content
                })

            return news_list
        except Exception as e:
            print(f"获取Solidot奇客资讯失败: {str(e)}")
            return []

    def _fetch_thepaper(self) -> List[Dict[str, Any]]:
        """获取澎湃新闻热门文章"""
        try:
            url = "https://www.thepaper.cn/load_chosen.jsp"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")
            news_items = soup.select(".news_li")

            news_list = []
            for item in news_items:
                title_element = item.select_one("h2 a")
                if not title_element:
                    continue

                title = title_element.text.strip()
                url = title_element.get("href", "")
                if url and not url.startswith("http"):
                    url = f"https://www.thepaper.cn/{url}"

                summary_element = item.select_one(".news_tu p")
                summary = summary_element.text.strip() if summary_element else ""

                news_list.append({
                    "title": title,
                    "url": url,
                    "summary": summary
                })

            return news_list
        except Exception as e:
            print(f"获取澎湃新闻热门文章失败: {str(e)}")
            return []

    def _fetch_tieba(self) -> List[Dict[str, Any]]:
        """获取百度贴吧热门帖子"""
        try:
            url = "https://tieba.baidu.com/hottopic/browse/topicList"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("bang_topic", {}).get("topic_list", []):
                news_list.append({
                    "title": item.get("topic_name", ""),
                    "url": f"https://tieba.baidu.com/hottopic/browse/topicList?res_type=1&red_tag={item.get('topic_id', '')}",
                    "hot": item.get("topic_hot", 0),
                    "desc": item.get("topic_desc", "")
                })

            return news_list
        except Exception as e:
            print(f"获取百度贴吧热门帖子失败: {str(e)}")
            return []

    def _fetch_wallstreetcn(self) -> List[Dict[str, Any]]:
        """获取华尔街见闻热门资讯"""
        try:
            url = "https://api.wallstreetcn.com/apiv1/content/articles/rss"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "xml")
            news_items = soup.select("item")

            news_list = []
            for item in news_items:
                title = item.select_one("title").text.strip() if item.select_one("title") else ""
                url = item.select_one("link").text.strip() if item.select_one("link") else ""
                pub_date = item.select_one("pubDate").text.strip() if item.select_one("pubDate") else ""
                description = item.select_one("description").text.strip() if item.select_one("description") else ""

                news_list.append({
                    "title": title,
                    "url": url,
                    "pub_date": pub_date,
                    "description": description
                })

            return news_list
        except Exception as e:
            print(f"获取华尔街见闻热门资讯失败: {str(e)}")
            return []

    def _fetch_xueqiu(self) -> List[Dict[str, Any]]:
        """获取雪球热门话题"""
        try:
            url = "https://xueqiu.com/hots/topic"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
                "Referer": "https://xueqiu.com/",
                "Accept": "application/json"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", []):
                news_list.append({
                    "title": item.get("title", ""),
                    "url": f"https://xueqiu.com{topic.get('target', '')}",
                    "hot": item.get("hot", 0),
                    "desc": item.get("text", "")
                })

            return news_list
        except Exception as e:
            print(f"获取雪球热门话题失败: {str(e)}")
            return []

    def _fetch_zaobao(self) -> List[Dict[str, Any]]:
        """获取联合早报热门新闻"""
        try:
            url = "https://www.zaobao.com.sg/realtime/china"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            response.encoding = "utf-8"

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")
            news_items = soup.select(".list-unstyled li")

            news_list = []
            for item in news_items:
                title_element = item.select_one("a")
                if not title_element:
                    continue

                title = title_element.text.strip()
                url = title_element.get("href", "")
                if url and not url.startswith("http"):
                    url = f"https://www.zaobao.com.sg{url}"

                time_element = item.select_one(".time")
                time = time_element.text.strip() if time_element else ""

                news_list.append({
                    "title": title,
                    "url": url,
                    "time": time
                })

            return news_list
        except Exception as e:
            print(f"获取联合早报热门新闻失败: {str(e)}")
            return []

    def _fetch_douyin(self) -> List[Dict[str, Any]]:
        """获取抖音热门视频"""
        try:
            url = "https://www.douyin.com/aweme/v1/web/hot/search/list/"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
                "Referer": "https://www.douyin.com/",
                "Accept": "application/json"
            }
            params = {
                "device_platform": "webapp",
                "aid": "6383",
                "channel": "channel_pc_web",
                "pc_client_type": "1",
                "version_code": "170400",
                "version_name": "17.4.0",
                "cookie_enabled": "true",
                "screen_width": "1920",
                "screen_height": "1080",
                "browser_language": "zh-CN",
                "browser_platform": "MacIntel",
                "browser_name": "Chrome",
                "browser_version": "123.0.0.0",
                "browser_online": "true",
                "engine_name": "Blink",
                "engine_version": "123.0.0.0",
                "os_name": "Mac OS",
                "os_version": "10_15_7",
                "cpu_core_num": "8",
                "device_memory": "8",
                "platform": "PC",
                "downlink": "10",
                "effective_type": "4g",
                "round_trip_time": "50",
                "webid": "7158288523463362079",
                "msToken": "abcdefghijklmnopqrstuvwxyz123456",
                "X-Bogus": "DFSzswVLQQUANH/9SXc3X8X8X8X8",
                "_signature": "abcdefghijklmnopqrstuvwxyz123456"
            }
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("word_list", []):
                news_list.append({
                    "title": item.get("word", ""),
                    "url": f"https://www.douyin.com/search/{item.get('word', '')}",
                    "hot": item.get("hot_value", 0),
                    "desc": item.get("label", "")
                })

            return news_list
        except Exception as e:
            print(f"获取抖音热门视频失败: {str(e)}")
            return []

    def _fetch_gelonghui(self) -> List[Dict[str, Any]]:
        """获取格隆汇快讯"""
        try:
            url = "https://www.gelonghui.com/api/finance-market/fast-news/list"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("items", []):
                news_list.append({
                    "title": item.get("title", ""),
                    "url": f"https://www.gelonghui.com/live/{item.get('id', '')}",
                    "time": item.get("createTime", ""),
                    "content": item.get("content", "")
                })

            return news_list
        except Exception as e:
            print(f"获取格隆汇快讯失败: {str(e)}")
            return []

    def _fetch_hackernews(self) -> List[Dict[str, Any]]:
        """获取Hacker News热门文章"""
        try:
            url = "https://hacker-news.firebaseio.com/v0/topstories.json"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            story_ids = response.json()

            news_list = []
            for story_id in story_ids[:20]:  # 只获取前20条
                story_url = f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json"
                story_response = requests.get(story_url, headers=headers)
                story_response.raise_for_status()
                story = story_response.json()

                if story and story.get("type") == "story":
                    news_list.append({
                        "title": story.get("title", ""),
                        "url": story.get("url", f"https://news.ycombinator.com/item?id={story_id}"),
                        "score": story.get("score", 0),
                        "by": story.get("by", ""),
                        "time": story.get("time", 0),
                        "descendants": story.get("descendants", 0)
                    })

            return news_list
        except Exception as e:
            print(f"获取Hacker News热门文章失败: {str(e)}")
            return []

    def _fetch_ithome(self) -> List[Dict[str, Any]]:
        """获取IT之家热门文章"""
        try:
            url = "https://www.ithome.com/block/rank.html"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            response.encoding = "utf-8"

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")
            news_items = soup.select(".rank-name")

            news_list = []
            for item in news_items:
                title_element = item.select_one("a")
                if not title_element:
                    continue

                title = title_element.text.strip()
                url = title_element.get("href", "")
                if url and not url.startswith("http"):
                    url = f"https://www.ithome.com{url}"

                news_list.append({
                    "title": title,
                    "url": url
                })

            return news_list
        except Exception as e:
            print(f"获取IT之家热门文章失败: {str(e)}")
            return []

    def _fetch_jin10(self) -> List[Dict[str, Any]]:
        """获取金十数据热门快讯"""
        try:
            url = "https://flash-api.jin10.com/get_flash_list"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
                "x-app-id": "bVBF4FyRTn5NJF5n",
                "x-version": "1.0.0"
            }
            params = {
                "channel": "jin10",
                "max_time": "",
                "vip": "1"
            }
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()

            news_list = []
            for item in data.get("data", {}).get("data", []):
                news_list.append({
                    "title": item.get("title", ""),
                    "url": f"https://www.jin10.com/flash/{item.get('id', '')}.html",
                    "time": item.get("time", ""),
                    "importance": item.get("important", 0)
                })

            return news_list
        except Exception as e:
            print(f"获取金十数据热门快讯失败: {str(e)}")
            return []

    def _fetch_baidu(self) -> List[Dict[str, Any]]:
        """获取百度热搜榜"""
        try:
            url = "https://top.baidu.com/board?tab=realtime"
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            }
            response = requests.get(url, headers=headers)
            response.raise_for_status()

            import re
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(response.text, "html.parser")

            # 尝试从页面提取数据JSON
            pattern = r'<!--s-data:(.*?)-->'
            matches = re.findall(pattern, response.text)

            news_list = []
            if matches:
                data = json.loads(matches[0])
                for item in data.get("data", {}).get("cards", [0]).get("content", []):
                    news_list.append({
                        "title": item.get("query", ""),
                        "url": f"https://www.baidu.com/s?wd={item.get('query', '')}",
                        "index": item.get("index", 0),
                        "content": item.get("desc", ""),
                        "hot": item.get("hotScore", 0)
                    })

            return news_list
        except Exception as e:
            print(f"获取百度热搜榜失败: {str(e)}")
            return []


@add_attribute("args_schema", NewsFetchArgsSchema)
def news_fetch(**kwargs) -> BaseTool:
    """获取热门新闻工具"""
    return NewsFetchTool()
