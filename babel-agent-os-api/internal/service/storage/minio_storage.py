#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/10 15:47
@Author  : Open Source Contributors
@File    : minio_storage.py
"""
import hashlib
import os
import uuid
from dataclasses import dataclass
from datetime import datetime
import io

from injector import inject
from minio import Minio
from werkzeug.datastructures import FileStorage

from internal.entity.upload_file_entity import ALLOWED_IMAGE_EXTENSION, ALLOWED_DOCUMENT_EXTENSION
from internal.exception import FailException
from internal.model import UploadFile, Account
from .base import StorageService
from ..upload_file_service import UploadFileService


@inject
@dataclass
class MinioService(StorageService):
    """MinIO对象存储服务"""
    upload_file_service: UploadFileService

    def upload_file(self, file: FileStorage, only_image: bool, account: Account) -> UploadFile:
        """上传文件到MinIO对象存储，上传后返回文件的信息"""
        # 1.提取文件扩展名并检测是否可以上传
        filename = file.filename or "upload"
        extension = filename.rsplit(".", 1)[-1] if "." in filename else ""
        extension_lower = extension.lower()
        if extension_lower not in (ALLOWED_IMAGE_EXTENSION + ALLOWED_DOCUMENT_EXTENSION):
            raise FailException(f"该.{extension}扩展的文件不允许上传")
        elif only_image and extension_lower not in ALLOWED_IMAGE_EXTENSION:
            raise FailException(f"该.{extension}扩展的文件不支持上传，请上传正确的图片")

        # 2.获取客户端+存储桶名字
        client = self.get_client()
        bucket = self.get_bucket()

        # 3.生成一个随机的名字
        random_filename = str(uuid.uuid4()) + "." + extension
        now = datetime.now()
        upload_filename = f"{now.year}/{now.month:02d}/{now.day:02d}/{random_filename}"

        # 4.流式读取上传的数据
        file_content = file.stream.read()

        # 确保存储桶已存在
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)

        try:
            # 5.将数据上传到MinIO存储桶中
            client.put_object(
                bucket_name=bucket,
                object_name=upload_filename,
                data=io.BytesIO(file_content),
                length=len(file_content),
                content_type=file.mimetype
            )
        except Exception as e:
            raise FailException(f"上传文件失败，请稍后重试: {str(e)}")

        # 6.创建upload_file记录
        return self.upload_file_service.create_upload_file(
            account_id=account.id,
            name=filename,
            key=upload_filename,
            size=len(file_content),
            extension=extension_lower,
            mime_type=file.mimetype,
            hash=hashlib.sha3_256(file_content).hexdigest(),
        )

    def download_file(self, key: str, target_file_path: str):
        """下载MinIO云端的文件到本地的指定路径"""
        client = self.get_client()
        bucket = self.get_bucket()

        # 确保目标目录存在
        os.makedirs(os.path.dirname(target_file_path), exist_ok=True)

        # 从MinIO下载文件
        client.fget_object(bucket, key, target_file_path)

    def put_file(self, key: str, local_file_path: str, content_type: str | None = None) -> str:
        client = self.get_client()
        bucket = self.get_bucket()
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
        client.fput_object(bucket, key, local_file_path, content_type=content_type or "application/octet-stream")
        return self.get_file_url(key)

    def put_bytes(self, key: str, content: bytes, content_type: str | None = None) -> str:
        client = self.get_client()
        bucket = self.get_bucket()
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
        client.put_object(
            bucket_name=bucket,
            object_name=key,
            data=io.BytesIO(content),
            length=len(content),
            content_type=content_type or "application/octet-stream",
        )
        return self.get_file_url(key)

    def delete_file(self, key: str) -> None:
        self.get_client().remove_object(self.get_bucket(), key)

    @classmethod
    def get_file_url(cls, key: str) -> str:
        """根据传递的MinIO云端key获取文件的实际URL地址"""
        minio_domain = os.getenv("MINIO_DOMAIN")

        if not minio_domain:
            endpoint = os.getenv("MINIO_ENDPOINT")
            bucket = os.getenv("MINIO_BUCKET")
            secure = os.getenv("MINIO_SECURE", "true").lower() == "true"
            scheme = "https" if secure else "http"
            minio_domain = f"{scheme}://{endpoint}/{bucket}"

        return f"{minio_domain}/{key}"

    @classmethod
    def get_client(cls) -> Minio:
        """获取MinIO对象存储客户端"""
        endpoint = os.getenv("MINIO_ENDPOINT") or ""
        access_key = os.getenv("MINIO_ACCESS_KEY")
        secret_key = os.getenv("MINIO_SECRET_KEY")
        secure = os.getenv("MINIO_SECURE", "true").lower() == "true"

        return Minio(
            endpoint=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure
        )

    @classmethod
    def get_bucket(cls) -> str:
        """获取存储桶的名字"""
        return os.getenv("MINIO_BUCKET") or ""
