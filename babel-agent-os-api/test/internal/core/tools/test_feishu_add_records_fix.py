#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/5/1 22:02
@Author  : Open Source Contributors
@File    : test_feishu_add_records_fix.py
"""
import json
import unittest
from unittest.mock import patch, MagicMock

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))))
from internal.core.tools.utils.feish import FeishuAPI


class TestFeishuAddRecordsFix(unittest.TestCase):
    """测试FeishuAPI的add_records方法"""

    def setUp(self):
        """设置测试环境"""
        self.api = FeishuAPI("fake_app_id", "fake_app_secret")
        # 模拟tenant_access_token的获取
        self.api._tenant_access_token = "fake_token"

    @patch("httpx.request")
    def test_add_records_with_string_records(self, mock_request):
        """测试使用字符串形式的records参数"""
        # 模拟请求的返回值
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "code": 0,
            "data": {"records": [{"record_id": "rec1"}]}
        }
        mock_request.return_value = mock_response

        # 用各种格式的记录测试add_records方法

        # 1. 使用正确格式的字符串记录（使用双引号）
        records_json = '[{"fields": {"姓名": "张三", "错题类型": "应用题"}}]'
        result = self.api.add_records(
            app_token="app_token123",
            table_id="table123",
            records=records_json
        )
        self.assertIn("records", result)

        # 2. 使用单引号的字符串记录(应该失败的情况)
        records_with_single_quotes = "[{'fields': {'姓名': '张三', '错题类型': '应用题'}}]"
        try:
            self.api.add_records(
                app_token="app_token123",
                table_id="table123",
                records=records_with_single_quotes
            )
            self.fail("应该抛出异常但没有")
        except ValueError as e:
            self.assertIn("记录格式无效", str(e))

    @patch("httpx.request")
    def test_add_records_with_list_records(self, mock_request):
        """测试使用列表形式的records参数"""
        # 模拟请求的返回值
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "code": 0,
            "data": {"records": [{"record_id": "rec1"}]}
        }
        mock_request.return_value = mock_response

        # 使用列表形式的记录
        records_list = [{"fields": {"姓名": "张三", "错题类型": "应用题"}}]
        result = self.api.add_records(
            app_token="app_token123",
            table_id="table123",
            records=records_list
        )
        self.assertIn("records", result)

    def test_parse_app_token_and_table_id(self):
        """测试从URL解析app_token和table_id"""
        # 模拟从URL中解析app_token和table_id的函数
        url = "https://hwpzh7iqau.feishu.cn/base/W1gFbxsSoaZhxJsnMincHLPBnoc?table=tblvDANYEkSkNdUI&view=vewOLmbCW5"

        # 示例解析逻辑
        parts = url.split("/base/")
        if len(parts) > 1:
            base_part = parts[1].split("?")[0]
            app_token = base_part

            # 从查询参数中提取table_id
            query_part = url.split("?")[1] if "?" in url else ""
            table_id = ""
            for param in query_part.split("&"):
                if param.startswith("table="):
                    table_id = param.replace("table=", "")
                    break

            self.assertEqual(app_token, "W1gFbxsSoaZhxJsnMincHLPBnoc")
            self.assertEqual(table_id, "tblvDANYEkSkNdUI")


if __name__ == "__main__":
    unittest.main()