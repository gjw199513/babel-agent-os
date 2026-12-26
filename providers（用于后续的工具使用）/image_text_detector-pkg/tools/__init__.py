#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图片文字检测工具包初始化文件
"""

# 导出工具类
from .image_text_detector import ImageTextDetector
from .has_text import has_text

__all__ = ["ImageTextDetector", "has_text"] 