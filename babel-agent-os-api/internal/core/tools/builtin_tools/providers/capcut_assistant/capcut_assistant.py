#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    : capcut_assistant.py
"""
import json
import os
from typing import Any, Optional
from urllib.parse import urljoin

import requests
from langchain_core.tools import ArgsSchema, BaseTool
from pydantic import BaseModel, Field

from internal.lib.helper import add_attribute


DEFAULT_CAPCUT_API_BASE_URL = "http://localhost:5010"
SUPPORTED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


class CapCutBaseArgs(BaseModel):
    """剪映小助手通用连接参数"""
    base_url: Optional[str] = Field(
        default=None,
        description="CapCutAPI服务地址，不传时读取CAPCUT_API_BASE_URL，仍未配置则使用http://localhost:5010",
    )
    api_key: Optional[str] = Field(
        default=None,
        description="可选鉴权密钥；不传时读取CAPCUT_API_KEY，并以Bearer Token方式发送",
    )
    timeout: int = Field(default=60, description="请求超时时间，单位为秒")


class CreateDraftArgs(CapCutBaseArgs):
    name: str = Field(description="草稿名称")
    resolution: str = Field(default="1920x1080", description="视频分辨率，例如1920x1080")
    fps: int = Field(default=30, description="视频帧率")
    duration: float = Field(default=60, description="草稿总时长，单位为秒")


class AddVideoArgs(CapCutBaseArgs):
    draft_id: str = Field(description="草稿ID")
    video_url: str = Field(description="视频文件URL或本地路径，需由CapCutAPI服务可访问")
    start_time: float = Field(default=0, description="视频在时间线上的开始时间，单位为秒")
    duration: Optional[float] = Field(default=None, description="视频片段持续时间，单位为秒")
    position: Optional[dict[str, float]] = Field(default=None, description='画面位置，例如{"x": 0, "y": 0}')
    size: Optional[dict[str, float]] = Field(
        default=None,
        description='画面尺寸，例如{"width": 1920, "height": 1080}',
    )


class AddAudioArgs(CapCutBaseArgs):
    draft_id: str = Field(description="草稿ID")
    audio_url: str = Field(description="音频文件URL或本地路径，需由CapCutAPI服务可访问")
    start_time: float = Field(default=0, description="音频在时间线上的开始时间，单位为秒")
    duration: Optional[float] = Field(default=None, description="音频片段持续时间，单位为秒")
    volume: float = Field(default=1.0, description="音量，1.0代表原始音量")


class AddTextArgs(CapCutBaseArgs):
    draft_id: str = Field(description="草稿ID")
    content: str = Field(description="文字内容")
    start_time: float = Field(default=0, description="文字开始时间，单位为秒")
    duration: float = Field(default=5, description="文字持续时间，单位为秒")
    position: Optional[dict[str, float]] = Field(default=None, description='文字位置，例如{"x": 100, "y": 100}')
    font_size: int = Field(default=48, description="字体大小")
    color: str = Field(default="#FFFFFF", description="文字颜色，十六进制颜色值")


class AddEffectArgs(CapCutBaseArgs):
    draft_id: str = Field(description="草稿ID")
    effect_type: str = Field(description="特效类型，例如fade_in、fade_out")
    start_time: float = Field(default=0, description="特效开始时间，单位为秒")
    duration: float = Field(default=2, description="特效持续时间，单位为秒")
    intensity: float = Field(default=0.8, description="特效强度")


class ExportVideoArgs(CapCutBaseArgs):
    draft_id: str = Field(description="草稿ID")
    format: str = Field(default="mp4", description="导出格式，例如mp4")
    quality: str = Field(default="high", description="导出质量，例如low、medium、high")
    fps: int = Field(default=30, description="导出帧率")


class RawRequestArgs(CapCutBaseArgs):
    endpoint: str = Field(description="CapCutAPI端点，例如/create_draft或export_video")
    method: str = Field(default="POST", description="HTTP方法，支持GET、POST、PUT、PATCH、DELETE")
    payload: Optional[dict[str, Any]] = Field(default=None, description="请求JSON数据")
    params: Optional[dict[str, Any]] = Field(default=None, description="URL查询参数")


class GenerateDraftArgs(CapCutBaseArgs):
    name: str = Field(description="草稿名称")
    resolution: str = Field(default="1920x1080", description="视频分辨率，例如1920x1080")
    fps: int = Field(default=30, description="视频帧率")
    duration: float = Field(default=60, description="草稿总时长，单位为秒")
    videos_json: str = Field(
        default="[]",
        description=(
            '视频素材JSON数组，例如[{"video_url":"/path/a.mp4","start_time":0,'
            '"duration":5,"position":{"x":0,"y":0},"size":{"width":1920,"height":1080}}]'
        ),
    )
    audios_json: str = Field(
        default="[]",
        description='音频素材JSON数组，例如[{"audio_url":"/path/b.mp3","start_time":0,"duration":5,"volume":1}]',
    )
    texts_json: str = Field(
        default="[]",
        description=(
            '文字字幕JSON数组，例如[{"content":"标题","start_time":0,"duration":3,'
            '"position":{"x":960,"y":900},"font_size":48,"color":"#FFFFFF"}]'
        ),
    )
    effects_json: str = Field(
        default="[]",
        description='特效JSON数组，例如[{"effect_type":"fade_in","start_time":0,"duration":1,"intensity":0.8}]',
    )
    save_draft: bool = Field(default=True, description="是否在添加完素材后调用保存草稿接口")


def _drop_none(data: dict[str, Any]) -> dict[str, Any]:
    """移除None字段，避免把未配置参数传给外部API。"""
    return {key: value for key, value in data.items() if value is not None}


def _resolve_base_url(base_url: Optional[str]) -> str:
    resolved = base_url or os.getenv("CAPCUT_API_BASE_URL") or DEFAULT_CAPCUT_API_BASE_URL
    return resolved.rstrip("/") + "/"


def _resolve_headers(api_key: Optional[str]) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    resolved_api_key = api_key or os.getenv("CAPCUT_API_KEY")
    if resolved_api_key:
        headers["Authorization"] = f"Bearer {resolved_api_key}"
    return headers


def _format_response(response: requests.Response) -> str:
    try:
        body: Any = response.json()
    except ValueError:
        body = response.text

    result = {
        "status_code": response.status_code,
        "ok": response.ok,
        "body": body,
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


def _parse_json_array(raw: str, field_name: str) -> list[dict[str, Any]]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{field_name}不是合法JSON: {exc.msg}") from exc
    if not isinstance(data, list):
        raise ValueError(f"{field_name}必须是JSON数组")
    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"{field_name}[{idx}]必须是对象")
    return data


def _loads_tool_response(raw: str) -> dict[str, Any]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(raw) from exc
    if not isinstance(data, dict):
        raise ValueError(raw)
    return data


def _extract_body(raw: str) -> dict[str, Any]:
    data = _loads_tool_response(raw)
    if not data.get("ok"):
        raise ValueError(raw)
    body = data.get("body")
    if not isinstance(body, dict):
        raise ValueError(raw)
    if body.get("success") is False:
        raise ValueError(raw)
    return body


def _extract_output(body: dict[str, Any]) -> dict[str, Any]:
    output = body.get("output")
    return output if isinstance(output, dict) else body


def _extract_draft_id(body: dict[str, Any]) -> str:
    output = _extract_output(body)
    draft_id = output.get("draft_id") or body.get("draft_id")
    if not draft_id:
        raise ValueError("CapCutAPI未返回draft_id")
    return str(draft_id)


def _request_capcut_api(
    endpoint: str,
    method: str = "POST",
    payload: Optional[dict[str, Any]] = None,
    params: Optional[dict[str, Any]] = None,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    timeout: int = 60,
) -> str:
    method = method.upper()
    if method not in SUPPORTED_METHODS:
        return f"不支持的HTTP方法: {method}"

    normalized_endpoint = endpoint.lstrip("/")
    url = urljoin(_resolve_base_url(base_url), normalized_endpoint)
    try:
        response = requests.request(
            method=method,
            url=url,
            headers=_resolve_headers(api_key),
            params=params or None,
            json=payload or None,
            timeout=timeout,
        )
        return _format_response(response)
    except requests.exceptions.Timeout:
        return f"剪映小助手请求超时，超过{timeout}秒没有响应"
    except requests.exceptions.ConnectionError:
        return f"无法连接到剪映小助手服务，请检查CAPCUT_API_BASE_URL或base_url配置: {_resolve_base_url(base_url)}"
    except requests.exceptions.RequestException as exc:
        return f"剪映小助手请求失败: {str(exc)}"


class CapCutCreateDraftTool(BaseTool):
    name: str = "capcut_create_draft"
    description: str = "创建剪映/CapCut项目草稿"
    args_schema: ArgsSchema | None = CreateDraftArgs

    def _run(self, **kwargs: Any) -> str:
        resolution = str(kwargs.get("resolution", "1920x1080")).lower()
        width, height = 1920, 1080
        if "x" in resolution:
            try:
                width_text, height_text = resolution.split("x", 1)
                width = int(width_text.strip())
                height = int(height_text.strip())
            except ValueError:
                width, height = 1920, 1080
        payload = _drop_none({
            "draft_name": kwargs.get("name"),
            "width": width,
            "height": height,
            "fps": kwargs.get("fps", 30),
            "duration": kwargs.get("duration", 60),
        })
        return _request_capcut_api(
            "/create_draft",
            payload=payload,
            base_url=kwargs.get("base_url"),
            api_key=kwargs.get("api_key"),
            timeout=kwargs.get("timeout", 60),
        )


class CapCutGenerateDraftTool(BaseTool):
    name: str = "capcut_generate_draft"
    description: str = "一键生成本地剪映/CapCut草稿，适合普通用户用一个工具完成草稿创建、素材添加和保存"
    args_schema: ArgsSchema | None = GenerateDraftArgs

    def _run(self, **kwargs: Any) -> str:
        try:
            videos = _parse_json_array(kwargs.get("videos_json") or "[]", "videos_json")
            audios = _parse_json_array(kwargs.get("audios_json") or "[]", "audios_json")
            texts = _parse_json_array(kwargs.get("texts_json") or "[]", "texts_json")
            effects = _parse_json_array(kwargs.get("effects_json") or "[]", "effects_json")
        except ValueError as exc:
            return f"剪映草稿生成参数错误: {exc}"

        base_url = kwargs.get("base_url")
        api_key = kwargs.get("api_key")
        timeout = kwargs.get("timeout", 60)
        steps: list[dict[str, Any]] = []

        create_result = CapCutCreateDraftTool()._run(**kwargs)
        try:
            create_body = _extract_body(create_result)
            draft_id = _extract_draft_id(create_body)
        except ValueError as exc:
            return json.dumps({
                "success": False,
                "error": "创建剪映草稿失败",
                "detail": str(exc),
                "raw": create_result,
            }, ensure_ascii=False, indent=2)

        steps.append({"step": "create_draft", "ok": True, "body": create_body})

        def append_step(step_name: str, result: str) -> bool:
            try:
                body = _extract_body(result)
            except ValueError as exc:
                steps.append({"step": step_name, "ok": False, "error": str(exc), "raw": result})
                return False
            steps.append({"step": step_name, "ok": True, "body": body})
            return True

        for item in videos:
            position = item.get("position") if isinstance(item.get("position"), dict) else None
            size = item.get("size") if isinstance(item.get("size"), dict) else None
            result = CapCutAddVideoTool()._run(
                draft_id=draft_id,
                video_url=item.get("video_url") or item.get("url") or item.get("path"),
                start_time=item.get("start_time", item.get("start", 0)),
                duration=item.get("duration"),
                position=position,
                size=size,
                base_url=base_url,
                api_key=api_key,
                timeout=timeout,
            )
            if not append_step("add_video", result):
                break

        if all(step.get("ok") for step in steps):
            for item in audios:
                result = CapCutAddAudioTool()._run(
                    draft_id=draft_id,
                    audio_url=item.get("audio_url") or item.get("url") or item.get("path"),
                    start_time=item.get("start_time", item.get("start", 0)),
                    duration=item.get("duration"),
                    volume=item.get("volume", 1.0),
                    base_url=base_url,
                    api_key=api_key,
                    timeout=timeout,
                )
                if not append_step("add_audio", result):
                    break

        if all(step.get("ok") for step in steps):
            for item in texts:
                position = item.get("position") if isinstance(item.get("position"), dict) else None
                result = CapCutAddTextTool()._run(
                    draft_id=draft_id,
                    content=item.get("content") or item.get("text") or "",
                    start_time=item.get("start_time", item.get("start", 0)),
                    duration=item.get("duration", 5),
                    position=position,
                    font_size=item.get("font_size", 48),
                    color=item.get("color", "#FFFFFF"),
                    base_url=base_url,
                    api_key=api_key,
                    timeout=timeout,
                )
                if not append_step("add_text", result):
                    break

        if all(step.get("ok") for step in steps):
            for item in effects:
                result = CapCutAddEffectTool()._run(
                    draft_id=draft_id,
                    effect_type=item.get("effect_type") or item.get("effect_name") or "",
                    start_time=item.get("start_time", item.get("start", 0)),
                    duration=item.get("duration", 2),
                    intensity=item.get("intensity", 0.8),
                    base_url=base_url,
                    api_key=api_key,
                    timeout=timeout,
                )
                if not append_step("add_effect", result):
                    break

        final_result: dict[str, Any] = {}
        if all(step.get("ok") for step in steps) and kwargs.get("save_draft", True):
            result = _request_capcut_api(
                "/save_draft",
                payload={"draft_id": draft_id},
                base_url=base_url,
                api_key=api_key,
                timeout=timeout,
            )
            append_step("save_draft", result)
            if steps[-1].get("ok"):
                final_result = _extract_output(steps[-1]["body"])

        success = all(step.get("ok") for step in steps)
        if not final_result:
            final_result = _extract_output(steps[0]["body"])

        return json.dumps({
            "success": success,
            "draft_id": draft_id,
            "output": final_result,
            "counts": {
                "videos": len(videos),
                "audios": len(audios),
                "texts": len(texts),
                "effects": len(effects),
            },
            "steps": steps,
        }, ensure_ascii=False, indent=2)


class CapCutAddVideoTool(BaseTool):
    name: str = "capcut_add_video"
    description: str = "向剪映/CapCut草稿添加视频轨道素材"
    args_schema: ArgsSchema | None = AddVideoArgs

    def _run(self, **kwargs: Any) -> str:
        size = kwargs.get("size") or {}
        position = kwargs.get("position") or {}
        payload = _drop_none({
            "draft_id": kwargs.get("draft_id"),
            "video_url": kwargs.get("video_url"),
            "start": kwargs.get("start_time", 0),
            "duration": kwargs.get("duration"),
            "transform_x": position.get("x"),
            "transform_y": position.get("y"),
            "width": size.get("width"),
            "height": size.get("height"),
        })
        return _request_capcut_api(
            "/add_video",
            payload=payload,
            base_url=kwargs.get("base_url"),
            api_key=kwargs.get("api_key"),
            timeout=kwargs.get("timeout", 60),
        )


class CapCutAddAudioTool(BaseTool):
    name: str = "capcut_add_audio"
    description: str = "向剪映/CapCut草稿添加音频轨道素材"
    args_schema: ArgsSchema | None = AddAudioArgs

    def _run(self, **kwargs: Any) -> str:
        payload = _drop_none({
            "draft_id": kwargs.get("draft_id"),
            "audio_url": kwargs.get("audio_url"),
            "start": kwargs.get("start_time", 0),
            "duration": kwargs.get("duration"),
            "volume": kwargs.get("volume", 1.0),
        })
        return _request_capcut_api(
            "/add_audio",
            payload=payload,
            base_url=kwargs.get("base_url"),
            api_key=kwargs.get("api_key"),
            timeout=kwargs.get("timeout", 60),
        )


class CapCutAddTextTool(BaseTool):
    name: str = "capcut_add_text"
    description: str = "向剪映/CapCut草稿添加文字或字幕片段"
    args_schema: ArgsSchema | None = AddTextArgs

    def _run(self, **kwargs: Any) -> str:
        position = kwargs.get("position") or {}
        payload = _drop_none({
            "draft_id": kwargs.get("draft_id"),
            "text": kwargs.get("content"),
            "start": kwargs.get("start_time", 0),
            "duration": kwargs.get("duration", 5),
            "x": position.get("x"),
            "y": position.get("y"),
            "font_size": kwargs.get("font_size", 48),
            "color": kwargs.get("color", "#FFFFFF"),
        })
        return _request_capcut_api(
            "/add_text",
            payload=payload,
            base_url=kwargs.get("base_url"),
            api_key=kwargs.get("api_key"),
            timeout=kwargs.get("timeout", 60),
        )


class CapCutAddEffectTool(BaseTool):
    name: str = "capcut_add_effect"
    description: str = "向剪映/CapCut草稿添加特效或转场"
    args_schema: ArgsSchema | None = AddEffectArgs

    def _run(self, **kwargs: Any) -> str:
        payload = _drop_none({
            "draft_id": kwargs.get("draft_id"),
            "effect_type": kwargs.get("effect_type"),
            "effect_name": kwargs.get("effect_type"),
            "start": kwargs.get("start_time", 0),
            "duration": kwargs.get("duration", 2),
            "intensity": kwargs.get("intensity", 0.8),
        })
        return _request_capcut_api(
            "/add_effect",
            payload=payload,
            base_url=kwargs.get("base_url"),
            api_key=kwargs.get("api_key"),
            timeout=kwargs.get("timeout", 60),
        )


class CapCutExportVideoTool(BaseTool):
    name: str = "capcut_export_video"
    description: str = "导出剪映/CapCut草稿为视频文件"
    args_schema: ArgsSchema | None = ExportVideoArgs

    def _run(self, **kwargs: Any) -> str:
        payload = _drop_none({
            "draft_id": kwargs.get("draft_id"),
            "format": kwargs.get("format", "mp4"),
            "quality": kwargs.get("quality", "high"),
            "fps": kwargs.get("fps", 30),
        })
        return _request_capcut_api(
            "/export_video",
            payload=payload,
            base_url=kwargs.get("base_url"),
            api_key=kwargs.get("api_key"),
            timeout=kwargs.get("timeout", 60),
        )


class CapCutRequestTool(BaseTool):
    name: str = "capcut_request"
    description: str = "向剪映小助手CapCutAPI服务发送自定义HTTP请求，适合调用新增或未封装端点"
    args_schema: ArgsSchema | None = RawRequestArgs

    def _run(self, **kwargs: Any) -> str:
        return _request_capcut_api(
            endpoint=kwargs.get("endpoint", ""),
            method=kwargs.get("method", "POST"),
            payload=kwargs.get("payload"),
            params=kwargs.get("params"),
            base_url=kwargs.get("base_url"),
            api_key=kwargs.get("api_key"),
            timeout=kwargs.get("timeout", 60),
        )


@add_attribute("args_schema", CreateDraftArgs)
def capcut_create_draft(**kwargs: Any) -> BaseTool:
    """返回创建剪映草稿工具"""
    return CapCutCreateDraftTool()


@add_attribute("args_schema", GenerateDraftArgs)
def capcut_generate_draft(**kwargs: Any) -> BaseTool:
    """返回一键生成剪映草稿工具"""
    return CapCutGenerateDraftTool()


@add_attribute("args_schema", AddVideoArgs)
def capcut_add_video(**kwargs: Any) -> BaseTool:
    """返回添加视频工具"""
    return CapCutAddVideoTool()


@add_attribute("args_schema", AddAudioArgs)
def capcut_add_audio(**kwargs: Any) -> BaseTool:
    """返回添加音频工具"""
    return CapCutAddAudioTool()


@add_attribute("args_schema", AddTextArgs)
def capcut_add_text(**kwargs: Any) -> BaseTool:
    """返回添加文字工具"""
    return CapCutAddTextTool()


@add_attribute("args_schema", AddEffectArgs)
def capcut_add_effect(**kwargs: Any) -> BaseTool:
    """返回添加特效工具"""
    return CapCutAddEffectTool()


@add_attribute("args_schema", ExportVideoArgs)
def capcut_export_video(**kwargs: Any) -> BaseTool:
    """返回导出视频工具"""
    return CapCutExportVideoTool()


@add_attribute("args_schema", RawRequestArgs)
def capcut_request(**kwargs: Any) -> BaseTool:
    """返回剪映小助手自定义请求工具"""
    return CapCutRequestTool()
