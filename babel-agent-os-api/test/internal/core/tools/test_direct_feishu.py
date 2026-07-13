#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/1 10:30
@Author  : Open Source Contributors
@File    : test_direct_feishu.py
"""
import json
import os
import re

import requests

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


def get_tenant_access_token(app_id, app_secret):
    """获取飞书应用的tenant_access_token"""
    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    payload = json.dumps({
        "app_id": app_id,
        "app_secret": app_secret
    })
    headers = {"Content-Type": "application/json"}
    response = requests.post(url, headers=headers, data=payload)
    response_json = response.json()
    print(f"获取token响应: {json.dumps(response_json, ensure_ascii=False)}")

    if response_json.get("code") == 0:
        return response_json.get("tenant_access_token")
    raise Exception(f"获取token失败: {response_json}")


def add_records(access_token, app_token, table_id, records):
    """使用标准飞书API格式新增记录"""
    url = (
        "https://open.feishu.cn/open-apis/bitable/v1/apps/"
        f"{app_token}/tables/{table_id}/records/batch_create"
    )
    payload = json.dumps({"records": records})
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}",
    }

    print(f"请求URL: {url}")
    print(f"请求头: {headers}")
    print(f"请求负载: {payload}")

    response = requests.post(url, headers=headers, data=payload)
    return response.json()


def extract_app_token_from_url(url):
    """从URL中提取多维表格的app_token"""
    match = re.search(r"base/([^?]+)", url)
    return match.group(1) if match else None


def extract_table_id_from_url(url):
    """从URL中提取table_id"""
    match = re.search(r"table=([^&]+)", url)
    return match.group(1) if match else None


def test_direct_add_records():
    config = _get_live_config()
    app_id = config["app_id"]
    app_secret = config["app_secret"]
    base_url = config["base_url"]

    app_token = extract_app_token_from_url(base_url)
    table_id = extract_table_id_from_url(base_url)

    print(f"提取的app_token: {app_token}")
    print(f"提取的table_id: {table_id}")

    records = [
        {
            "fields": {
                "姓名": "测试用户1",
                "错题类型": "应用题",
                "错题知识点": "圆柱表面积计算、单位换算",
                "知识点解析": "圆柱表面积=侧面积+底面积×2，注意统一单位",
            }
        }
    ]

    try:
        access_token = get_tenant_access_token(app_id, app_secret)
        print("已获取tenant_access_token")
        result = add_records(
            access_token=access_token,
            app_token=app_token,
            table_id=table_id,
            records=records,
        )
        print("添加记录结果:")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return result
    except Exception as e:
        print(f"测试失败: {str(e)}")
        raise


if __name__ == "__main__":
    test_direct_add_records()
