#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Deprecated import aliases for the unified protocol tool registry."""

from .tool import Tool, ToolProvider

McpTool = Tool
McpToolProvider = ToolProvider

__all__ = ["McpTool", "McpToolProvider"]
