#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import time

import numpy as np
from PIL import Image, ImageFile
from cnstd import CnStd

# 允许截断的图片
ImageFile.LOAD_TRUNCATED_IMAGES = True


class TextDetector:
    """
    使用cnstd检测图片中是否包含文字
    """

    def __init__(self, model_name='db_shufflenet_v2_small', model_backend='pytorch'):
        """初始化文字检测器"""
        self.std = CnStd(
            model_name=model_name,
            model_backend=model_backend,
            rotated_bbox=True,
            context='cpu',
            auto_rotate_whole_image=True
        )

    def has_text(self, image_path):
        """
        判断图片中是否包含文字

        Args:
            image_path: 图片路径

        Returns:
            bool: 是否包含文字
        """
        # 检查文件是否存在
        if not os.path.exists(image_path):
            print(f"图片文件不存在：{image_path}")
            return False

        try:
            # 读取图片
            img = Image.open(image_path)

            # 转换为RGB模式
            if img.mode != 'RGB':
                img = img.convert('RGB')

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
            print(f"处理图片时出错：{str(e)}")
            return False


def main():
    """测试主函数"""
    # 初始化检测器
    detector = TextDetector(model_backend='pytorch')

    # 测试图片路径
    test_images = [os.getenv("CNSTD_TEST_IMAGE", "sample.jpg")]

    # 处理每张测试图片
    for image_path in test_images:
        # 开始计时
        start_time = time.time()

        # 检测文字
        has_text = detector.has_text(image_path)

        # 计算处理时间
        time_cost = time.time() - start_time

        # 打印结果
        print(f"图片：{os.path.basename(image_path)}")
        print(f"是否含有文字：{'是' if has_text else '否'}")
        print(f"处理时间：{time_cost:.4f}秒")
        print("-" * 50)


if __name__ == "__main__":
    main()
