#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 12:40
@Author  : Open Source Contributors
@File    : chart.py
"""
import io
import base64
from typing import Any, Dict, List, Optional, Union, Literal

import matplotlib.pyplot as plt
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class BarChartInput(BaseModel):
    """条形图工具输入参数"""
    data: str = Field(description="数据值，用分号分隔，例如：'10;20;30;40'")
    x_axis: str = Field(default="", description="x轴标签，用分号分隔，例如：'A;B;C;D'")
    title: str = Field(default="", description="图表标题")


class LineChartInput(BaseModel):
    """折线图工具输入参数"""
    data: str = Field(description="数据值，用分号分隔，例如：'10;20;30;40'")
    x_axis: str = Field(default="", description="x轴标签，用分号分隔，例如：'A;B;C;D'")
    title: str = Field(default="", description="图表标题")


class PieChartInput(BaseModel):
    """饼图工具输入参数"""
    data: str = Field(description="数据值，用分号分隔，例如：'10;20;30;40'")
    labels: str = Field(default="", description="扇区标签，用分号分隔，例如：'A;B;C;D'")
    title: str = Field(default="", description="图表标题")


class ChartTool(BaseTool):
    """图表生成基础工具类"""

    def _parse_data(self, data_str: str) -> List[Union[int, float]]:
        """解析数据字符串"""
        if not data_str:
            raise ValueError("请提供数据")

        data_list = data_str.split(";")

        # 尝试转换为数值
        try:
            # 如果全是整数，转换为整数
            if all(i.isdigit() for i in data_list):
                return [int(i) for i in data_list]
            else:
                # 否则转换为浮点数
                return [float(i) for i in data_list]
        except ValueError:
            raise ValueError("数据格式不正确，请提供有效的数值")

    def _parse_labels(self, labels_str: str, data_length: int) -> Optional[List[str]]:
        """解析标签字符串"""
        if not labels_str:
            return None

        labels = labels_str.split(";")

        # 如果标签数量与数据不匹配，返回None
        if len(labels) != data_length:
            return None

        # 截断过长的标签
        return [label[:10] + "..." if len(label) > 10 else label for label in labels]

    def _generate_image_base64(self, plt_figure) -> str:
        """生成图表图像的base64字符串"""
        buf = io.BytesIO()
        plt_figure.savefig(buf, format="png")
        buf.seek(0)
        img_str = base64.b64encode(buf.getvalue()).decode()
        plt.close(plt_figure)
        return f"data:image/png;base64,{img_str}"


class BarChartTool(ChartTool):
    """条形图生成工具"""
    name: str = "bar_chart"
    description: str = "一个生成条形图的工具，可视化数据对比"
    args_schema: type[BaseModel] = BarChartInput

    def _run(self, data: str, x_axis: str = "", title: str = "") -> str:
        """运行条形图生成工具"""
        try:
            # 解析数据
            data_values = self._parse_data(data)

            # 解析X轴标签
            labels = self._parse_labels(x_axis, len(data_values))

            # 创建图表
            fig, ax = plt.subplots(figsize=(10, 8))

            # 绘制条形图
            if labels:
                ax.bar(range(len(data_values)), data_values)
                ax.set_xticks(range(len(data_values)))
                ax.set_xticklabels(labels, rotation=45, ha="right")
            else:
                ax.bar(range(len(data_values)), data_values)

            # 设置标题
            if title:
                ax.set_title(title)

            # 生成图像
            img_base64 = self._generate_image_base64(fig)

            return f"条形图已生成:\n{img_base64}"

        except Exception as e:
            return f"生成条形图失败: {str(e)}"


class LineChartTool(ChartTool):
    """折线图生成工具"""
    name: str = "line_chart"
    description: str = "一个生成折线图的工具，可视化数据趋势"
    args_schema: type[BaseModel] = LineChartInput

    def _run(self, data: str, x_axis: str = "", title: str = "") -> str:
        """运行折线图生成工具"""
        try:
            # 解析数据
            data_values = self._parse_data(data)

            # 解析X轴标签
            labels = self._parse_labels(x_axis, len(data_values))

            # 创建图表
            fig, ax = plt.subplots(figsize=(10, 8))

            # 绘制折线图
            if labels:
                ax.plot(range(len(data_values)), data_values, marker='o')
                ax.set_xticks(range(len(data_values)))
                ax.set_xticklabels(labels, rotation=45, ha="right")
            else:
                ax.plot(range(len(data_values)), data_values, marker='o')

            # 设置标题
            if title:
                ax.set_title(title)

            # 生成图像
            img_base64 = self._generate_image_base64(fig)

            return f"折线图已生成:\n{img_base64}"

        except Exception as e:
            return f"生成折线图失败: {str(e)}"


class PieChartTool(ChartTool):
    """饼图生成工具"""
    name: str = "pie_chart"
    description: str = "一个生成饼图的工具，可视化数据占比"
    args_schema: type[BaseModel] = PieChartInput

    def _run(self, data: str, labels: str = "", title: str = "") -> str:
        """运行饼图生成工具"""
        try:
            # 解析数据
            data_values = self._parse_data(data)

            # 解析标签
            label_values = self._parse_labels(labels, len(data_values))

            # 创建图表
            fig, ax = plt.subplots(figsize=(10, 8))

            # 绘制饼图
            if label_values:
                ax.pie(data_values, labels=label_values, autopct='%1.1f%%')
            else:
                ax.pie(data_values, autopct='%1.1f%%')

            # 设置标题
            if title:
                ax.set_title(title)

            # 确保饼图是圆形的
            ax.axis('equal')

            # 生成图像
            img_base64 = self._generate_image_base64(fig)

            return f"饼图已生成:\n{img_base64}"

        except Exception as e:
            return f"生成饼图失败: {str(e)}"


@add_attribute("args_schema", BarChartInput)
def bar_chart(**kwargs) -> BaseTool:
    """返回条形图生成工具"""
    return BarChartTool()


@add_attribute("args_schema", LineChartInput)
def line_chart(**kwargs) -> BaseTool:
    """返回折线图生成工具"""
    return LineChartTool()


@add_attribute("args_schema", PieChartInput)
def pie_chart(**kwargs) -> BaseTool:
    """返回饼图生成工具"""
    return PieChartTool()
