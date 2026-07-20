#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/01/01 10:00
@Author  : Open Source Contributors
@File    : utils.py
"""
import os
import uuid
import tempfile
import logging
import re
from typing import Optional, Union, List, Tuple, Any, Dict

from langchain_core.tools import BaseTool, ToolException
from internal.service.storage import get_runtime_storage_service


class MDExporterStorage:
    """Markdown导出工具的存储管理类"""

    _instance = None

    @classmethod
    def get_instance(cls) -> 'MDExporterStorage':
        """单例模式获取实例"""
        if cls._instance is None:
            cls._instance = cls(get_runtime_storage_service())
        return cls._instance

    def __init__(self, storage_service):
        """
        初始化存储服务

        Args:
            storage_service: 存储服务实例
        """
        self.storage_service = storage_service
        self.logger = logging.getLogger(__name__)

    def ensure_bucket_exists(self) -> None:
        """Keep the exporter API compatible with object-storage backends.

        The runtime storage abstraction creates/ensures its destination inside
        ``put_bytes`` (the local backend writes the parent directory there and
        MinIO checks the bucket there).  Older exporter implementations called
        this method explicitly, so retain it as a harmless preflight hook
        instead of failing before the actual save operation.
        """
        ensure = getattr(self.storage_service, "ensure_bucket_exists", None)
        if callable(ensure):
            ensure()

    def save_file_and_get_url(self,
                             content: Union[str, bytes],
                             file_name: str,
                             content_type: Optional[str] = None) -> str:
        """
        保存文件到MinIO存储服务并返回URL

        Args:
            content: 文件内容，可以是字符串或二进制数据
            file_name: 文件名
            content_type: 文件内容类型，如 'application/pdf'

        Returns:
            文件的访问URL
        """
        # 处理字符串内容转为二进制
        if isinstance(content, str):
            content = content.encode('utf-8')

        # 生成唯一文件名避免冲突
        unique_filename = f"{uuid.uuid4().hex}_{file_name}"
        key = f"builtin-tools/md-exporter/{unique_filename}"

        # 创建临时文件
        with tempfile.NamedTemporaryFile(delete=False) as temp_file:
            temp_file.write(content)
            temp_file_path = temp_file.name

        try:
            return self.storage_service.put_bytes(
                key,
                content,
                content_type=content_type or "application/octet-stream",
            )
        except Exception as e:
            self.logger.error(f"文件存储失败: {str(e)}")
            raise Exception(f"无法保存文件到存储服务: {str(e)}")
        finally:
            # 删除临时文件
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)


class LatexProcessor:
    """LaTeX公式处理工具类，用于处理Markdown中的LaTeX公式"""

    @staticmethod
    def process_latex_to_images(md_text: str) -> Tuple[str, List[Tuple[str, str]]]:
        """
        处理Markdown中的LaTeX公式，将它们转换为图片

        Args:
            md_text: Markdown文本

        Returns:
            处理后的Markdown文本和包含(占位符, 图片路径)的列表
        """
        try:
            # 尝试导入matplotlib用于渲染LaTeX公式
            import matplotlib
            matplotlib.use('Agg')  # 使用非交互式后端
            import matplotlib.pyplot as plt
            from matplotlib import rcParams

            # 配置matplotlib适合渲染LaTeX公式
            rcParams['text.usetex'] = True
            rcParams['text.latex.preamble'] = r'\usepackage{amsmath,amssymb,amsfonts}'

            # 寻找所有行内公式 $...$
            inline_pattern = r'\$([^\$]+)\$'
            block_pattern = r'\$\$([^\$]+)\$\$'

            # 用于存储所有公式图片的文件路径和占位符
            equation_placeholders = []

            # 处理行内公式
            inline_matches = list(re.finditer(inline_pattern, md_text))
            for i, match in enumerate(inline_matches):
                formula = match.group(1)
                placeholder = f"[INLINE_EQUATION_{i}]"

                # 生成公式图片
                img_path = LatexProcessor._latex_to_image(formula, inline=True)

                if img_path:
                    equation_placeholders.append((placeholder, img_path))
                    # 替换原文本中的公式为占位符
                    md_text = md_text.replace(match.group(0), placeholder, 1)

            # 处理行间公式
            block_matches = list(re.finditer(block_pattern, md_text))
            for i, match in enumerate(block_matches):
                formula = match.group(1)
                placeholder = f"[BLOCK_EQUATION_{i}]"

                # 生成公式图片
                img_path = LatexProcessor._latex_to_image(formula, inline=False)

                if img_path:
                    equation_placeholders.append((placeholder, img_path))
                    # 替换原文本中的公式为占位符
                    md_text = md_text.replace(match.group(0), placeholder, 1)

            return md_text, equation_placeholders

        except ImportError as e:
            # 如果无法导入matplotlib，回退到原始文本
            logging.warning(f"无法使用matplotlib渲染LaTeX公式: {e}")
            return md_text, []
        except Exception as e:
            # 其他错误，记录并回退
            logging.warning(f"处理LaTeX公式时出错: {e}")
            return md_text, []

    @staticmethod
    def _latex_to_image(formula: str, inline: bool = True) -> Optional[str]:
        """
        将LaTeX公式转换为图片

        Args:
            formula: LaTeX公式
            inline: 是否是行内公式

        Returns:
            图片的临时文件路径，失败则返回None
        """
        try:
            import matplotlib.pyplot as plt
            from matplotlib import rcParams

            # 创建图形对象
            plt.figure(figsize=(10, 1) if inline else (10, 2))
            plt.axis('off')

            # 设置背景透明
            plt.gca().set_frame_on(False)

            # 渲染公式
            if inline:
                plt.text(0.5, 0.5, f"${formula}$",
                         fontsize=14, ha='center', va='center')
            else:
                plt.text(0.5, 0.5, f"$${formula}$$",
                         fontsize=16, ha='center', va='center')

            # 创建临时文件
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                temp_path = tmp.name

            # 保存图像
            plt.savefig(temp_path, format='png', dpi=200,
                        bbox_inches='tight', pad_inches=0.1, transparent=True)
            plt.close()

            return temp_path

        except Exception as e:
            logging.warning(f"生成LaTeX公式图片失败: {e}")
            return None

    @staticmethod
    def preprocess_latex_for_html(md_text: str) -> str:
        """
        预处理Markdown文本中的LaTeX公式，为HTML输出做准备

        Args:
            md_text: 原始Markdown文本

        Returns:
            处理后的Markdown文本，其中LaTeX公式被替换为可在HTML中呈现的形式
        """
        # 检查是否可以使用MathJax
        try:
            # 添加MathJax支持标记
            mathjax_script = (
                '<script type="text/javascript" async '
                'src="https://cdnjs.cloudflare.com/ajax/libs/mathjax/2.7.7/MathJax.js?config=TeX-MML-AM_CHTML">'
                '</script>\n'
                '<script type="text/x-mathjax-config">'
                'MathJax.Hub.Config({tex2jax: {inlineMath: [["$","$"], ["\\\\(","\\\\)"]]}})'
                '</script>\n'
            )

            # 将所有行内公式 $...$ 标记为可处理的格式
            md_text = re.sub(r'\$([^\$]+)\$', r'\\(\1\\)', md_text)

            # 将所有块级公式 $$...$$ 标记为可处理的格式
            md_text = re.sub(r'\$\$([^\$]+)\$\$', r'\\[\1\\]', md_text)

            return mathjax_script + md_text
        except Exception as e:
            logging.warning(f"LaTeX公式预处理失败: {e}")
            return md_text


class BaseMDExporterTool(BaseTool):
    """Markdown导出工具的基类，封装公共逻辑"""

    def _process_output(self, content: Union[str, bytes], file_name: str, content_type: str) -> str:
        """
        处理输出文件，保存并返回访问URL

        Args:
            content: 文件内容
            file_name: 文件名
            content_type: 内容类型

        Returns:
            文件访问URL
        """
        try:
            # 获取存储服务实例
            storage = MDExporterStorage.get_instance()

            # 保存文件并获取URL
            return storage.save_file_and_get_url(
                content=content,
                file_name=file_name,
                content_type=content_type
            )
        except Exception as e:
            raise ToolException(f"处理输出文件失败: {str(e)}")

    def _handle_input_validation(self, input_text: str, error_message: str = "输入文本为空") -> None:
        """
        验证输入文本

        Args:
            input_text: 输入文本
            error_message: 错误消息

        Raises:
            ValueError: 当输入文本为空时
        """
        if not input_text:
            raise ValueError(error_message)

    def _is_contains_chinese_chars(self, text: str) -> bool:
        """
        检查文本是否包含中文字符

        Args:
            text: 要检查的文本

        Returns:
            如果包含中文字符则返回True，否则返回False
        """
        return bool(re.search(r'[\u4e00-\u9fff]', text))
