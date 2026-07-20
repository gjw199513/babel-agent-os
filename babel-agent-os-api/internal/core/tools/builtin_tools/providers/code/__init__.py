#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 13:00
@Author  : Open Source Contributors
@File    : __init__.py
"""
from internal.core.tools.builtin_tools.providers.code.code import execute_code

# The provider metadata exposes this tool as ``code``.  Export the same
# callable under that public name so the builtin-tool registry does not
# resolve the ``code`` submodule itself when assembling LangChain tools.
code = execute_code

__all__ = ["code", "execute_code"]
