#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/10 15:21
@Author  : Open Source Contributors
@File    : upload_file_handler.py
"""
import io
import logging
import os
import tempfile
from dataclasses import dataclass

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.core.file_extractor.file_extractor import FileExtractor
from internal.schema.upload_file_schema import UploadFileReq, UploadFileResp, UploadImageReq
from internal.service import StorageServiceFactory, UploadFileService
from pkg.response import validate_error_json, success_json, fail_message


logger = logging.getLogger(__name__)


@inject
@dataclass
class UploadFileHandler:
    """上传文件处理器"""
    storage_service_factory: StorageServiceFactory
    upload_file_service: UploadFileService
    file_extractor: FileExtractor

    @login_required
    def upload_file(self):
        """上传文件/文档"""
        # 1.构建请求并校验
        req = UploadFileReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务上传文件并获取记录
        storage_service = self.storage_service_factory.get_storage_service()
        upload_file = storage_service.upload_file(req.file.data, False, current_user)

        # 3.获取文件的实际URL地址
        file_url = storage_service.get_file_url(upload_file.key)

        # 4.构建响应并返回
        resp = UploadFileResp()
        data = resp.dump(upload_file)
        data["file_url"] = file_url
        return success_json(data)

    @login_required
    def upload_image(self):
        """上传图片"""
        # 1.构建请求并校验
        req = UploadImageReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务并上传文件
        storage_service = self.storage_service_factory.get_storage_service()
        upload_file = storage_service.upload_file(req.file.data, True, current_user)

        # 3.获取图片的实际URL地址
        image_url = storage_service.get_file_url(upload_file.key)

        return success_json({"image_url": image_url})

    @login_required
    def check_image_text(self):
        """检测图片是否包含文字"""
        # 1.获取请求参数
        image_key = request.args.get('image_key')

        # 必须提供image_path或image_key其中之一
        if not image_key:
            return fail_message("没有图片信息")

        # 2.如果提供了image_key，先从Minio下载到临时文件
        temp_file = None
        try:
            if image_key:
                # 如果image_key是完整URL，提取其中的key部分
                if image_key.startswith('http'):
                    # 提取路径部分
                    from urllib.parse import urlparse
                    parsed_url = urlparse(image_key)
                    # 去掉域名和bucket部分，保留后面的路径作为key
                    image_key = self.storage_service_factory.get_storage_service().key_from_url(image_key)

                temp_dir = tempfile.mkdtemp()
                file_ext = os.path.splitext(image_key)[1] if '.' in image_key else '.jpg'
                temp_file = os.path.join(temp_dir, f"temp_image{file_ext}")
                self.storage_service_factory.get_storage_service().download_file(image_key, temp_file)
                if not os.path.exists(temp_file):
                    return fail_message(f"未找到指定图片: {image_key}")
                image_path = temp_file
            else: # 如果没有提供 image_key，则认为 image_path 是必须的，并且已经是一个本地路径
                 image_path = request.args.get('image_path')
                 if not image_path or not os.path.exists(image_path):
                     return fail_message("图片路径无效或文件不存在")

            result = self.upload_file_service.check_image_has_text(image_path)
            if not result["success"]:
                return fail_message(f"检测失败: {result.get('error')}")
            return success_json({
                "has_text": bool(result["has_text"]),
                "file_name": result["file_name"]
            })
        except Exception as e:
            return fail_message(f"检测失败: {str(e)}")
        finally:
            if temp_file and os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                    if os.path.exists(os.path.dirname(temp_file)):
                         os.rmdir(os.path.dirname(temp_file))
                except Exception:
                    pass

    @login_required
    def recognize_image_text(self):
        """识别图片中的文字内容（OCR）"""
        image_path_arg = request.args.get('image_path')
        image_key_arg = request.args.get('image_key')

        if not image_path_arg and not image_key_arg:
            return fail_message("必须提供image_path或image_key参数")

        temp_file_path = None
        actual_image_path = image_path_arg

        try:
            if image_key_arg:
                key_to_download = image_key_arg
                if image_key_arg.startswith('http'):
                    from urllib.parse import urlparse
                    parsed_url = urlparse(image_key_arg)
                    key_to_download = self.storage_service_factory.get_storage_service().key_from_url(image_key_arg)

                temp_dir = tempfile.mkdtemp()
                file_ext = os.path.splitext(key_to_download)[1] if '.' in key_to_download else '.jpg'
                temp_file_path = os.path.join(temp_dir, f"temp_ocr_image{file_ext}")
                self.storage_service_factory.get_storage_service().download_file(key_to_download, temp_file_path)

                if not os.path.exists(temp_file_path):
                    return fail_message(f"未找到指定图片: {image_key_arg}")
                actual_image_path = temp_file_path

            if not actual_image_path or not os.path.exists(actual_image_path):
                 return fail_message("图片路径无效或文件不存在")

            check_result = self.upload_file_service.check_image_has_text(actual_image_path)
            if not check_result["success"]:
                return fail_message(f"图片文字检测失败: {check_result.get('error')}")
            if not check_result["has_text"]:
                return fail_message("图片不包含文字内容")

            ocr_result = self.upload_file_service.recognize_image_text(actual_image_path)
            return success_json({
                "text": ocr_result.get("text", ""),
                "file_name": check_result["file_name"]
            })
        except Exception as e:
            logger.error(f"OCR识别失败: {str(e)}", exc_info=True)
            return fail_message(f"OCR识别失败: {str(e)}")
        finally:
            if temp_file_path and os.path.exists(temp_file_path):
                try:
                    os.remove(temp_file_path)
                    if os.path.exists(os.path.dirname(temp_file_path)):
                        os.rmdir(os.path.dirname(temp_file_path))
                except Exception as e:
                    logger.warning(f"清理OCR临时文件失败: {str(e)}")

    @login_required
    def extract_document_text(self):
        """从文档中提取文字内容"""
        file_key = request.args.get('file_key')
        if not file_key:
            return fail_message("必须提供file_key参数")
        try:
            if file_key.startswith('http'):
                from urllib.parse import urlparse
                parsed_url = urlparse(file_key)
                file_key = self.storage_service_factory.get_storage_service().key_from_url(file_key)
            upload_file = self.upload_file_service.get_file_by_key(file_key)
            if not upload_file:
                return fail_message(f"未找到指定文件: {file_key}")
            try:
                document_text = self.file_extractor.load(upload_file, return_text=True, is_unstructured=False)
            except Exception as e:
                logging.warning(f"使用TextLoader提取文档文字失败，尝试使用UnstructuredFileLoader: {str(e)}")
                document_text = self.file_extractor.load(upload_file, return_text=True, is_unstructured=True)
            return success_json({
                "text": document_text,
                "file_name": upload_file.name
            })
        except Exception as e:
            logging.error("文档文字提取失败:", exc_info=True)
            return fail_message(f"文档文字提取失败: {str(e)}")
