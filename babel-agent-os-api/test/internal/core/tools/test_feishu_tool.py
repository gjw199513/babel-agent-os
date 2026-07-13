#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/1 11:30
@Author  : Open Source Contributors
@File    : test_feishu_tool.py
"""
import json
import os
import re

from internal.core.tools.builtin_tools.providers.feishu_base.add_records import add_records

try:
    import pytest
except ImportError:  # pragma: no cover - only needed when pytest runs this file
    pytest = None


def _get_live_config():
    """Read opt-in live Feishu settings without storing credentials in source."""
    config = {
        "app_id": os.getenv("FEISHU_APP_ID"),
        "app_secret": os.getenv("FEISHU_APP_SECRET"),
        "base_url": os.getenv("FEISHU_BASE_URL"),
    }
    missing = [name for name, value in config.items() if not value]
    if missing:
        message = (
            "Live Feishu test skipped; set FEISHU_APP_ID, FEISHU_APP_SECRET, "
            "and FEISHU_BASE_URL to run it."
        )
        if pytest is not None:
            pytest.skip(message)
        raise RuntimeError(message)
    return config


def extract_app_token_from_url(url):
    """从URL中提取多维表格的app_token"""
    match = re.search(r"base/([^?]+)", url)
    return match.group(1) if match else None


def extract_table_id_from_url(url):
    """从URL中提取table_id"""
    match = re.search(r"table=([^&]+)", url)
    return match.group(1) if match else None


def test_add_records_tool():
    config = _get_live_config()
    app_id = config["app_id"]
    app_secret = config["app_secret"]
    base_url = config["base_url"]

    app_token = extract_app_token_from_url(base_url)
    table_id = extract_table_id_from_url(base_url)

    print(f"提取的app_token: {app_token}")
    print(f"提取的table_id: {table_id}")

    records_data = [
        {
            "fields": {
                "姓名": "测试用户3",
                "错题类型": "证明题",
                "错题知识点": "相似三角形的判定与性质",
                "知识点解析": "使用对应角相等和对应边成比例来证明三角形相似",
            }
        }
    ]
    records_str = json.dumps(records_data)

    try:
        add_records_tool = add_records(app_id=app_id, app_secret=app_secret)
        result = add_records_tool.run(
            {
                "app_token": app_token,
                "table_id": table_id,
                "table_name": "",
                "records": records_str,
                "user_id_type": "open_id",
            }
        )

        print("添加记录结果:")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if result.get("success"):
            print("✅ 测试成功：成功使用LangChain工具添加记录到飞书多维表格！")
            records = result.get("records", [])
            if records:
                print(f"新添加的记录ID: {records[0].get('record_id', '')}")
        return result
    except Exception as e:
        print(f"测试失败: {str(e)}")
        raise


if __name__ == "__main__":
    test_add_records_tool()
