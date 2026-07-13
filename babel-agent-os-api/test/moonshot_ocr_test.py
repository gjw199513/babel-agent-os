#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/7/1 10:30
@Author  : Open Source Contributors
@File    : moonshot_ocr_test.py
"""
import os
import sys
import json
import logging
from pathlib import Path

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("moonshot-ocr-test")

# 获取项目根目录并添加到sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from internal.core.tools.builtin_tools.providers.moonshot_ocr.moonshot_ocr import moonshot_ocr, MoonshotOCRTool

def diagnose_environment():
    """诊断环境配置，确保环境变量设置正确"""
    print("\n====== 环境诊断 ======")

    # 检查API密钥
    api_key = os.getenv("MOONSHOT_API_KEY")
    if api_key:
        print(f"✅ MOONSHOT_API_KEY: 已设置 (长度: {len(api_key)})")
    else:
        print("❌ MOONSHOT_API_KEY: 未设置")

    # 检查MinIO配置
    minio_vars = [
        "MINIO_ENDPOINT",
        "MINIO_ACCESS_KEY",
        "MINIO_SECRET_KEY",
        "MINIO_SECURE",
        "MINIO_BUCKET"
    ]

    for var in minio_vars:
        value = os.getenv(var)
        if value:
            # 对于密钥，只显示前后几位字符
            if "KEY" in var and len(value) > 8:
                masked_value = value[:4] + "*" * (len(value) - 8) + value[-4:]
                print(f"✅ {var}: {masked_value}")
            else:
                print(f"✅ {var}: {value}")
        else:
            print(f"❌ {var}: 未设置")

    # 检查MinIO连接
    try:
        from internal.service.storage import MinioService
        minio_service = MinioService(None)
        client = minio_service.get_client()
        bucket = minio_service.get_bucket()

        if client.bucket_exists(bucket):
            print(f"✅ MinIO连接测试: 成功连接到存储桶 {bucket}")
        else:
            print(f"⚠️ MinIO连接测试: 存储桶 {bucket} 不存在")
    except Exception as e:
        print(f"❌ MinIO连接测试: 失败 - {str(e)}")

    print("=====================\n")

def test_with_file_key():
    """使用文件key测试OCR功能"""
    # 设置环境变量
    os.environ.setdefault("MOONSHOT_API_KEY", "")

    # 测试参数
    file_key = input("请输入要测试的文件key (例如 2025/05/01/example.jpg): ")

    # 创建工具并调用
    tool = moonshot_ocr()
    logger.info(f"开始处理文件: {file_key}")

    # 调用OCR工具
    result = tool.invoke({"file_key": file_key})

    # 打印识别结果
    logger.info("OCR识别完成")
    print(f"\nOCR识别结果:\n{result}\n")

    return result

def test_with_file_object():
    """使用文件对象测试OCR功能"""
    # 设置环境变量
    os.environ.setdefault("MOONSHOT_API_KEY", "")

    # 创建一个模拟的工作流文件对象
    print("\n请选择文件对象的格式:")
    print("1. 标准文件对象 (id, key, name等字段)")
    print("2. 仅包含key的简单对象")
    print("3. 字符串格式的JSON对象")
    print("4. 自定义文件对象 (输入JSON格式)")

    choice = input("选择 (1/2/3/4): ")

    if choice == "1":
        # 标准文件对象格式
        file_key = input("请输入文件key: ")
        file_object = {
            "id": "00000000-0000-0000-0000-000000000001",
            "key": file_key,
            "name": "test_image.jpg",
            "mime_type": "image/jpeg",
            "extension": "jpeg",
            "size": 2018040,
            "created_at": 1746084395,
            "account_id": "00000000-0000-0000-0000-000000000000"
        }
    elif choice == "2":
        # 简单对象
        file_key = input("请输入文件key: ")
        file_object = {"key": file_key}
    elif choice == "3":
        # 字符串格式的JSON
        file_key = input("请输入文件key: ")
        file_object_dict = {"key": file_key}
        file_object = json.dumps(file_object_dict)
    elif choice == "4":
        # 自定义对象
        file_object_str = input("请输入文件对象JSON字符串: ")
        file_object = file_object_str
    else:
        print("无效的选择")
        return None

    print(f"\n测试文件对象: {file_object}")

    # 创建工具并调用
    tool = moonshot_ocr()
    logger.info(f"开始处理文件对象: {file_object}")

    # 调用OCR工具
    result = tool.invoke({"file_key": file_object})

    # 打印识别结果
    logger.info("OCR识别完成")
    print(f"\nOCR识别结果:\n{result}\n")

    return result

def test_with_local_file():
    """使用本地文件测试OCR功能 - 需要先设置好环境变量"""
    from internal.service.storage import MinioService

    # 设置环境变量
    os.environ.setdefault("MOONSHOT_API_KEY", "")

    # 获取本地文件路径
    local_file_path = input("请输入本地文件路径: ")
    file_path = Path(local_file_path)

    if not file_path.exists():
        print(f"错误: 文件不存在: {local_file_path}")
        return

    # 上传到Minio
    year, month, day = "2024", "07", "01"
    key = f"{year}/{month}/{day}/{file_path.name}"
    print(f"正在上传文件到MinIO，key: {key}")

    try:
        # 确保MinIO环境变量已配置
        minio_service = MinioService(None)
        bucket = minio_service.get_bucket()
        client = minio_service.get_client()

        # 确保存储桶存在
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)

        # 上传文件
        client.fput_object(bucket, key, local_file_path)
        print(f"文件上传成功: {key}")

        # 创建工具并调用
        tool = moonshot_ocr()
        print(f"开始处理文件: {key}")

        # 调用OCR工具
        result = tool.invoke({"file_key": key})

        # 打印识别结果
        print(f"\nOCR识别结果:\n{result}\n")

        return result
    except Exception as e:
        print(f"测试过程中出现错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return str(e)

def test_workflow_format():
    """测试工作流格式的参数传递"""
    # 设置环境变量
    os.environ.setdefault("MOONSHOT_API_KEY", "")

    file_key = input("请输入要测试的文件key (例如 2025/05/01/example.jpg): ")

    # 创建类似工作流会传递的数据结构
    workflow_file_object = {
        'account_id': '00000000-0000-0000-0000-000000000000',
        'created_at': 1746084395,
        'extension': 'jpeg',
        'id': '00000000-0000-0000-0000-000000000001',
        'key': file_key,
        'mime_type': 'image/jpeg',
        'name': '7bcbdf17beb548ebaf2e9c50f4b600a7.jpg~tplv-mdko3gqilj-image.jpeg',
        'size': 2018040
    }

    # 打印要使用的对象
    print(f"\n使用的工作流文件对象:\n{json.dumps(workflow_file_object, indent=2)}")

    # 创建工具对象
    tool = moonshot_ocr()

    # 1. 测试直接传递字典对象
    print("\n测试 1: 直接传递字典对象")
    result1 = tool.invoke({"file_key": workflow_file_object})
    print(f"结果: {'成功' if not result1.startswith('文本提取失败') else '失败'}")

    # 2. 测试传递JSON字符串
    print("\n测试 2: 传递JSON字符串")
    result2 = tool.invoke({"file_key": json.dumps(workflow_file_object)})
    print(f"结果: {'成功' if not result2.startswith('文本提取失败') else '失败'}")

    # 3. 测试只传递key
    print("\n测试 3: 只传递文件key")
    result3 = tool.invoke({"file_key": file_key})
    print(f"结果: {'成功' if not result3.startswith('文本提取失败') else '失败'}")

    # 返回详细结果
    return {
        "dict_object": result1,
        "json_string": result2,
        "key_only": result3
    }

if __name__ == "__main__":
    print("月之暗面OCR测试工具")

    # 先诊断环境
    diagnose_environment()

    print("请选择测试方法:")
    print("1. 使用文件key测试")
    print("2. 使用文件对象JSON测试")
    print("3. 使用本地文件测试（需要正确设置MinIO环境变量）")
    print("4. 测试工作流格式参数传递")
    print("5. 仅进行环境诊断")

    choice = input("\n请选择测试方法 (1/2/3/4/5): ")

    if choice == "1":
        test_with_file_key()
    elif choice == "2":
        test_with_file_object()
    elif choice == "3":
        test_with_local_file()
    elif choice == "4":
        test_workflow_format()
    elif choice == "5":
        # 已经运行过诊断
        pass
    else:
        print("无效的选择")
