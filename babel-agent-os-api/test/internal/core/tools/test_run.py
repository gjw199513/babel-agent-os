#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
临时测试脚本，用于直接测试飞书API功能
"""
import os
import sys
import json

# 添加项目根目录到模块搜索路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, "../../../.."))
sys.path.append(project_root)

from internal.core.tools.utils.feish import FeishuAPI

# 测试单引号格式的记录数据
def test_with_single_quotes():
    print("测试单引号格式的记录数据...")
    # 模拟从langsmith中接收到的数据
    input_data = {
        'app_token': 'https://hwpzh7iqau.feishu.cn/base/W1gFbxsSoaZhxJsnMincHLPBnoc?table=tblvDANYEkSkNdUI&view=vewOLmbCW5',
        'table_id': '',
        'table_name': '',
        'records': "[{'fields': {'姓名': '1', '错题类型': '应用题', '错题知识点': '圆柱表面积计算、单位换算', '知识点解析': '圆柱表面积=侧面积+底面积×2，注意统一单位'}}]",
        'user_id_type': ''
    }

    # 实例化API（使用假凭证，仅用于测试解析功能）
    api = FeishuAPI("fake_app_id", "fake_app_secret")

    try:
        # 测试URL解析
        app_token, table_id = api.parse_base_url(input_data['app_token'])
        print(f"从URL解析出的app_token: {app_token}")
        print(f"从URL解析出的table_id: {table_id}")

        # 测试单引号转换
        try:
            # 测试单引号转换为双引号
            import ast
            records_data = ast.literal_eval(input_data['records'])
            print(f"使用ast模块解析后的记录: {records_data}")
            # 转换为JSON字符串验证格式
            json_str = json.dumps(records_data)
            print(f"格式正确的JSON字符串: {json_str}")

            # 使用replace方法测试
            records_str = input_data['records'].replace("'", '"')
            records_json = json.loads(records_str)
            print(f"使用replace方法解析后的记录: {records_json}")
        except Exception as e:
            print(f"解析记录数据失败: {e}")

        # 如果有真实的凭证，可以尝试实际API调用：
        # (取消注释以下代码并填入真实的凭证)
        """
        real_api = FeishuAPI("your_app_id", "your_app_secret")
        response = real_api.add_records(
            app_token=input_data['app_token'],
            table_id=input_data['table_id'],
            records=input_data['records']
        )
        print(f"API响应: {response}")
        """

        print("测试成功!")
    except Exception as e:
        print(f"测试失败: {e}")


if __name__ == "__main__":
    test_with_single_quotes()