#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:11
@Author  : gjw199513
@File    : nasa_apod.py
"""
from langchain_community.tools import NasaAction
from langchain_core.pydantic_v1 import BaseModel

from internal.lib.helper import add_attribute


class NasaApodInput(BaseModel):
    date: str = "YYYY-MM-DD"


@add_attribute("args_schema", NasaApodInput)
def nasa_apod() -> NasaAction:
    """A tool for getting NASA's Astronomy Picture of the Day."""
    return NasaAction()
