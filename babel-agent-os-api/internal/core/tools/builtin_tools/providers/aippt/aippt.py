#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 10:00
@Author  : Open Source Contributors
@File    : aippt.py
"""
import time
import hmac
import hashlib
import json
from typing import Any, ClassVar, Dict, List, Optional, Tuple, Union
from threading import Lock

import httpx
import requests
from yarl import URL
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class AIPPTInput(BaseModel):
    """AIPPT生成工具输入参数"""
    title: str = Field(description="PPT的标题，将用于生成PPT大纲")
    outline: str = Field(default="", description="PPT的大纲，如果提供将用于生成PPT内容")
    model: str = Field(
        default="aippt",
        description="生成大纲的LLM模型，可选择'aippt'(默认模型)或'wenxin'(文心一言)"
    )
    color: str = Field(
        default="__default__",
        description="PPT的配色方案ID"
    )
    style: str = Field(
        default="__default__",
        description="PPT的样式ID"
    )


class AIPPTTool(BaseTool):
    """AIPPT生成工具"""
    name: str = "aippt_generate"
    description: str = "一个AI一键生成PPT的工具，输入内容主题，让AI为你生成完整PPT"
    args_schema: type[BaseModel] = AIPPTInput

    # API相关配置
    _api_base_url: ClassVar[URL] = URL("https://co.aippt.cn/api")
    _api_token_cache: ClassVar[Dict[str, Dict[str, Union[str, float]]]] = {}
    _style_cache: ClassVar[Dict[str, Dict[str, Union[List[Dict[str, Any]], float]]]] = {}

    _api_token_cache_lock: ClassVar[Lock] = Lock()
    _style_cache_lock: ClassVar[Lock] = Lock()

    _task_type_map: ClassVar[dict[str, int]] = {
        "auto": 1,
        "markdown": 7,
    }

    def __init__(self, **kwargs: Any):
        """初始化工具"""
        super().__init__(**kwargs)

    def _run(
        self,
        title: str,
        outline: str = "",
        model: str = "aippt",
        color: str = "__default__",
        style: str = "__default__"
    ) -> str:
        """运行AIPPT生成工具"""
        if not title:
            return "请提供PPT的标题"

        if not model:
            return "请提供生成模型类型"

        # 这里需要用户提供凭据，实际使用时需要从系统获取
        credentials = {
            "aippt_access_key": "YOUR_ACCESS_KEY",
            "aippt_secret_key": "YOUR_SECRET_KEY"
        }

        # 模拟用户ID
        user_id = "test_user_id"

        # 创建任务
        task_id = self._create_task(
            type=self._task_type_map["auto" if not outline else "markdown"],
            title=title,
            content=outline,
            user_id=user_id,
            credentials=credentials
        )

        # 获取样式
        if color == "__default__":
            color_id = ""
        else:
            color_id = int(color.split("-")[1])

        if style == "__default__":
            style_id = ""
        else:
            style_id = int(style.split("-")[1])

        suit_id = self._get_suit(style_id=style_id, colour_id=color_id, user_id=user_id, credentials=credentials)

        # 如果没有提供大纲，则生成大纲和内容
        if not outline:
            self._generate_outline(task_id=task_id, model=model, user_id=user_id, credentials=credentials)
            self._generate_content(task_id=task_id, model=model, user_id=user_id, credentials=credentials)

        # 生成PPT
        _, ppt_url = self._generate_ppt(task_id=task_id, suit_id=suit_id, user_id=user_id, credentials=credentials)

        return f"PPT已成功创建，下载链接: {ppt_url}"

    def _create_task(self, type: int, title: str, content: str, user_id: str, credentials: Dict[str, str]) -> str:
        """创建PPT生成任务"""
        headers = {
            "x-channel": "",
            "x-api-key": credentials["aippt_access_key"],
            "x-token": self._get_api_token(credentials=credentials, user_id=user_id),
        }

        response = httpx.post(
            str(self._api_base_url / "ai" / "chat" / "v2" / "task"),
            headers=headers,
            files={"type": ("", str(type)), "title": ("", title), "content": ("", content)},
        )

        if response.status_code != 200:
            raise Exception(f"连接AIPPT失败: {response.text}")

        response_data = response.json()
        if response_data.get("code") != 0:
            raise Exception(f"创建任务失败: {response_data.get('msg')}")

        return response_data.get("data", {}).get("id")

    def _generate_outline(self, task_id: str, model: str, user_id: str, credentials: Dict[str, str]) -> str:
        """生成PPT大纲"""
        api_url = (
            self._api_base_url / "ai" / "chat" / "outline"
            if model == "aippt"
            else self._api_base_url / "ai" / "chat" / "wx" / "outline"
        )
        api_url %= {"task_id": task_id}

        headers = {
            "x-channel": "",
            "x-api-key": credentials["aippt_access_key"],
            "x-token": self._get_api_token(credentials=credentials, user_id=user_id),
        }

        response = requests.get(url=str(api_url), headers=headers, stream=True, timeout=(10, 60))

        if response.status_code != 200:
            raise Exception(f"连接AIPPT失败: {response.text}")

        outline = ""
        for chunk in response.iter_lines(delimiter=b"\n\n"):
            if not chunk:
                continue

            event = ""
            lines = chunk.decode("utf-8").split("\n")
            for line in lines:
                if line.startswith("event:"):
                    event = line[6:]
                elif line.startswith("data:"):
                    data = line[5:]
                    if event == "message":
                        try:
                            data = json.loads(data)
                            outline += data.get("content", "")
                        except Exception:
                            pass
                    elif event == "close":
                        break
                    elif event in {"error", "filter"}:
                        raise Exception(f"生成大纲失败: {data}")

        return outline

    def _generate_content(self, task_id: str, model: str, user_id: str, credentials: Dict[str, str]) -> str:
        """生成PPT内容"""
        api_url = (
            self._api_base_url / "ai" / "chat" / "content"
            if model == "aippt"
            else self._api_base_url / "ai" / "chat" / "wx" / "content"
        )
        api_url %= {"task_id": task_id}

        headers = {
            "x-channel": "",
            "x-api-key": credentials["aippt_access_key"],
            "x-token": self._get_api_token(credentials=credentials, user_id=user_id),
        }

        response = requests.get(url=str(api_url), headers=headers, stream=True, timeout=(10, 60))

        if response.status_code != 200:
            raise Exception(f"连接AIPPT失败: {response.text}")

        # 解析内容响应
        content = ""
        if model == "aippt":
            for chunk in response.iter_lines(delimiter=b"\n\n"):
                if not chunk:
                    continue

                event = ""
                lines = chunk.decode("utf-8").split("\n")
                for line in lines:
                    if line.startswith("event:"):
                        event = line[6:]
                    elif line.startswith("data:"):
                        data = line[5:]
                        if event == "message":
                            try:
                                data = json.loads(data)
                                content += data.get("content", "")
                            except Exception:
                                pass
                        elif event == "close":
                            break
                        elif event in {"error", "filter"}:
                            raise Exception(f"生成内容失败: {data}")
        else:
            for line in response.iter_lines():
                if not line:
                    continue

                try:
                    line_str = line.decode("utf-8")
                    if line_str.startswith("data:"):
                        data = line_str[5:]
                        if data == "[DONE]":
                            break
                        data = json.loads(data)
                        if data.get("choices"):
                            delta = data["choices"][0].get("delta", {})
                            if delta.get("content"):
                                content += delta["content"]
                except Exception:
                    pass

        return content

    def _generate_ppt(self, task_id: str, suit_id: int, user_id: str, credentials: Dict[str, str]) -> Tuple[str, str]:
        """生成PPT"""
        api_url = self._api_base_url / "ai" / "chat" / "ppt"
        api_url %= {"task_id": task_id}

        headers = {
            "x-channel": "",
            "x-api-key": credentials["aippt_access_key"],
            "x-token": self._get_api_token(credentials=credentials, user_id=user_id),
        }

        # 获取任务信息
        response = httpx.get(url=str(api_url), headers=headers)

        if response.status_code != 200:
            raise Exception(f"连接AIPPT失败: {response.text}")

        response_data = response.json()
        if response_data.get("code") != 0:
            raise Exception(f"获取任务信息失败: {response_data.get('msg')}")

        # 检查任务是否已生成PPT
        data = response_data.get("data", {})
        status = data.get("status", 0)
        doc_id = data.get("doc_id", "")
        doc_url = data.get("doc_url", "")

        # 如果还没有生成，则请求生成
        if status == 0:
            api_url = self._api_base_url / "ai" / "ppt" / "generate"
            response = httpx.post(
                url=str(api_url),
                headers=headers,
                json={"task_id": task_id, "suit_id": suit_id}
            )

            if response.status_code != 200:
                raise Exception(f"连接AIPPT失败: {response.text}")

            response_data = response.json()
            if response_data.get("code") != 0:
                raise Exception(f"请求生成PPT失败: {response_data.get('msg')}")

            # 等待PPT生成完成
            max_retries = 60
            for i in range(max_retries):
                api_url = self._api_base_url / "ai" / "chat" / "ppt"
                api_url %= {"task_id": task_id}

                response = httpx.get(url=str(api_url), headers=headers)

                if response.status_code != 200:
                    raise Exception(f"连接AIPPT失败: {response.text}")

                response_data = response.json()
                if response_data.get("code") != 0:
                    raise Exception(f"获取任务信息失败: {response_data.get('msg')}")

                data = response_data.get("data", {})
                status = data.get("status", 0)
                doc_id = data.get("doc_id", "")
                doc_url = data.get("doc_url", "")

                if status == 1:
                    break

                time.sleep(2)

            if status != 1:
                raise Exception("PPT生成超时")

        return doc_id, doc_url

    def _get_api_token(self, credentials: Dict[str, str], user_id: str) -> str:
        """获取API令牌"""
        with self._api_token_cache_lock:
            current_time = time.time()

            # 检查缓存是否有效
            if (
                user_id in self._api_token_cache
                and self._api_token_cache[user_id].get("token")
                and self._api_token_cache[user_id].get("expire_time", 0) > current_time
            ):
                return self._api_token_cache[user_id]["token"]

            # 获取新令牌
            timestamp = int(current_time)
            sign = self._calculate_sign(
                access_key=credentials["aippt_access_key"],
                secret_key=credentials["aippt_secret_key"],
                timestamp=timestamp
            )

            headers = {"x-channel": ""}
            response = httpx.post(
                url=str(self._api_base_url / "auth" / "token"),
                headers=headers,
                json={
                    "app_id": credentials["aippt_access_key"],
                    "timestamp": timestamp,
                    "signature": sign,
                },
            )

            if response.status_code != 200:
                raise Exception(f"连接AIPPT失败: {response.text}")

            response_data = response.json()
            if response_data.get("code") != 0:
                raise Exception(f"获取令牌失败: {response_data.get('msg')}")

            token = response_data.get("data", {}).get("token", "")
            expire_time = current_time + 24 * 60 * 60  # 假设令牌有效期为24小时

            self._api_token_cache[user_id] = {
                "token": token,
                "expire_time": expire_time,
            }

            return token

    @staticmethod
    def _calculate_sign(access_key: str, secret_key: str, timestamp: int) -> str:
        """计算签名"""
        message = f"{access_key}{timestamp}"
        signature = hmac.new(
            secret_key.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha1
        ).hexdigest()
        return signature

    def _get_styles(self, credentials: Dict[str, str], user_id: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """获取PPT样式"""
        with self._style_cache_lock:
            current_time = time.time()

            # 检查缓存是否有效
            if (
                user_id in self._style_cache
                and self._style_cache[user_id].get("styles")
                and self._style_cache[user_id].get("colours")
                and self._style_cache[user_id].get("expire_time", 0) > current_time
            ):
                return self._style_cache[user_id]["styles"], self._style_cache[user_id]["colours"]

            # 获取新样式
            headers = {
                "x-channel": "",
                "x-api-key": credentials["aippt_access_key"],
                "x-token": self._get_api_token(credentials=credentials, user_id=user_id),
            }

            response = httpx.get(
                url=str(self._api_base_url / "ai" / "ppt" / "recommend"),
                headers=headers,
            )

            if response.status_code != 200:
                raise Exception(f"连接AIPPT失败: {response.text}")

            response_data = response.json()
            if response_data.get("code") != 0:
                raise Exception(f"获取样式失败: {response_data.get('msg')}")

            data = response_data.get("data", {})
            styles = data.get("styles", [])
            colours = data.get("colours", [])

            self._style_cache[user_id] = {
                "styles": styles,
                "colours": colours,
                "expire_time": current_time + 24 * 60 * 60,  # 假设缓存有效期为24小时
            }

            return styles, colours

    def _get_suit(self, style_id: Union[int, str], colour_id: Union[int, str], user_id: str, credentials: Dict[str, str]) -> int:
        """获取PPT套装ID"""
        styles, colours = self._get_styles(credentials=credentials, user_id=user_id)

        if not style_id:
            if not styles:
                raise Exception("无可用样式")
            style_id = styles[0].get("id", 0)

        if not colour_id:
            if not colours:
                raise Exception("无可用配色")
            colour_id = colours[0].get("id", 0)

        # 查找匹配的套装ID
        style_data = next((s for s in styles if s.get("id") == style_id), None)
        if not style_data:
            raise Exception(f"样式ID {style_id} 不存在")

        suit = next(
            (s for s in style_data.get("suits", []) if s.get("colour_id") == colour_id),
            None,
        )
        if not suit:
            # 如果没有匹配的套装，使用第一个
            suit = style_data.get("suits", [{}])[0]

        return suit.get("id", 0)


@add_attribute("args_schema", AIPPTInput)
def aippt_generate(**kwargs) -> BaseTool:
    """返回AIPPT生成工具"""
    return AIPPTTool()
