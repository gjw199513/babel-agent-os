#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/14 15:59
@Author  : Open Source Contributors
@File    : crawl_job.py
"""
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class CrawlJobInput(BaseModel):
    """爬取任务工具的输入参数"""
    job_id: str = Field(description="爬取任务ID")


@add_attribute("args_schema", CrawlJobInput)
def crawl_job(*args, **kwargs):
    """爬取任务函数"""
    return BaseTool(
        name="crawl_job",
        description="爬取任务工具",
        func=lambda **kw: {"message": "爬取任务功能尚未实现"},
        args_schema=CrawlJobInput
    )
