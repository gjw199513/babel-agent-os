#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:10
@Author  : gjw199513
@File    : __init__.py
"""
from .twitter_trending import twitter_trending
from .weibo_trending import weibo_trending

__all__ = ["twitter_trending", "weibo_trending"] 