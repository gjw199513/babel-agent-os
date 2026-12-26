#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图片文字检测便捷函数
"""

import os
import logging
from typing import Dict, Any, Optional, Union

from .image_text_detector import ImageTextDetector
from .utils import run_with_timeout

# 配置日志
logger = logging.getLogger(__name__)

# 创建全局检测器实例
_detector = None

def get_detector() -> ImageTextDetector:
    """获取全局检测器实例"""
    global _detector
    if _detector is None:
        _detector = ImageTextDetector()
    return _detector

def has_text(image_path: str, timeout: int = 30) -> Dict[str, Any]:
    """
    检测图片是否包含文字
    
    Args:
        image_path: 图片路径
        timeout: 超时时间（秒），默认30秒
        
    Returns:
        dict: 包含检测结果的字典
    """
    # 检查文件路径
    if not image_path:
        return {
            "success": False,
            "has_text": False,
            "error": "图片路径为空",
            "file_name": None
        }
    
    # 检查文件是否存在
    if not os.path.exists(image_path):
        return {
            "success": False,
            "has_text": False,
            "error": f"文件不存在: {image_path}",
            "file_name": os.path.basename(image_path) if image_path else None
        }
    
    # 使用超时函数运行检测
    try:
        detector = get_detector()
        result = run_with_timeout(
            func=detector.check_image_text,
            args=(image_path,),
            timeout_seconds=timeout,
            default_value={
                "success": False,
                "has_text": False,
                "error": f"检测超时（超过{timeout}秒）",
                "file_name": os.path.basename(image_path)
            }
        )
        return result
    except Exception as e:
        logger.error(f"检测图片文字时出错: {e}")
        return {
            "success": False,
            "has_text": False,
            "error": f"处理失败: {str(e)}",
            "file_name": os.path.basename(image_path) if os.path.exists(image_path) else None
        } 