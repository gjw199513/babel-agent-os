#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/5/7 12:30
@Author  : Open Source Contributors
@File    : test_record_not_found.py
"""
import os
import sys
import json

# 添加项目根目录到模块搜索路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, "../../../.."))
sys.path.append(project_root)

from internal.core.tools.utils.feish import FeishuAPI


def test_record_not_found_error():
    """测试处理记录不存在错误的情况"""
    print("\n====== 测试记录不存在错误处理 ======")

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
                "log_id": "20250505122703BBFBADC487CA69881DA0",
                "troubleshooter": "排查建议查看(Troubleshooting suggestions): https://open.feishu.cn/search"
            }
        }
        raise Exception(error)

    try:
        # 替换为模拟函数
        api._send_request = mock_send_request_record_not_found

        # 1. 测试read_records方法
        print("测试1: read_records方法处理记录不存在错误...")
        app_token = "W1gFbxsSoaZhxJsnMincHLPBnoc"
        table_id = "tblvDANYEkSkNdUI"
        non_exist_record_id = "recNonExist123"

        result = api.read_records(
            app_token=app_token,
            table_id=table_id,
            record_ids=[non_exist_record_id]
        )

        print(f"返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
        print(f"是否包含code字段: {'code' in result}")
        print(f"code值: {result.get('code')}")
        print(f"错误信息: {result.get('msg')}")

        # 验证错误信息是否包含记录ID
        if "记录ID不存在" in result.get("msg", "") and non_exist_record_id in result.get("msg", ""):
            print("✅ 测试成功: 错误信息中包含了记录ID")
        else:
            print("❌ 测试失败: 错误信息中没有包含记录ID")

        # 2. 测试search_record方法
        print("\n测试2: search_record方法处理记录不存在错误...")

        result = api.search_record(
            app_token=app_token,
            table_id=table_id
        )

        print(f"返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
        print(f"是否包含code字段: {'code' in result}")
        print(f"code值: {result.get('code')}")
        print(f"错误信息: {result.get('msg')}")

        # 验证错误信息是否更友好
        if "记录ID不存在" in result.get("msg", ""):
            print("✅ 测试成功: 错误信息更加友好")
        else:
            print("❌ 测试失败: 错误信息不够友好")

        # 3. 测试多个记录ID的情况
        print("\n测试3: 处理多个记录ID，部分不存在的情况...")

        # 新的模拟函数，根据记录ID返回不同结果
        def mock_send_request_conditional(*args, **kwargs):
            # 检查URL判断是哪个记录ID
            url = args[0] if args else kwargs.get("url", "")

            if "/recNonExist" in url:
                # 对于不存在的记录ID，返回错误
                error = {
                    "code": 1254043,
                    "msg": "RecordIdNotFound",
                    "error": {"log_id": "20250505122703BBFBADC487CA69881DA0"}
                }
                raise Exception(error)
            else:
                # 对于存在的记录ID，返回成功
                return {
                    "code": 0,
                    "msg": "success",
                    "data": {
                        "fields": {"姓名": "测试用户"},
                        "record_id": "recExist456"
                    }
                }

        # 替换为条件模拟函数
        api._send_request = mock_send_request_conditional

        result = api.read_records(
            app_token=app_token,
            table_id=table_id,
            record_ids=["recExist456", "recNonExist123"]
        )

        print(f"返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

        # 验证是否正确处理了部分成功的情况
        if result.get("code") == 1 and "部分记录获取成功" in result.get("msg", ""):
            print("✅ 测试成功: 正确处理了部分成功的情况")
            if "errors" in result and len(result["errors"]) > 0:
                error = result["errors"][0]
                if "记录ID不存在" in error.get("msg", ""):
                    print("✅ 测试成功: 错误信息中包含了有用的描述")
                else:
                    print("❌ 测试失败: 错误信息不够详细")
        else:
            print("❌ 测试失败: 没有正确处理部分成功的情况")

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
    test_record_not_found_error()