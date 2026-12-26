#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图片文字检测器
"""

import os
import logging
from typing import Optional, Tuple, Dict, Any, Union, List

import numpy as np
from PIL import Image, ImageFile

# 允许截断的图片
ImageFile.LOAD_TRUNCATED_IMAGES = True

# 配置日志
logger = logging.getLogger(__name__)

class ImageTextDetector:
    """
    使用cnstd检测图片中是否包含文字
    """

    def __init__(self, model_name='db_shufflenet_v2_small', model_backend='pytorch'):
        """初始化文字检测器"""
        try:
            from cnstd import CnStd
            self.std = CnStd(
                model_name=model_name,
                model_backend=model_backend,
                rotated_bbox=True,
                context='cpu',
                auto_rotate_whole_image=True
            )
            logger.info("CnStd检测器初始化成功")
        except ImportError:
            logger.error("CnStd未安装，请使用pip install cnstd安装")
            self.std = None
        except Exception as e:
            logger.error(f"初始化CnStd时出错: {str(e)}")
            self.std = None

    def has_text(self, image_path: str) -> bool:
        """
        判断图片中是否包含文字
        
        Args:
            image_path: 图片路径
            
        Returns:
            bool: 是否包含文字
        """
        # 检查检测器是否可用
        if self.std is None:
            logger.error("CnStd检测器未初始化")
            return False

        # 检查文件是否存在
        if not os.path.exists(image_path):
            logger.warning(f"图片文件不存在：{image_path}")
            return False

        try:
            # 读取图片
            img = Image.open(image_path)

            # 转换为RGB模式
            if img.mode != 'RGB':
                img = img.convert('RGB')

            # 转换为numpy数组
            img_array = np.array(img)

            # 检测文字
            result = self.std.detect(
                img_array,
                resized_shape=768,
                preserve_aspect_ratio=True
            )

            # 获取检测到的文本框
            boxes = result['detected_texts']
            has_text = len(boxes) > 0

            return has_text

        except Exception as e:
            logger.error(f"处理图片时出错：{str(e)}")
            return False

    def check_image_text(self, image_path: str) -> Dict[str, Any]:
        """
        检查图片是否包含文字，提供业务友好的返回格式
        
        Args:
            image_path: 图片路径
            
        Returns:
            dict: 包含检测结果的字典
        """
        try:
            has_text_result = self.has_text(image_path)
            
            result = {
                "success": True,
                "has_text": has_text_result,
                "error": None,
                "file_name": os.path.basename(image_path) if os.path.exists(image_path) else None
            }
            
            return result
        except Exception as e:
            logger.error(f"检查图片文字失败: {str(e)}")
            # 出现异常时返回一个安全的默认结果
            return {
                "success": False,
                "has_text": False,
                "error": f"处理失败: {str(e)}",
                "file_name": os.path.basename(image_path) if os.path.exists(image_path) else None
            } 