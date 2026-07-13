#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/15 09:09
@Author  : Open Source Contributors
@File    : file_extractor.py
"""
import os.path
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Union

import requests
from injector import inject
from langchain_community.document_loaders import (
    UnstructuredExcelLoader,
    UnstructuredPDFLoader,
    UnstructuredHTMLLoader,
    UnstructuredCSVLoader,
    UnstructuredPowerPointLoader,
    UnstructuredXMLLoader,
    UnstructuredFileLoader,
    TextLoader,
    UnstructuredWordDocumentLoader,
)
from langchain_core.documents import Document as LCDocument

from internal.model import UploadFile
from internal.service.storage import StorageServiceFactory


@inject
@dataclass
class FileExtractor:
    """文件提取提，用于将远程文件、upload_file记录加载成LangChain对应的文档或字符串"""
    storage_service_factory: StorageServiceFactory

    def load(
            self,
            upload_file: UploadFile,
            return_text: bool = False,
            is_unstructured: bool = False,
    ) -> Union[list[LCDocument], str]:
        """
        加载传入的upload_file记录，返回LangChain文档列表或者字符串

        Args:
            upload_file: 文件记录
            return_text: 是否返回文本而不是文档列表
            is_unstructured: 是否使用UnstructuredFileLoader
            storage_type: 存储类型，默认为None则使用COS

        Returns:
            LangChain文档列表或文本内容
        """
        # 1.创建一个临时的文件夹
        with tempfile.TemporaryDirectory() as temp_dir:
            # 2.构建一个临时文件路径
            file_path = os.path.join(temp_dir, os.path.basename(upload_file.key))

            # 3.通过存储服务工厂获取对应的存储服务
            storage_service = self.storage_service_factory.get_storage_service()

            # 4.将对象存储中的文件下载到本地
            storage_service.download_file(upload_file.key, file_path)

            # 5.从指定的路径中去加载文件
            return self.load_from_file(file_path, return_text, is_unstructured)

    @classmethod
    def load_from_url(cls, url: str, return_text: bool = False) -> Union[list[LCDocument], str]:
        """从传入的URL中去加载数据，返回LangChain文档列表或者字符串"""
        # 1.下载远程URL的文件到本地
        response = requests.get(url)

        # 2.将文件下载到本地的临时文件夹
        with tempfile.TemporaryDirectory() as temp_dir:
            # 3.获取文件的扩展名，并构建临时存储路径，将远程文件存储到本地
            file_path = os.path.join(temp_dir, os.path.basename(url))
            with open(file_path, "wb") as file:
                file.write(response.content)

            return cls.load_from_file(file_path, return_text)

    @classmethod
    def load_from_file(
            cls,
            file_path: str,
            return_text: bool = False,
            is_unstructured: bool = True,
    ) -> Union[list[LCDocument], str]:
        """从本地文件中加载数据，返回LangChain文档列表或者字符串"""
        # 1.获取文件的扩展名
        # 用于合并文档的分隔符
        delimiter = "\n\n"
        file_extension = Path(file_path).suffix.lower()

        # 2.根据不同的文件扩展名去加载不同的加载器
        if file_extension in [".xlsx", ".xls"]:
            loader = UnstructuredExcelLoader(file_path)
        elif file_extension == ".pdf":
            loader = UnstructuredPDFLoader(file_path)
        elif file_extension in [".txt", ".md", ".markdown"]:
            loader = TextLoader(file_path, encoding=None, autodetect_encoding=True)
        elif file_extension in [".htm", ".html"]:
            loader = UnstructuredHTMLLoader(file_path)
        elif file_extension == ".csv":
            loader = UnstructuredCSVLoader(file_path)
        elif file_extension in [".ppt", ".pptx"]:
            loader = UnstructuredPowerPointLoader(file_path)
        elif file_extension == ".xml":
            loader = UnstructuredXMLLoader(file_path)
        elif file_extension in [".doc", ".docx"]:
            # 专门为Word文档使用UnstructuredWordDocumentLoader
            loader = UnstructuredWordDocumentLoader(file_path)
        else:
            # 对于其他类型的文件，尝试使用UnstructuredFileLoader或TextLoader
            if is_unstructured:
                loader = UnstructuredFileLoader(file_path)
            else:
                # 使用TextLoader时启用自动编码检测，这样可以处理非UTF-8编码的文件
                loader = TextLoader(file_path, encoding=None, autodetect_encoding=True)

        # 3.返回加载的文档列表或者文本
        return delimiter.join([document.page_content for document in loader.load()]) if return_text else loader.load()
