#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:25
@Author  : Open Source Contributors
@File    : youtube_transcript.py
"""
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, Tool, StructuredTool

from internal.lib.helper import add_attribute


class YouTubeTranscriptInput(BaseModel):
    video_url: str = Field(description="YouTube视频的URL或视频ID")
    language: str = Field(description="字幕语言代码，例如'zh-cn'表示中文简体，'en'表示英文", default="zh-cn")


@add_attribute("args_schema", YouTubeTranscriptInput)
def youtube_transcript(**kwargs) -> StructuredTool:
    """返回YouTube视频字幕提取工具"""

    def _extract_video_id(video_url: str) -> str:
        """从YouTube URL中提取视频ID"""
        if "youtube.com" in video_url or "youtu.be" in video_url:
            parsed_url = urlparse(video_url)
            if "youtube.com" in parsed_url.netloc:
                return parse_qs(parsed_url.query).get("v", [""])[0]
            elif "youtu.be" in parsed_url.netloc:
                return parsed_url.path[1:]
        return video_url  # 假设输入已经是视频ID

    def _run(video_url: str, language: str = "zh-cn") -> str:
        """运行YouTube字幕提取工具"""
        try:
            from youtube_transcript_api import YouTubeTranscriptApi

            video_id = _extract_video_id(video_url)
            if not video_id:
                return "无法从提供的URL中提取视频ID"

            try:
                # 尝试获取指定语言的字幕
                transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
                try:
                    transcript = transcript_list.find_transcript([language])
                except Exception:
                    # 如果找不到指定语言，尝试从英文翻译
                    try:
                        transcript = transcript_list.find_transcript(["en"]).translate(language)
                    except Exception:
                        # 如果无法翻译，尝试获取任何可用的字幕
                        try:
                            # 使用公开API而不是访问私有属性
                            available_transcripts = list(transcript_list)
                            if not available_transcripts:
                                return "此视频没有可用的字幕"
                            transcript = available_transcripts[0]
                        except Exception:
                            return "无法获取此视频的任何可用字幕"

                transcript_data = transcript.fetch()

                # 将字幕格式化为文本
                try:
                    # 尝试使用字典方式访问
                    formatted_transcript = " ".join(entry["text"] for entry in transcript_data)
                except TypeError:
                    try:
                        # 尝试使用属性方式访问
                        formatted_transcript = " ".join(entry.text for entry in transcript_data)
                    except Exception:
                        # 直接返回原始数据
                        return f"获取到字幕数据，但格式无法处理: {str(transcript_data)}"
                return formatted_transcript

            except Exception as e:
                error_msg = str(e)
                if "Could not retrieve a transcript for the video" in error_msg and "Subtitles are disabled for this video" in error_msg:
                    return "该视频没有可用字幕。可能是因为视频上传者未提供字幕或已禁用字幕功能。请尝试其他视频或使用其他方法获取内容。"
                return f"获取字幕时出错: {error_msg}"

        except ImportError:
            return "缺少必要的依赖项: youtube_transcript_api"
        except Exception as e:
            return f"处理请求时出错: {str(e)}"

    return StructuredTool(
        name="youtube_transcript",
        description="从YouTube视频中提取字幕文本",
        func=_run,
        args_schema=YouTubeTranscriptInput,
    )