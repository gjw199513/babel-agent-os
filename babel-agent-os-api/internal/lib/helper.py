#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/7/19 17:41
@Author  : opensource@example.invalid
@File    : helper.py
"""
import base64
import importlib
import logging
import random
import requests
import string
from datetime import datetime
from enum import Enum
from hashlib import sha3_256
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from pydantic.networks import AnyUrl


def dynamic_import(module_name: str, symbol_name: str) -> Any:
    """动态导入特定模块下的特定功能"""
    module = importlib.import_module(module_name)
    return getattr(module, symbol_name)


def add_attribute(attr_name: str, attr_value: Any):
    """装饰器函数，为特定的函数添加相应的属性，第一个参数为属性名字，第二个参数为属性值"""

    def decorator(func):
        setattr(func, attr_name, attr_value)
        return func

    return decorator


def generate_text_hash(text: str) -> str:
    """根据传递的文本计算对应的哈希值"""
    # 1.将需要计算哈希值的内容加上None这个字符串，避免传递了空字符串导致计算出错
    text = str(text) + "None"

    # 2.使用sha3_256将数据转换成哈希值后返回
    return sha3_256(text.encode()).hexdigest()


def datetime_to_timestamp(dt: datetime) -> int:
    """将传入的datetime时间转换成时间戳，如果数据不存在则返回0"""
    if dt is None:
        return 0
    return int(dt.timestamp())


def combine_documents(documents: list[Any]) -> str:
    """将对应的文档列表使用换行符进行合并"""
    return "\n\n".join([document.page_content for document in documents])


def remove_fields(data_dict: dict, fields: list[str]) -> None:
    """根据传递的字段名移除字典中指定的字段"""
    for field in fields:
        data_dict.pop(field, None)


def sanitize_string_for_json(value):
    """清理字符串，移除不被 PostgreSQL JSONB 支持的空字符。"""
    if isinstance(value, str):
        return value.replace("\u0000", "")
    return value


def convert_model_to_dict(obj: Any, *args, **kwargs):
    """辅助函数，将Pydantic模型中的UUID/Enum等数据转换成可序列化存储的数据。"""
    # 1.如果是Pydantic的BaseModel类型，递归处理其字段
    if isinstance(obj, BaseModel):
        obj_dict = obj.model_dump(*args, **kwargs)
        # 2.递归处理嵌套字段
        for key, value in obj_dict.items():
            obj_dict[key] = convert_model_to_dict(value, *args, **kwargs)
        return obj_dict

    # 3.如果是 UUID 类型，转换为字符串
    elif isinstance(obj, UUID):
        return str(obj)

    # 4.如果是 Enum 类型，转换为其值
    elif isinstance(obj, Enum):
        return obj.value

    # Pydantic 2 keeps HttpUrl/AnyUrl as a dedicated URL object instead of a
    # plain string. Convert it before persisting or returning a graph so Flask
    # and JSONB can serialize HTTP request node URLs consistently.
    elif isinstance(obj, AnyUrl):
        return str(obj)

    # 5.如果是列表类型，递归处理列表中的每个元素
    elif isinstance(obj, list):
        return [convert_model_to_dict(item, *args, **kwargs) for item in obj]

    # 6.如果是字典类型，递归处理字典中的每个字段
    elif isinstance(obj, dict):
        return {key: convert_model_to_dict(value, *args, **kwargs) for key, value in obj.items()}

    # 7.处理字符串，清除不被PostgreSQL JSONB支持的字符
    elif isinstance(obj, str):
        return sanitize_string_for_json(obj)

    # 8.对其他类型的字段，保持原样
    return obj


def get_value_type(value: Any) -> Any:
    """根据传递的值获取变量的类型，并将str和bool转换成string和boolean"""
    # 1.计算变量的类型并转换成字符串
    value_type = type(value).__name__

    # 2.判断是否为str或者是bool
    if value_type == "str":
        return "string"
    elif value_type == "bool":
        return "boolean"

    return value_type


def generate_random_string(length: int = 16) -> str:
    """根据传递的位数，生成随机字符串"""
    # 1.定义字符集，包含大小写字母和数字
    chars = string.ascii_letters + string.digits

    # 2.使用random.choices生成指定长度的随机字符串
    random_str = ''.join(random.choices(chars, k=length))

    return random_str


def download_image_as_base64(image_url: str) -> str:
    """
    下载图片并转换为 base64 data URI。
    失败时返回原始 URL，避免中断已有多模态/文件处理链路。
    """
    try:
        if image_url.startswith(("http://", "https://")):
            response = requests.get(image_url, timeout=10)
            if response.status_code != 200:
                logging.warning(f"下载图片失败，状态码: {response.status_code}，URL: {image_url}")
                return image_url
            image_data = response.content
        else:
            try:
                with open(image_url, "rb") as f:
                    image_data = f.read()
            except (FileNotFoundError, PermissionError):
                logging.warning(f"本地图片文件不可访问: {image_url}")
                return image_url

        mime_type = "image/jpeg"
        lower_url = image_url.lower()
        if lower_url.endswith(".png"):
            mime_type = "image/png"
        elif lower_url.endswith(".gif"):
            mime_type = "image/gif"
        elif lower_url.endswith(".webp"):
            mime_type = "image/webp"

        image_base64 = base64.b64encode(image_data).decode("utf-8")
        return f"data:{mime_type};base64,{image_base64}"
    except Exception as e:
        logging.error(f"图片转base64失败: {str(e)}，URL: {image_url}")
        return image_url
