#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 21:00
@Author  : Open Source Contributors
@File    : maths.py
"""
import math
import re
import numpy as np
from typing import Type, Any, Dict, Optional, Union

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class MathCalculatorArgsSchema(BaseModel):
    expression: str = Field(description="要计算的数学表达式")


class MathCalculatorTool(BaseTool):
    """数学计算器工具"""
    name: str = "math_calculator"
    description: str = "计算数学表达式，支持基本运算、三角函数、对数等"
    args_schema: Type[BaseModel] = MathCalculatorArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """计算数学表达式"""
        try:
            # 获取表达式
            expression = kwargs.get("expression", "").strip()

            if not expression:
                return "表达式不能为空"

            # 预处理表达式
            expression = self._preprocess_expression(expression)

            # 计算表达式
            result = self._evaluate_expression(expression)

            if result is None:
                return f"无法计算表达式: {expression}"

            # 格式化结果
            if isinstance(result, (int, float)):
                # 如果结果接近整数，则返回整数
                if abs(result - round(result)) < 1e-10:
                    result = int(round(result))
                # 否则保留合适的小数位数
                elif abs(result) < 0.0001 or abs(result) > 10000:
                    # 对于非常小或非常大的数，使用科学计数法
                    result_str = f"{result:.10e}"
                else:
                    # 常规数字保留10位小数，并去掉尾部的0
                    result_str = f"{result:.10f}".rstrip('0').rstrip('.')
            else:
                result_str = str(result)

            return f"表达式 {expression} 的计算结果是: {result_str}"

        except Exception as e:
            return f"计算出错: {str(e)}"

    def _preprocess_expression(self, expression: str) -> str:
        """预处理表达式，替换常见的数学符号和函数名"""
        # 替换常见符号
        expression = expression.lower()
        expression = expression.replace('×', '*')
        expression = expression.replace('÷', '/')
        expression = expression.replace('^', '**')
        expression = expression.replace('π', 'math.pi')
        expression = expression.replace('pi', 'math.pi')

        # 替换常见函数
        expression = re.sub(r'\bsin\b', 'math.sin', expression)
        expression = re.sub(r'\bcos\b', 'math.cos', expression)
        expression = re.sub(r'\btan\b', 'math.tan', expression)
        expression = re.sub(r'\blog\b', 'math.log10', expression)
        expression = re.sub(r'\bln\b', 'math.log', expression)
        expression = re.sub(r'\bsqrt\b', 'math.sqrt', expression)
        expression = re.sub(r'\babs\b', 'abs', expression)
        expression = re.sub(r'\bexp\b', 'math.exp', expression)

        return expression

    def _evaluate_expression(self, expression: str) -> Optional[Union[int, float, np.ndarray]]:
        """使用Python的eval函数计算表达式"""
        try:
            # 设置安全的命名空间
            safe_namespace = {
                'math': math,
                'np': np,
                'sin': math.sin,
                'cos': math.cos,
                'tan': math.tan,
                'log': math.log,
                'log10': math.log10,
                'sqrt': math.sqrt,
                'abs': abs,
                'exp': math.exp,
                'pi': math.pi,
                'e': math.e
            }

            # 安全检查，避免执行危险代码
            if any(keyword in expression for keyword in ['import', 'eval', 'exec', 'compile', 'open', '__']):
                return None

            # 计算表达式
            result = eval(expression, {"__builtins__": {}}, safe_namespace)
            return result

        except Exception as e:
            return None


@add_attribute("args_schema", MathCalculatorArgsSchema)
def math_calculator(**kwargs) -> BaseTool:
    """返回数学计算器工具"""
    return MathCalculatorTool()
