#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : __init__.py
"""

from .create_document import create_document
from .delete_document import delete_document
from .describe_document_content import describe_document_content
from .describe_documents import describe_documents
from .describe_book_index_page import describe_book_index_page
from .describe_book_table_of_contents import describe_book_table_of_contents
from .update_document import update_document
from .update_book_table_of_contents import update_book_table_of_contents

__all__ = [
    "create_document",
    "delete_document",
    "describe_document_content",
    "describe_documents",
    "describe_book_index_page",
    "describe_book_table_of_contents",
    "update_document",
    "update_book_table_of_contents",
]