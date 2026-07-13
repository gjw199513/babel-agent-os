#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : baidu_translate.py
"""
import hashlib
import os
import random

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class BaiduTranslateArgsSchema(BaseModel):
    text: str = Field(description="需要翻译的文本")
    from_lang: str = Field(description="源语言代码，如：zh")
    to_lang: str = Field(description="目标语言代码，如：en")


@add_attribute("args_schema", BaiduTranslateArgsSchema)
def baidu_translate(**kwargs) -> BaseTool:
    """返回百度翻译的LangChain工具"""

    class BaiduTranslateTool(BaseTool):
        name: str = "baidu_translate"
        description: str = "使用百度翻译API进行文本翻译"
        args_schema: type[BaseModel] = BaiduTranslateArgsSchema

        def _run(self, text: str, from_lang: str, to_lang: str) -> str:
            appid = kwargs.get("api_key", os.getenv("BAIDU_TRANSLATE_API_KEY", ""))
            secret_key = kwargs.get("secret_key", os.getenv("BAIDU_TRANSLATE_SECRET_KEY", ""))

            if not appid or not secret_key:
                raise ValueError("请设置百度翻译API的appid和secret_key")

            salt = str(random.randint(32768, 65536))

            # 构建请求参数
            params = {
                "q": text,
                "from": from_lang,
                "to": to_lang,
                "appid": appid,
                "salt": salt
            }

            # 计算签名：sign=md5(appid+q+salt+密钥)
            sign_str = appid + text + salt + secret_key
            sign = hashlib.md5(sign_str.encode()).hexdigest()

            # 添加签名到参数
            params["sign"] = sign

            url = "https://fanyi-api.baidu.com/api/trans/vip/translate"
            response = requests.get(url, params=params)
            result = response.json()

            if "error_code" in result:
                raise Exception(f"翻译失败: {result['error_msg']}")

            return result["trans_result"][0]["dst"]

    return BaiduTranslateTool()
