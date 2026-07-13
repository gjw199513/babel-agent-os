#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/24 17:30
@Author  : Open Source Contributors
@File    : migrate_cos_to_minio.py

COS到MinIO的文件迁移工具，用于将腾讯云COS中的文件迁移到MinIO中，保持相同的目录结构和文件名
"""
import os
import tempfile
import time
from datetime import datetime
import argparse
import logging
from typing import List, Dict, Optional

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("cos-to-minio-migrator")

# 添加以下路径到sys.path，确保能找到内部模块
import sys
# 获取babel-agent-os-api的绝对路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

# 导入服务
from internal.service.storage import CosService, MinioService
from internal.service.upload_file_service import UploadFileService
from internal.service.storage import StorageServiceFactory, StorageType


# 设置默认环境变量
def setup_env_variables(args):
    """根据命令行参数设置环境变量"""
    # COS 环境变量
    if args.cos_region:
        os.environ["COS_REGION"] = args.cos_region
    if args.cos_secret_id:
        os.environ["COS_SECRET_ID"] = args.cos_secret_id
    if args.cos_secret_key:
        os.environ["COS_SECRET_KEY"] = args.cos_secret_key
    if args.cos_bucket:
        os.environ["COS_BUCKET"] = args.cos_bucket
    if args.cos_scheme:
        os.environ["COS_SCHEME"] = args.cos_scheme

    # MinIO 环境变量
    if args.minio_endpoint:
        os.environ["MINIO_ENDPOINT"] = args.minio_endpoint
    if args.minio_access_key:
        os.environ["MINIO_ACCESS_KEY"] = args.minio_access_key
    if args.minio_secret_key:
        os.environ["MINIO_SECRET_KEY"] = args.minio_secret_key
    if args.minio_bucket:
        os.environ["MINIO_BUCKET"] = args.minio_bucket
    if args.minio_secure is not None:
        os.environ["MINIO_SECURE"] = "true" if args.minio_secure else "false"


class CosToMinioMigrator:
    """COS到MinIO的文件迁移工具类"""

    def __init__(
        self,
        batch_size: int = 100,
        temp_dir: Optional[str] = None,
        dry_run: bool = False
    ):
        """
        初始化迁移工具

        Args:
            batch_size: 每批处理的文件数量
            temp_dir: 临时文件目录，默认使用系统临时目录
            dry_run: 是否为演习模式(不实际执行迁移操作)
        """
        self.batch_size = batch_size
        self.temp_dir = temp_dir
        self.dry_run = dry_run
        self.stats = {
            "total": 0,
            "success": 0,
            "failed": 0,
            "skipped": 0,
            "start_time": None,
            "end_time": None,
            "failures": []
        }

        # 初始化存储服务
        self.cos_service = CosService(None)  # UploadFileService在这里不需要
        self.minio_service = MinioService(None)  # UploadFileService在这里不需要

    def migrate(self, prefix: str = "") -> Dict:
        """
        执行迁移操作

        Args:
            prefix: 要迁移的文件前缀，用于限制迁移范围

        Returns:
            迁移统计信息
        """
        self.stats["start_time"] = datetime.now()

        # 获取COS客户端和存储桶
        cos_client = self.cos_service.get_client()
        cos_bucket = self.cos_service.get_bucket()

        # 获取MinIO客户端和存储桶
        minio_client = self.minio_service.get_client()
        minio_bucket = self.minio_service.get_bucket()

        # 确保MinIO存储桶存在
        if not minio_client.bucket_exists(minio_bucket):
            logger.info(f"创建MinIO存储桶: {minio_bucket}")
            if not self.dry_run:
                minio_client.make_bucket(minio_bucket)

        # 列出COS中的所有对象
        logger.info(f"开始列出COS存储桶{cos_bucket}中的对象...")

        marker = ""
        total_migrated = 0

        while True:
            response = cos_client.list_objects(
                Bucket=cos_bucket,
                Prefix=prefix,
                Marker=marker,
                MaxKeys=self.batch_size
            )

            # 获取当前批次的对象列表
            objects = response.get('Contents', [])
            if not objects:
                break

            logger.info(f"获取到{len(objects)}个对象，开始处理...")
            self.stats["total"] += len(objects)

            # 创建临时目录
            with tempfile.TemporaryDirectory(dir=self.temp_dir) as temp_dir:
                # 处理每个对象
                for obj in objects:
                    key = obj['Key']
                    try:
                        self._migrate_object(cos_client, minio_client, cos_bucket, minio_bucket, key, temp_dir)
                        self.stats["success"] += 1
                    except Exception as e:
                        logger.error(f"迁移对象{key}失败: {str(e)}")
                        self.stats["failed"] += 1
                        self.stats["failures"].append({
                            "key": key,
                            "error": str(e)
                        })

            total_migrated += len(objects)
            logger.info(f"已处理{total_migrated}个对象，成功{self.stats['success']}个，失败{self.stats['failed']}个")

            # 获取下一页的标记
            if response.get('IsTruncated'):
                marker = response.get('NextMarker')
            else:
                break

        self.stats["end_time"] = datetime.now()
        duration = (self.stats["end_time"] - self.stats["start_time"]).total_seconds()
        logger.info(f"迁移完成! 总共处理{total_migrated}个对象，耗时{duration:.2f}秒")
        logger.info(f"成功: {self.stats['success']}，失败: {self.stats['failed']}，跳过: {self.stats['skipped']}")

        return self.stats

    def _migrate_object(self, cos_client, minio_client, cos_bucket, minio_bucket, key, temp_dir):
        """
        迁移单个对象

        Args:
            cos_client: COS客户端
            minio_client: MinIO客户端
            cos_bucket: COS存储桶
            minio_bucket: MinIO存储桶
            key: 对象键
            temp_dir: 临时目录
        """
        # 检查MinIO中是否已存在该对象
        try:
            minio_client.stat_object(minio_bucket, key)
            logger.info(f"对象{key}已存在于MinIO中，跳过")
            self.stats["skipped"] += 1
            return
        except Exception:
            # 对象不存在，继续处理
            pass

        if self.dry_run:
            logger.info(f"[DRY RUN] 将迁移对象: {key}")
            return

        # 创建临时文件路径 - 保留原始路径结构
        temp_file = os.path.join(temp_dir, key)

        # 确保临时文件的目录存在
        os.makedirs(os.path.dirname(temp_file), exist_ok=True)

        # 从COS下载对象
        logger.debug(f"从COS下载对象: {key}")
        cos_client.download_file(cos_bucket, key, temp_file)

        # 上传对象到MinIO
        logger.debug(f"上传对象到MinIO: {key}")

        # 获取对象元数据
        metadata = cos_client.get_object_acl(
            Bucket=cos_bucket,
            Key=key
        )
        # 提取内容类型
        content_type = metadata.get('Content-Type', 'application/octet-stream')

        # 上传到MinIO
        with open(temp_file, 'rb') as f:
            minio_client.put_object(
                bucket_name=minio_bucket,
                object_name=key,
                data=f,
                length=os.path.getsize(temp_file),
                content_type=content_type
            )

        logger.info(f"成功迁移对象: {key}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='COS到MinIO的文件迁移工具')
    parser.add_argument('--prefix', type=str, default="", help='要迁移的文件前缀')
    parser.add_argument('--batch-size', type=int, default=100, help='每批处理的文件数量')
    parser.add_argument('--temp-dir', type=str, default=None, help='临时文件目录')
    parser.add_argument('--dry-run', action='store_true', help='演习模式，不实际执行迁移')
    parser.add_argument('--log-level', type=str, default='INFO',
                        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
                        help='日志级别')

    # COS参数
    parser.add_argument('--cos-region', type=str, help='腾讯云COS的地域')
    parser.add_argument('--cos-secret-id', type=str, help='腾讯云COS的SecretId')
    parser.add_argument('--cos-secret-key', type=str, help='腾讯云COS的SecretKey')
    parser.add_argument('--cos-bucket', type=str, help='腾讯云COS的存储桶名称')
    parser.add_argument('--cos-scheme', type=str, default='https', help='腾讯云COS的协议(http/https)')

    # MinIO参数
    parser.add_argument('--minio-endpoint', type=str, help='MinIO的服务端点')
    parser.add_argument('--minio-access-key', type=str, help='MinIO的访问密钥')
    parser.add_argument('--minio-secret-key', type=str, help='MinIO的秘密密钥')
    parser.add_argument('--minio-bucket', type=str, help='MinIO的存储桶名称')
    parser.add_argument('--minio-secure', action='store_true', help='是否使用HTTPS连接MinIO')
    parser.add_argument('--minio-insecure', action='store_true', help='强制使用HTTP连接MinIO')

    args = parser.parse_args()

    # 处理minio_secure参数
    if args.minio_insecure:
        args.minio_secure = False

    # 设置环境变量
    setup_env_variables(args)

    # 设置日志级别
    logger.setLevel(getattr(logging, args.log_level))

    # 创建迁移器
    migrator = CosToMinioMigrator(
        batch_size=args.batch_size,
        temp_dir=args.temp_dir,
        dry_run=args.dry_run
    )

    # 执行迁移
    start_time = time.time()
    stats = migrator.migrate(prefix=args.prefix)
    end_time = time.time()

    # 打印结果
    print("\n迁移统计:")
    print(f"总对象数: {stats['total']}")
    print(f"成功: {stats['success']}")
    print(f"失败: {stats['failed']}")
    print(f"跳过: {stats['skipped']}")
    print(f"耗时: {end_time - start_time:.2f} 秒")

    if stats['failures']:
        print("\n失败的对象:")
        for failure in stats['failures'][:10]:  # 只显示前10个失败
            print(f"- {failure['key']}: {failure['error']}")

        if len(stats['failures']) > 10:
            print(f"... 还有 {len(stats['failures']) - 10} 个失败未显示")


if __name__ == "__main__":
    main()
