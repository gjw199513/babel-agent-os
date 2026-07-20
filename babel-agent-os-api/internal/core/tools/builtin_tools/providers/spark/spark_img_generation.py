#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2023-07-24 10:02:38
# @Author  : AI
# @File    : spark_img_generation.py

import base64
import hashlib
import hmac
import json
import os
from datetime import datetime
from time import mktime
from typing import Any, Dict, Type
from urllib.parse import urlencode
from wsgiref.handlers import format_date_time

import requests
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from internal.lib.helper import add_attribute


class AssembleHeaderError(Exception):
    def __init__(self, msg):
        self.message = msg


class Url:
    def __init__(self, host, path, schema):
        self.host = host
        self.path = path
        self.schema = schema


# calculate sha256 and encode to base64
def sha256base64(data):
    sha256 = hashlib.sha256()
    sha256.update(data)
    digest = base64.b64encode(sha256.digest()).decode(encoding="utf-8")
    return digest


def parse_url(request_url):
    stidx = request_url.index("://")
    host = request_url[stidx + 3:]
    schema = request_url[: stidx + 3]
    edidx = host.index("/")
    if edidx <= 0:
        raise AssembleHeaderError("invalid request url:" + request_url)
    path = host[edidx:]
    host = host[:edidx]
    u = Url(host, path, schema)
    return u


def assemble_ws_auth_url(request_url, method="GET", api_key="", api_secret=""):
    u = parse_url(request_url)
    host = u.host
    path = u.path
    now = datetime.now()
    date = format_date_time(mktime(now.timetuple()))
    signature_origin = "host: {}\ndate: {}\n{} {} HTTP/1.1".format(host, date, method, path)
    signature_sha = hmac.new(
        api_secret.encode("utf-8"),
        signature_origin.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()
    signature_sha = base64.b64encode(signature_sha).decode(encoding="utf-8")
    authorization_origin = (
        f'api_key="{api_key}", algorithm="hmac-sha256", headers="host date request-line", signature="{signature_sha}"'
    )

    authorization = base64.b64encode(authorization_origin.encode("utf-8")).decode(encoding="utf-8")
    values = {"host": host, "date": date, "authorization": authorization}

    return request_url + "?" + urlencode(values)


def get_body(appid, text):
    body = {
        "header": {"app_id": appid, "uid": "123456789"},
        "parameter": {"chat": {"domain": "general", "temperature": 0.5, "max_tokens": 4096}},
        "payload": {"message": {"text": [{"role": "user", "content": text}]}},
    }
    return body


def spark_response(text, appid, apikey, apisecret):
    host = "http://spark-api.cn-huabei-1.xf-yun.com/v2.1/tti"

    try:
        url = assemble_ws_auth_url(host, method="POST", api_key=apikey, api_secret=apisecret)
        content = get_body(appid, text)

        response = requests.post(
            url,
            json=content,
            headers={"content-type": "application/json"},
            timeout=30
        )

        # 检查HTTP响应状态
        if response.status_code != 200:
            return json.dumps({
                "message": f"HTTP错误: {response.status_code}, {response.text}"
            })

        return response.text
    except Exception as e:
        return json.dumps({
            "message": f"请求错误: {str(e)}"
        })


class SparkImgGeneratorArgsSchema(BaseModel):
    prompt: str = Field(description="图像生成提示词，用于描述要生成的图像内容，例如：'一只可爱的小猫在草地上玩耍'")


class SparkImgGeneratorTool(BaseTool):
    """星火平台图像生成工具"""
    name: str = "spark_img_generation"
    description: str = "讯飞星火平台提供的AI图像生成工具，可根据文字描述生成相应的图像"
    args_schema: Type[BaseModel] = SparkImgGeneratorArgsSchema

    # 类属性
    appid: str = ""
    api_key: str = ""
    api_secret: str = ""

    def _run(self, *args: Any, **kwargs: Any) -> Dict:
        """运行星火图像生成工具"""
        try:
            # 获取prompt参数
            prompt = kwargs.get("prompt", "")

            # 检查凭证是否存在
            if not self.appid or not self.api_key or not self.api_secret:
                return {"error": "请提供讯飞星火API的APPID、API_KEY和API_SECRET"}

            # 调用星火API生成图像
            response = spark_response(
                text=prompt,
                appid=self.appid,
                apikey=self.api_key,
                apisecret=self.api_secret,
            )

            try:
                data = json.loads(response)

                # 检查是否包含错误消息
                if isinstance(data, dict) and "message" in data:
                    return {"error": f"API错误: {data['message']}"}

                # 检查header字段是否存在
                if "header" not in data:
                    return {"error": f"API返回格式错误，缺少header字段: {response[:200]}..."}

                code = data["header"].get("code")
                if code is None:
                    return {"error": f"API返回格式错误，header中缺少code字段: {response[:200]}..."}

                if code != 0:
                    return {"error": f"API错误: {code}, {data}"}

                if "payload" not in data:
                    return {"error": f"API返回格式错误，缺少payload字段: {response[:200]}..."}

                if "choices" not in data["payload"]:
                    return {"error": f"API返回格式错误，缺少choices字段: {response[:200]}..."}

                if "text" not in data["payload"]["choices"]:
                    return {"error": f"API返回格式错误，缺少text字段: {response[:200]}..."}

                text = data["payload"]["choices"]["text"]

                if not text or len(text) == 0:
                    return {"error": f"API返回格式错误，text为空: {response[:200]}..."}

                image_content = text[0]

                if "content" not in image_content:
                    return {"error": f"API返回格式错误，缺少content字段: {response[:200]}..."}

                image_base = image_content["content"]
                return {
                    "success": True,
                    "image": image_base,
                    "message": "图像已成功生成"
                }
            except json.JSONDecodeError:
                return {"error": f"JSON解析错误，响应不是有效的JSON: {response[:200]}..."}
            except Exception as e:
                return {"error": f"解析API响应时出错: {str(e)}, 响应: {response[:200]}..."}
        except Exception as e:
            return {"error": f"生成图像时出错: {str(e)}"}

    async def _arun(self, *args: Any, **kwargs: Any) -> Dict:
        """异步运行"""
        return self._run(*args, **kwargs)


@add_attribute("args_schema", SparkImgGeneratorArgsSchema)
def spark_img_generation(**kwargs) -> BaseTool:
    """创建讯飞星火图像生成工具实例"""
    # 创建工具实例
    tool = SparkImgGeneratorTool()

    # 获取凭证，优先从kwargs中获取，然后是环境变量
    appid = kwargs.get("appid", "") or os.environ.get("SPARK_APPID", "")
    api_key = kwargs.get("api_key", "") or os.environ.get("SPARK_API_KEY", "")
    api_secret = kwargs.get("api_secret", "") or os.environ.get("SPARK_API_SECRET", "")

    # 兼容大写参数名
    if not appid and "APPID" in kwargs:
        appid = kwargs.get("APPID", "")
    if not api_key and "APIKey" in kwargs:
        api_key = kwargs.get("APIKey", "")
    if not api_secret and "APISecret" in kwargs:
        api_secret = kwargs.get("APISecret", "")

    # 设置凭证
    tool.appid = appid
    tool.api_key = api_key
    tool.api_secret = api_secret

    # 确保工具具有正确的args_schema类属性
    tool.args_schema = SparkImgGeneratorArgsSchema

    return tool
