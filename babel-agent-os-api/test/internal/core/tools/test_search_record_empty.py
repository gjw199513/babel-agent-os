#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/5/7 15:30
@Author  : Open Source Contributors
@File    : test_search_record_empty.py
"""
import os
import sys
import json

# 添加项目根目录到模块搜索路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, "../../../.."))
sys.path.append(project_root)

from internal.core.tools.utils.feish import FeishuAPI
from internal.core.tools.builtin_tools.providers.feishu_base.search_records import search_records


def test_search_record_empty():
    """测试处理查询记录返回空数据的情况"""
    print("\n====== 测试查询记录返回空数据 ======")

    # 配置信息（测试使用，实际不会调用API）
    app_id = "fake_app_id"
    app_secret = "fake_app_secret"

    # 创建API实例并设置模拟token
    api = FeishuAPI(app_id, app_secret)
    api._tenant_access_token = "fake_token"  # 模拟已获取token

    # 备份原始方法
    original_send_request = api._send_request

    # 模拟返回RecordNotFound错误的函数
    def mock_send_request_record_not_found(*args, **kwargs):
        # 模拟飞书API返回的RecordIdNotFound错误
        error = {
            "code": 1254043,
            "msg": "RecordIdNotFound",
            "error": {
                "log_id": "20250505123555A0683D7CC4DA79719539",
                "troubleshooter": "排查建议查看(Troubleshooting suggestions): https://open.feishu.cn/search"
            }
        }
        raise Exception(error)

    try:
        # 替换为模拟函数
        api._send_request = mock_send_request_record_not_found

        # 1. 测试API层处理
        print("测试1: API层处理RecordIdNotFound错误...")
        app_token = "W1gFbxsSoaZhxJsnMincHLPBnoc"
        table_id = "tblvDANYEkSkNdUI"

        # 执行查询
        result = api.search_record(
            app_token=app_token,
            table_id=table_id
        )

        print(f"API返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

        # 验证是否返回了友好的错误信息和空数据数组
        if result.get("msg") == "未找到符合条件的记录" and "data" in result and "items" in result["data"]:
            print("✅ 测试API层成功: 返回了友好的错误信息和空数据数组")
        else:
            print("❌ 测试API层失败: 没有返回友好的错误信息或空数据数组")

        # 2. 测试工具层处理
        print("\n测试2: 工具层处理RecordIdNotFound错误...")

        # 创建工具实例
        search_tool = search_records(app_id=app_id, app_secret=app_secret)

        # 模拟API调用
        # 为了模拟工具调用，我们需要从原始的FeishuAPI修改为我们的模拟版本
        from unittest.mock import patch

        # 使用模拟块修改FeishuAPI.search_record方法
        with patch("internal.core.tools.utils.feish.FeishuAPI.search_record") as mock_search:
            # 设置模拟返回值，模拟我们在API层处理后的结果
            mock_search.return_value = {
                "code": 1254043,
                "msg": "未找到符合条件的记录",
                "error": {"log_id": "20250505123555A0683D7CC4DA79719539"},
                "data": {"items": []}
            }

            # 执行工具调用
            tool_result = search_tool.run({
                "app_token": app_token,
                "table_id": table_id
            })

            print(f"工具返回结果: {json.dumps(tool_result, ensure_ascii=False, indent=2)}")

            # 验证工具层是否正确处理了错误
            if tool_result.get("success") is True and "未找到符合条件的记录" in tool_result.get("message", ""):
                print("✅ 测试工具层成功: 正确处理了错误，返回了success=True和友好消息")
            else:
                print("❌ 测试工具层失败: 没有正确处理错误")

        # 恢复原始方法
        api._send_request = original_send_request

        print("\n测试完成!")
        return True

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        # 恢复原始方法
        api._send_request = original_send_request
        return False


if __name__ == "__main__":
    test_search_record_empty()