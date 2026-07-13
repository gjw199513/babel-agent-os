#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/14 10:44
@Author  : Open Source Contributors
@File    : __init__.py.py
"""
from .workflow import Workflow

# 添加全局信号量清理补丁
import atexit
import logging
import gc

def _cleanup_all_resources():
    """清理所有可能的资源泄漏，特别是信号量"""
    logger = logging.getLogger(__name__)

    # 强制执行垃圾回收
    gc.collect()

    # 清理可能泄漏的信号量
    try:
        from multiprocessing import resource_tracker
        if hasattr(resource_tracker, '_resource_tracker') and hasattr(resource_tracker._resource_tracker, '_fd_to_object'):
            # 尝试清理所有信号量
            for fd, (resource_type, _) in list(resource_tracker._resource_tracker._fd_to_object.items()):
                if resource_type == 'semaphore':
                    try:
                        resource_tracker.unregister(fd, "semaphore")
                    except:
                        pass
    except:
        pass

# 注册全局清理函数
atexit.register(_cleanup_all_resources)

# 打上模块已加载标记，避免重复注册
__resource_cleanup_registered__ = True

__all__ = ["Workflow"]
