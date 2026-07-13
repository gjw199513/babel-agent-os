#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/5/1 10:09
@Author  : Open Source Contributors
@File    : test.py
"""
import json
import os
from pathlib import Path

from openai import OpenAI

client = OpenAI(
    api_key=os.getenv("MOONSHOT_API_KEY"),
    base_url="https://api.moonshot.cn/v1",
)

# xlnet.pdf 是一个示例文件, 我们支持 pdf, doc 以及图片等格式, 对于图片和 pdf 文件，提供 ocr 相关能力
file_object = client.files.create(
    file=Path(os.getenv("KIMI_OCR_FILE", "sample.pdf")),
    purpose="file-extract")
file_content = client.files.content(file_id=file_object.id)
print(json.load(file_content).get("content"))
client.files.delete(file_id=file_object.id)
