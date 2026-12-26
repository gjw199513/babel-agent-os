#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
超时处理工具
"""

import threading
import signal
import time
from typing import Callable, Any, Optional, TypeVar, cast

T = TypeVar('T')

class TimeoutError(Exception):
    """超时异常"""
    pass

def _handle_timeout(signum, frame):
    """处理超时信号"""
    raise TimeoutError("操作超时")

def run_with_timeout(func: Callable[..., T], args=(), kwargs=None, timeout_seconds=30, default_value=None) -> Optional[T]:
    """
    在指定时间内运行函数，超时则返回默认值
    
    Args:
        func: 要执行的函数
        args: 函数的位置参数
        kwargs: 函数的关键字参数
        timeout_seconds: 超时秒数
        default_value: 超时时返回的默认值
        
    Returns:
        函数结果或默认值（超时时）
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
                print(f"函数执行出错: {e}")
        
        # 设置信号处理
        old_handler = signal.signal(signal.SIGALRM, _handle_timeout)
        signal.alarm(timeout_seconds)
        
        try:
            wrapped_func()
        except TimeoutError:
            print(f"操作超时（{timeout_seconds}秒）")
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
                print(f"函数执行出错: {e}")
            finally:
                execution_finished.set()
        
        # 创建工作线程
        worker_thread = threading.Thread(target=wrapped_func)
        worker_thread.daemon = True
        worker_thread.start()
        
        # 设置超时计时器
        is_timeout = [False]
        
        def on_timeout():
            if not execution_finished.is_set():
                is_timeout[0] = True
                execution_finished.set()
        
        timer = threading.Timer(timeout_seconds, on_timeout)
        timer.daemon = True
        timer.start()
        
        # 等待执行完成或超时
        execution_finished.wait()
        timer.cancel()
        
        # 如果是超时导致的结束，输出提示
        if is_timeout[0]:
            print(f"操作超时（{timeout_seconds}秒）")
        
        return cast(T, result[0]) 