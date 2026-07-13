#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 10:40
@Author  : Open Source Contributors
@File    : __init__.py
"""
from internal.core.tools.builtin_tools.providers.audio.audio import (
    speech_to_text,
    text_to_speech
)

__all__ = ["speech_to_text", "text_to_speech"]