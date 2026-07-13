#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/5/6 15:30
@Author  : Open Source Contributors
@File    : test_search_record.py
"""
import os
import sys
import json

# 添加项目根目录到模块搜索路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, "../../../.."))
sys.path.append(project_root)

from internal.core.tools.utils.feish import FeishuAPI


def test_search_record_with_empty_values():
    """测试search_record方法对空值的处理"""
    print("\n====== 测试search_record方法对空值的处理 ======")

    # 模拟LangSmith输入，全部使用空值
    input_data = {
        'app_token': 'https://hwpzh7iqau.feishu.cn/base/W1gFbxsSoaZhxJsnMincHLPBnoc?table=tblvDANYEkSkNdUI&view=vewOLmbCW5',
        'table_id': '',
        'table_name': '',
        'view_id': '',
        'field_names': '',
        'sort': '',
        'filters': '',
        'page_token': '',
        'automatic_fields': '',
        'user_id_type': '',
        'page_size': ''
    }

    # 配置信息（测试使用，实际不会调用API）
    app_id = "fake_app_id"
    app_secret = "fake_app_secret"

    # 创建API实例并设置模拟token
    api = FeishuAPI(app_id, app_secret)
    api._tenant_access_token = "fake_token"  # 模拟已获取token

    # 备份原始方法
    original_send_request = api._send_request

    # 模拟_send_request返回成功响应
    def mock_send_request_success(*args, **kwargs):
        # 返回模拟的成功响应
        return {
            "code": 0,
            "msg": "success",
            "data": {
                "has_more": False,
                "page_token": "",
                "total": 1,
                "items": [
                    {
                        "fields": {
                            "姓名": "测试用户",
                            "错题类型": "应用题"
                        },
                        "record_id": "rec123456"
                    }
                ]
            }
        }

    # 模拟返回错误的函数
    def mock_send_request_error(*args, **kwargs):
        # 检查参数中的user_id_type是否为空或无效
        params = kwargs.get("params", {})
        user_id_type = params.get("user_id_type", "")

        if user_id_type not in ["user_id", "union_id", "open_id"]:
            # 模拟飞书API返回的错误
            error = {
                "code": 99992402,
                "msg": "field validation failed",
                "error": {
                    "log_id": "20250505122002E5177D7EA050F7B4C50F",
                    "troubleshooter": "排查建议查看(Troubleshooting suggestions): https://open.feishu.cn/search",
                    "field_violations": [
                        {
                            "field": "user_id_type",
                            "description": "user_id_type is optional, options: [user_id,union_id,open_id]"
                        }
                    ]
                }
            }
            raise Exception(error)

        # 其他情况返回成功
        return mock_send_request_success(*args, **kwargs)

    try:
        # 1. 测试正常处理空值的情况
        print("测试1: 使用空user_id_type调用search_record方法...")
        api._send_request = mock_send_request_success

        result = api.search_record(
            app_token=input_data['app_token'],
            table_id=input_data['table_id'],
            table_name=input_data['table_name'],
            view_id=input_data['view_id'],
            field_names=input_data['field_names'],
            sort=input_data['sort'],
            filters=input_data['filters'],
            page_token=input_data['page_token'],
            automatic_fields=input_data['automatic_fields'],
            user_id_type=input_data['user_id_type'],
            page_size=input_data['page_size']
        )

        print(f"返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
        print(f"是否包含code字段: {'code' in result}")
        print(f"code值: {result.get('code')}")

        # 2. 测试参数验证功能
        print("\n测试2: 使用错误的user_id_type值...")

        try:
            # 直接使用无效值
            result = api.search_record(
                app_token=input_data['app_token'],
                table_id="fake_table_id",  # 假设从URL中提取到了table_id
                user_id_type="invalid_type"  # 使用无效的user_id_type
            )
            print("❌ 测试失败: 应该抛出异常但没有")
        except ValueError as e:
            print(f"✅ 测试成功: 正确捕获到参数验证错误: {str(e)}")

        # 3. 测试错误处理
        print("\n测试3: 模拟API返回错误...")
        # 使用正确值，但模拟API返回错误
        try:
            # 设置模拟函数返回错误
            api._send_request = mock_send_request_error
            # 使用无效值，触发错误
            api.search_record(
                app_token=input_data['app_token'],
                table_id="fake_table_id",  # 假设从URL中提取到了table_id
                user_id_type="invalid_type_for_api"  # 此值会通过本地验证，但模拟API会返回错误
            )
            print("❌ 测试失败: 应该返回错误但没有")
        except ValueError as e:
            print(f"✅ 测试成功: 正确捕获到错误: {str(e)}")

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


def test_read_records_with_empty_values():
    """测试read_records方法对空值的处理"""
    print("\n====== 测试read_records方法对空值的处理 ======")

    # 模拟LangSmith输入
    input_data = {
        'app_token': 'https://hwpzh7iqau.feishu.cn/base/W1gFbxsSoaZhxJsnMincHLPBnoc?table=tblvDANYEkSkNdUI&view=vewOLmbCW5',
        'table_id': '',
        'table_name': '',
        'record_ids': '',
        'user_id_type': ''
    }

    # 配置信息（测试使用，实际不会调用API）
    app_id = "fake_app_id"
    app_secret = "fake_app_secret"

    # 创建API实例并设置模拟token
    api = FeishuAPI(app_id, app_secret)
    api._tenant_access_token = "fake_token"  # 模拟已获取token

    # The original _send_request method
    original_send_request = api._send_request

    # 模拟_send_request返回成功响应
    def mock_send_request(*args, **kwargs):
        return {
            "code": 0,
            "msg": "success",
            "data": {
                "fields": {
                    "姓名": "测试用户",
                    "错题类型": "应用题"
                },
                "record_id": "rec123456"
            }
        }

    try:
        # 替换为模拟函数
        api._send_request = mock_send_request

        # 测试空record_ids
        print("测试1: 使用空record_ids...")
        result = api.read_records(
            app_token=input_data['app_token'],
            table_id=input_data['table_id'],
            table_name=input_data['table_name'],
            record_ids=input_data['record_ids'],
            user_id_type=input_data['user_id_type']
        )

        print(f"返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
        print(f"是否包含code字段: {'code' in result}")
        print(f"code值: {result.get('code')}")

        # 测试非空record_ids
        print("\n测试2: 使用非空record_ids...")
        result = api.read_records(
            app_token=input_data['app_token'],
            table_id="fake_table_id",  # 假设从URL中提取到了table_id
            record_ids=["rec123", "rec456"],
            user_id_type=''  # 空用户ID类型
        )

        print(f"返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
        print(f"是否包含code字段: {'code' in result}")
        print(f"code值: {result.get('code')}")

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
    test_search_record_with_empty_values()
    test_read_records_with_empty_values()