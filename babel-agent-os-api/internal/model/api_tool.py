#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Deprecated import aliases for the unified protocol tool registry."""

from .tool import Tool, ToolProvider

ApiTool = Tool
ApiToolProvider = ToolProvider

__all__ = ["ApiTool", "ApiToolProvider"]
