#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:00
@Author  : gjw199513
@File    : deepl_translator.py
"""
import requests
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool, Tool

from internal.lib.helper import add_attribute


class DeepLTranslatorArgsSchema(BaseModel):
    text: str = Field(description="需要翻译的文本内容")
    target_lang: str = Field(description="目标语言代码，如EN, ZH, JA, DE等")
    source_lang: str = Field(description="源语言代码，可选参数，如不提供将自动检测", default=None)


class DeepLTranslatorTool(BaseTool):
    """DeepL翻译工具实现"""
    name = "deepl_translator"
    description = "一个高质量的多语言翻译工具，可以翻译文本到多种目标语言。"
    args_schema = DeepLTranslatorArgsSchema
    
    def __init__(self, api_key=None, **kwargs):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.api_url = "https://api-free.deepl.com/v2/translate"
        
    def _run(self, text: str, target_lang: str, source_lang: str = None) -> str:
        """执行翻译操作"""
        headers = {
            "Authorization": f"DeepL-Auth-Key {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "text": [text],
            "target_lang": target_lang.upper()
        }
        
        if source_lang:
            payload["source_lang"] = source_lang.upper()
            
        try:
            response = requests.post(self.api_url, headers=headers, json=payload)
            response.raise_for_status()
            result = response.json()
            return result["translations"][0]["text"]
        except requests.RequestException as e:
            return f"翻译请求失败: {str(e)}"
        except (KeyError, IndexError) as e:
            return f"解析翻译结果失败: {str(e)}"


@add_attribute("args_schema", DeepLTranslatorArgsSchema)
def deepl_translator(**kwargs) -> BaseTool:
    """返回DeepL翻译工具"""
    return DeepLTranslatorTool(args_schema=DeepLTranslatorArgsSchema, **kwargs) 