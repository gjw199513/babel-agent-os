#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/1/9 15:06
@Author  : Open Source Contributors
@File    : gtp2_download.py
"""
from transformers import GPT2TokenizerFast

# 显式指定cache目录下载
tokenizer = GPT2TokenizerFast.from_pretrained("gpt2")
