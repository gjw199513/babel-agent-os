#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/07 12:00
@Author  : Open Source Contributors
@File    : vanna.py
"""
import os
import sys
import logging
from typing import Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute


class VannaArgsSchema(BaseModel):
    prompt: str = Field(description="用于生成SQL的提示词")
    model: str = Field(default="chinook", description="存储数据库训练数据的RAG模型")
    db_type: str = Field(description="数据库类型", default="SQLite")
    url: str = Field(description="数据库URL/Host/DSN")
    db_name: Optional[str] = Field(description="数据库名称", default=None)
    username: Optional[str] = Field(description="数据库用户名", default=None)
    password: Optional[str] = Field(description="数据库密码", default=None)
    port: Optional[int] = Field(description="数据库端口", default=None)
    api_key: Optional[str] = Field(description="Vanna.AI API密钥", default=None)


class VannaTool(BaseTool):
    name: str = "vanna"
    description: str = "一个基于大模型和RAG的Text2SQL工具。"
    args_schema: type[BaseModel] = VannaArgsSchema
    return_direct: bool = True

    def _run(self, prompt: str, model: str, db_type: str, url: str, db_name: Optional[str] = None,
             username: Optional[str] = None, password: Optional[str] = None, port: Optional[int] = None,
             api_key: Optional[str] = None, **kwargs) -> str:
        """运行Vanna.AI工具"""
        try:
            print(f"开始运行Vanna工具，提示词: {prompt}")
            # 优先使用环境变量中的API密钥
            api_key = api_key or os.environ.get("VANNA_API_KEY", "")
            print(f"API密钥存在: {bool(api_key)}")
            if not api_key:
                raise ToolException("Vanna API密钥未提供")

            try:
                # 导入vanna库
                from vanna.remote import VannaDefault
                print("成功导入vanna库")
            except ImportError as e:
                print(f"导入vanna库失败: {e}")
                return f"导入vanna库失败，请确认已安装: pip install vanna。错误详情: {str(e)}"

            # 设置基础URL
            base_url = os.environ.get("VANNA_API_BASE", "https://ask.vanna.ai/rpc")
            print(f"使用基础URL: {base_url}")

            # 创建VannaDefault实例
            try:
                vn = VannaDefault(model=model, api_key=api_key, config={"endpoint": base_url})
                print(f"成功创建VannaDefault实例，使用模型: {model}")
            except Exception as e:
                print(f"创建VannaDefault实例失败: {e}")
                return f"创建VannaDefault实例失败: {str(e)}"

            # 根据数据库类型连接到对应数据库
            print(f"尝试连接数据库类型: {db_type}, URL: {url}")
            try:
                if db_type == "SQLite":
                    vn.connect_to_sqlite(url)
                elif db_type == "Postgres":
                    if not all([db_name, username, port]):
                        raise ToolException("Postgres连接需要提供数据库名、用户名和端口")
                    vn.connect_to_postgres(host=url, dbname=db_name, user=username, password=password, port=port)
                elif db_type == "DuckDB":
                    vn.connect_to_duckdb(url=url)
                elif db_type == "SQLServer":
                    vn.connect_to_mssql(url)
                elif db_type == "MySQL":
                    if not all([db_name, username, port]):
                        raise ToolException("MySQL连接需要提供数据库名、用户名和端口")
                    vn.connect_to_mysql(host=url, dbname=db_name, user=username, password=password, port=port)
                elif db_type == "Oracle":
                    if not username:
                        raise ToolException("Oracle连接需要提供用户名")
                    vn.connect_to_oracle(user=username, password=password, dsn=url)
                elif db_type == "Hive":
                    if not all([db_name, username, port]):
                        raise ToolException("Hive连接需要提供数据库名、用户名和端口")
                    vn.connect_to_hive(host=url, dbname=db_name, user=username, password=password, port=port)
                elif db_type == "ClickHouse":
                    if not all([db_name, username, port]):
                        raise ToolException("ClickHouse连接需要提供数据库名、用户名和端口")
                    vn.connect_to_clickhouse(host=url, dbname=db_name, user=username, password=password, port=port)
                else:
                    raise ToolException(f"不支持的数据库类型: {db_type}")
                print(f"成功连接到数据库")
            except Exception as e:
                print(f"数据库连接失败: {e}")
                return f"连接数据库失败: {str(e)}"

            # 执行查询
            print(f"执行查询提示词: {prompt}")
            try:
                res = vn.ask(prompt, print_results=False, auto_train=True, visualize=False)
                print(f"查询结果类型: {type(res)}, 值: {res}")
            except Exception as e:
                print(f"查询执行失败: {e}")
                return f"执行查询失败: {str(e)}"

            # 构造返回结果
            result = ""
            if res is None:
                result = "查询未返回任何结果。"
            elif isinstance(res, str):
                result = res
            elif isinstance(res, (list, tuple)):
                if len(res) > 0:
                    if res[0] is not None:
                        result += f"{res[0]}\n\n"
                    else:
                        result += "SQL语句执行完毕，但没有返回SQL文本。\n\n"

                    if len(res) > 1 and res[1] is not None:
                        try:
                            result += f"数据结果:\n{res[1].to_markdown()}\n"
                        except Exception as e:
                            print(f"转换结果为markdown格式失败: {e}")
                            result += f"数据结果:\n{str(res[1])}\n"
                else:
                    result = "查询返回了空列表。"
            else:
                result = f"查询返回了未预期的结果类型: {type(res)}\n{str(res)}"

            print(f"最终结果: {result}")
            return result
        except Exception as e:
            error_msg = f"Vanna工具运行失败: {str(e)}"
            print(error_msg)
            raise ToolException(error_msg)


@add_attribute("args_schema", VannaArgsSchema)
def vanna(**kwargs) -> BaseTool:
    """返回Vanna.AI的LangChain工具"""
    return VannaTool()
