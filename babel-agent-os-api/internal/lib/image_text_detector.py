#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/10 15:10
@Author  : Open Source Contributors
@File    : image_text_detector.py
图片文字检测工具，支持CnStd检测和备选检测方法
"""

import logging
import os
import threading
import signal
from typing import Optional, Tuple, Dict, Any, TypeVar, cast

from PIL import Image, ImageFile
import numpy as np

# 允许处理截断的图片
ImageFile.LOAD_TRUNCATED_IMAGES = True

# 配置日志
logger = logging.getLogger(__name__)

# 检查关键依赖项并缓存结果
_dependency_check_results = {}

def check_dependency(module_name):
    """检查Python模块是否已安装（带缓存）"""
    if module_name in _dependency_check_results:
        return _dependency_check_results[module_name]

    try:
        __import__(module_name)
        _dependency_check_results[module_name] = True
        return True
    except ImportError:
        _dependency_check_results[module_name] = False
        return False

# 只在模块加载时检查一次依赖
PIL_INSTALLED = check_dependency("PIL")
NUMPY_INSTALLED = check_dependency("numpy")
CNSTD_INSTALLED = check_dependency("cnstd")

if not PIL_INSTALLED or not NUMPY_INSTALLED:
    logger.error("PIL/Pillow或NumPy未安装，图片文字检测将无法正常工作")
if not CNSTD_INSTALLED:
    logger.warning("CnStd未安装，文字检测将使用简单处理方式")

# 全局检测器锁，确保线程安全
detector_lock = threading.Lock()
_global_detector = None

# 超时处理工具
T = TypeVar('T')

class TimeoutError(Exception):
    """超时异常"""
    pass

def _handle_timeout(signum, frame):
    """处理超时信号"""
    raise TimeoutError("操作超时")

def run_with_timeout(func, args=(), kwargs=None, timeout_seconds=30, default_value=None):
    """
    在指定时间内运行函数，超时则返回默认值
    """
    if kwargs is None:
        kwargs = {}

    # 检查是否在主线程中
    if threading.current_thread() is threading.main_thread():
        # 在主线程中使用signal实现超时
        result = [default_value]

        def wrapped_func():
            try:
                result[0] = func(*args, **kwargs)
            except Exception as e:
                logger.error(f"函数执行出错: {e}")

        # 设置信号处理
        old_handler = signal.signal(signal.SIGALRM, _handle_timeout)
        signal.alarm(timeout_seconds)

        try:
            wrapped_func()
        except TimeoutError:
            logger.warning(f"操作超时（{timeout_seconds}秒）")
        finally:
            # 恢复信号处理
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old_handler)

        return cast(T, result[0])
    else:
        # 在非主线程中使用threading.Timer实现超时
        result = [default_value]
        execution_finished = threading.Event()

        def wrapped_func():
            try:
                result[0] = func(*args, **kwargs)
            except Exception as e:
                logger.error(f"函数执行出错: {e}")
            finally:
                execution_finished.set()

        # 创建工作线程和超时定时器
        worker_thread = threading.Thread(target=wrapped_func)
        worker_thread.daemon = True

        is_timeout = [False]

        def on_timeout():
            if not execution_finished.is_set():
                is_timeout[0] = True
                execution_finished.set()

        timer = threading.Timer(timeout_seconds, on_timeout)
        timer.daemon = True

        # 启动线程和定时器
        worker_thread.start()
        timer.start()

        # 等待执行完成或超时
        execution_finished.wait()
        timer.cancel()

        if is_timeout[0]:
            logger.warning(f"操作超时（{timeout_seconds}秒）")

        return cast(T, result[0])

def get_global_detector():
    """获取全局单例检测器实例"""
    global _global_detector
    if not CNSTD_INSTALLED:
        return None

    with detector_lock:
        if _global_detector is None:
            try:
                from cnstd import CnStd
                logger.info("初始化CnStd检测器...")
                _global_detector = CnStd(
                    model_name='db_shufflenet_v2_small',
                    model_backend='pytorch',
                    rotated_bbox=True,
                    context='cpu',
                    auto_rotate_whole_image=True
                )
            except Exception as e:
                logger.error(f"初始化CnStd检测器失败: {e}")
                return None
        return _global_detector

class ImageTextDetector:
    """图片文字检测工具，用于检测图片中是否包含文字"""

    def __init__(self):
        """初始化文字检测器"""
        # 延迟加载实际检测器
        pass

    def has_text(self, image_path: str) -> Tuple[bool, Optional[str]]:
        """
        判断图片中是否包含文字

        Args:
            image_path: 图片路径

        Returns:
            Tuple[bool, Optional[str]]: (是否包含文字, 错误信息)
        """
        # 文件验证
        if not os.path.exists(image_path):
            return False, "文件不存在"

        if os.path.getsize(image_path) == 0:
            return False, "文件大小为0"

        # 尝试使用CnStd检测
        detector = get_global_detector()
        if detector is not None:
            try:
                def detect_with_cnstd():
                    img = Image.open(image_path)
                    if img.mode != 'RGB':
                        img = img.convert('RGB')
                    img_array = np.array(img)
                    result = detector.detect(
                        img_array,
                        resized_shape=768,
                        preserve_aspect_ratio=True
                    )
                    return len(result['detected_texts']) > 0

                has_text_result = run_with_timeout(
                    func=detect_with_cnstd,
                    timeout_seconds=30,
                    default_value=False
                )

                return has_text_result, None

            except Exception as e:
                logger.error(f"CnStd检测失败: {e}", exc_info=True)
                # 继续使用备选方法

        # 备选检测方法
        try:
            img = Image.open(image_path)

            # 检查是否为验证码
            if self._is_likely_captcha(img):
                return True, None

            # 使用简单方法检测文字
            has_text = self._simple_text_detection(img)
            return has_text, None

        except Exception as e:
            logger.error(f"简单检测失败: {e}", exc_info=True)
            return False, f"处理失败: {str(e)}"

    def _is_likely_captcha(self, img):
        """检查图片是否可能是验证码"""
        width, height = img.size
        if width < 200 and height < 100:
            aspect_ratio = width / height
            if 1.5 < aspect_ratio < 5:  # 典型验证码的长宽比
                return True
        return False

    def _simple_text_detection(self, img):
        """使用简单方法检测图片中是否包含文字，使用多种方法投票"""
        # 转换为灰度图并缩放
        if img.mode != 'L':
            img = img.convert('L')
        img = img.resize((min(img.width, 800), min(img.height, 800)))

        # 使用多种方法进行检测，每种方法有不同权重
        methods_results = [
            (self._detect_by_gradient(img), 0.4),  # 梯度方法
            (self._detect_by_contrast(img), 0.3),  # 对比度方法
            (self._detect_by_ocr_features(img), 0.3),  # OCR特征方法
        ]

        # 计算加权得分
        total_score = sum(result * weight for result, weight in methods_results)
        return total_score > 0.35

    def _detect_by_gradient(self, img):
        """通过梯度检测文字特征"""
        img_array = np.array(img)

        # 计算水平和垂直梯度
        grad_x = np.abs(np.diff(img_array, axis=1))
        grad_y = np.abs(np.diff(img_array, axis=0))

        # 将梯度数组填充回原始大小
        pad_x = np.zeros((img_array.shape[0], 1))
        grad_x = np.hstack((grad_x, pad_x))

        pad_y = np.zeros((1, img_array.shape[1]))
        grad_y = np.vstack((grad_y, pad_y))

        # 合并梯度并分析
        grad = np.maximum(grad_x, grad_y)
        strong_edges = np.sum(grad > 50)
        total_pixels = img_array.size

        # 简单图标通常边缘较少或均匀分布
        if strong_edges / total_pixels < 0.03:
            return 0

        # 计算梯度方差，文字通常有不规则的梯度分布
        grad_std = np.std(grad)
        if grad_std < 15:
            return 0.2

        # 返回置信度分数
        edge_ratio = min(1.0, strong_edges / total_pixels * 10)
        return min(1.0, edge_ratio * (grad_std / 30))

    def _detect_by_contrast(self, img):
        """通过对比度检测文字特征"""
        img_array = np.array(img)

        # 计算图像直方图
        hist, _ = np.histogram(img_array.flatten(), bins=50, range=(0, 255))
        hist = hist / hist.sum()  # 归一化

        # 计算对比度特征
        contrast = np.max(img_array) - np.min(img_array)
        if contrast < 30:
            return 0

        # 计算直方图峰值数量
        peaks = 0
        for i in range(1, len(hist) - 1):
            if hist[i] > hist[i-1] and hist[i] > hist[i+1] and hist[i] > 0.02:
                peaks += 1

        if peaks < 2:
            return 0.1
        elif peaks < 3:
            return 0.3

        return min(1.0, (contrast / 100) * (peaks / 5))

    def _detect_by_ocr_features(self, img):
        """通过OCR特征检测文字特征"""
        try:
            img_array = np.array(img)

            # 二值化图像
            threshold = np.mean(img_array)
            binary = (img_array > threshold).astype(np.uint8) * 255

            # 计算连通区域
            from scipy import ndimage
            labeled, num_features = ndimage.label(binary)

            if num_features < 5:
                return 0.1

            # 分析连通区域大小分布
            sizes = ndimage.sum(binary, labeled, range(1, num_features + 1))
            sizes_std = np.std(sizes)
            sizes_mean = np.mean(sizes)

            # 统计小区域比例
            small_regions = np.sum(sizes < sizes_mean * 0.5)
            if small_regions / num_features < 0.1:
                return 0.2

            return min(1.0, (num_features / 50) * (sizes_std / sizes_mean))
        except ImportError:
            # 如果没有scipy，返回保守估计
            return 0.5

    def check_image_text(self, image_path: str) -> Dict[str, Any]:
        """
        检查图片是否包含文字，提供业务友好的返回格式

        Args:
            image_path: 图片路径

        Returns:
            dict: 包含检测结果的字典
        """
        try:
            has_text, error = self.has_text(image_path)

            return {
                "success": True,
                "has_text": bool(has_text),
                "error": error,
                "file_name": os.path.basename(image_path) if os.path.exists(image_path) else None
            }
        except Exception as e:
            logger.error(f"检查图片文字失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "has_text": False,
                "error": f"处理失败: {str(e)}",
                "file_name": os.path.basename(image_path) if os.path.exists(image_path) else None
            }


# 单例实例
text_detector = ImageTextDetector()