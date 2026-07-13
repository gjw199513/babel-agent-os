#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/5/2 10:30
@Author  : Open Source Contributors
@File    : test_langsmith_add_records.py
"""
import os
import sys
import json

# 添加项目根目录到模块搜索路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, "../../../.."))
sys.path.append(project_root)

from internal.core.tools.utils.feish import FeishuAPI
from internal.core.tools.builtin_tools.providers.feishu_base.add_records import add_records


def test_langsmith_issue():
    """
    这个测试模拟了LangSmith中遇到的问题场景，使用与LangSmith相同的输入格式
    """
    print("\n====== 测试LangSmith问题场景 ======")

    # 模拟LangSmith输入，使用带有单引号的记录字符串
    langsmith_input = {
        'app_token': 'https://hwpzh7iqau.feishu.cn/base/W1gFbxsSoaZhxJsnMincHLPBnoc?table=tblvDANYEkSkNdUI&view=vewOLmbCW5',
        'table_id': '',
        'table_name': '',
        'records': "[{'fields': {'姓名': '1', '错题类型': '应用题', '错题知识点': '圆柱表面积计算、单位换算', '知识点解析': '圆柱表面积=侧面积+底面积×2，注意统一单位'}}]",
        'user_id_type': ''
    }

    # 测试工具返回值格式
    try:
        # 配置信息（测试使用，实际不会调用API）
        app_id = "fake_app_id"
        app_secret = "fake_app_secret"

        # 1. 直接使用FeishuAPI类测试
        api = FeishuAPI(app_id, app_secret)
        api._tenant_access_token = "fake_token"  # 模拟已获取token

        # 模拟_send_request返回的响应
        original_send_request = api._send_request

        def mock_send_request(*args, **kwargs):
            return {
                "code": 0,
                "msg": "success",
                "data": {
                    "records": [
                        {"record_id": "rec123456"}
                    ]
                }
            }

        # 替换为模拟函数
        api._send_request = mock_send_request

        # 测试API调用
        print("测试FeishuAPI.add_records方法...")
        result = api.add_records(
            app_token=langsmith_input['app_token'],
            table_id=langsmith_input['table_id'],
            table_name=langsmith_input['table_name'],
            records=langsmith_input['records'],
            user_id_type=langsmith_input['user_id_type']
        )

        print(f"API返回结果: {result}")
        print(f"是否包含code字段: {'code' in result}")
        print(f"code值: {result.get('code')}")

        # 2. 测试工具函数
        print("\n测试add_records工具函数...")

        # 备份原始方法
        original_add_records = FeishuAPI.add_records

        # 猴子补丁替换FeishuAPI.add_records方法
        def mock_add_records(self, *args, **kwargs):
            return {
                "code": 0,
                "msg": "success",
                "data": {
                    "records": [
                        {"record_id": "rec123456"}
                    ]
                }
            }

        # 应用猴子补丁
        FeishuAPI.add_records = mock_add_records

        # 创建工具并调用
        add_records_tool = add_records(app_id=app_id, app_secret=app_secret)
        tool_result = add_records_tool.invoke(langsmith_input)

        print(f"工具返回结果: {json.dumps(tool_result, ensure_ascii=False)}")
        print(f"是否成功: {tool_result.get('success', False)}")

        # 恢复原始方法
        FeishuAPI.add_records = original_add_records
        api._send_request = original_send_request

        print("\n✅ 测试完成")
        return tool_result

    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return {"error": str(e)}


if __name__ == "__main__":
    test_langsmith_issue()