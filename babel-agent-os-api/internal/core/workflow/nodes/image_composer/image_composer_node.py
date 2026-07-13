import base64
import io
import time
from typing import Any, Optional

import requests
from langchain_core.runnables import RunnableConfig
from PIL import Image, ImageColor, ImageDraw, ImageFont

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .image_composer_entity import ImageComposerNodeData


class ImageComposerNode(BaseNode):
    """图片排版画板节点。"""

    node_data: ImageComposerNodeData

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        start_at = time.perf_counter()
        inputs_dict = extract_variables_from_state(self.node_data.inputs, state)
        image_data_url = self._render_project(self.node_data.project or {}, inputs_dict)
        outputs = {
            "data": {
                "name": f"{self.node_data.title or 'image_composer'}.png",
                "mime_type": "image/png",
                "data": image_data_url,
            }
        }
        return {
            "node_results": [
                NodeResult(
                    node_data=self.node_data,
                    status=NodeStatus.SUCCEEDED,
                    inputs=inputs_dict,
                    outputs=outputs,
                    latency=(time.perf_counter() - start_at),
                )
            ]
        }

    def _render_project(self, project: dict[str, Any], inputs: dict[str, Any]) -> str:
        width = int(project.get("width") or 720)
        height = int(project.get("height") or 1280)
        background = self._parse_color(project.get("background") or "#050505")
        image = Image.new("RGBA", (width, height), background)
        draw = ImageDraw.Draw(image)

        element_by_id = {
            element.get("id"): element
            for element in project.get("elements", [])
            if element.get("id")
        }
        canvas_objects = (project.get("canvas") or {}).get("objects", [])
        for item in canvas_objects:
            role = item.get("composerRole")
            element = element_by_id.get(item.get("composerId"), {})
            if role == "image" or element.get("role") == "image":
                self._draw_image(image, item, element, inputs)
            elif item.get("type") == "textbox" or role == "text":
                self._draw_text(draw, item, element, inputs)
            elif item.get("type") == "rect":
                self._draw_rect(draw, item)

        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="PNG", optimize=True)
        encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{encoded}"

    def _draw_rect(self, draw: ImageDraw.ImageDraw, item: dict[str, Any]) -> None:
        left = float(item.get("left") or 0)
        top = float(item.get("top") or 0)
        width = float(item.get("width") or 0) * float(item.get("scaleX") or 1)
        height = float(item.get("height") or 0) * float(item.get("scaleY") or 1)
        fill = self._parse_color(item.get("fill") or "#FFFFFF", float(item.get("opacity") or 1))
        draw.rounded_rectangle(
            [left, top, left + width, top + height],
            radius=int(item.get("rx") or item.get("ry") or 0),
            fill=fill,
        )

    def _draw_text(
            self,
            draw: ImageDraw.ImageDraw,
            item: dict[str, Any],
            element: dict[str, Any],
            inputs: dict[str, Any],
    ) -> None:
        binding_name = element.get("name") or item.get("composerName") or ""
        text = inputs.get(binding_name)
        if text is None or text == "":
            text = element.get("fallback") or item.get("fallback") or item.get("text") or ""
        text = str(text)
        left = int(float(item.get("left") or 0))
        top = int(float(item.get("top") or 0))
        box_width = int(float(item.get("width") or 360) * float(item.get("scaleX") or 1))
        font_size = int(float(item.get("fontSize") or 32) * float(item.get("scaleY") or 1))
        font = self._load_font(font_size, bool(item.get("fontWeight") in {"700", 700, "bold"}))
        fill = self._parse_color(item.get("fill") or "#111827", float(item.get("opacity") or 1))
        lines = self._wrap_text(text, font, box_width)
        line_height = int(font_size * 1.25)
        draw.multiline_text(
            (left, top),
            "\n".join(lines),
            fill=fill,
            font=font,
            spacing=max(2, int(line_height - font_size)),
        )

    def _draw_image(
            self,
            target: Image.Image,
            item: dict[str, Any],
            element: dict[str, Any],
            inputs: dict[str, Any],
    ) -> None:
        if item.get("type") == "rect":
            draw = ImageDraw.Draw(target)
            self._draw_rect(draw, item)

        binding_name = element.get("name") or item.get("composerName") or ""
        source = inputs.get(binding_name) or element.get("fallback") or item.get("src") or item.get("fallback")
        source_image = self._load_image(source)
        if source_image is None:
            return

        left = int(float(item.get("left") or 0))
        top = int(float(item.get("top") or 0))
        width = int(float(item.get("width") or source_image.width) * float(item.get("scaleX") or 1))
        height = int(float(item.get("height") or source_image.height) * float(item.get("scaleY") or 1))
        if width <= 0 or height <= 0:
            return
        source_image = source_image.convert("RGBA")
        source_image.thumbnail((width, height), Image.Resampling.LANCZOS)
        paste_left = left + max(0, (width - source_image.width) // 2)
        paste_top = top + max(0, (height - source_image.height) // 2)
        target.alpha_composite(source_image, (paste_left, paste_top))

    def _load_image(self, source: Any) -> Image.Image | None:
        if isinstance(source, list):
            source = source[0] if source else None
        if isinstance(source, dict):
            source = (
                source.get("data")
                or source.get("url")
                or source.get("image_url")
                or source.get("file_url")
                or source.get("path")
                or source.get("file_path")
            )
        if not source or not isinstance(source, str):
            return None
        try:
            if source.startswith("data:image"):
                payload = source.split(",", 1)[1]
                return Image.open(io.BytesIO(base64.b64decode(payload)))
            if source.startswith(("http://", "https://")):
                response = requests.get(source, timeout=10)
                response.raise_for_status()
                return Image.open(io.BytesIO(response.content))
            return Image.open(source)
        except Exception:
            return None

    def _load_font(self, size: int, bold: bool = False) -> ImageFont.ImageFont:
        candidates = [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        for path in candidates:
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
        return ImageFont.load_default()

    def _wrap_text(self, text: str, font: ImageFont.ImageFont, width: int) -> list[str]:
        if width <= 0:
            return [text]
        lines: list[str] = []
        for paragraph in text.splitlines() or [""]:
            line = ""
            for char in paragraph:
                candidate = f"{line}{char}"
                if font.getlength(candidate) <= width or not line:
                    line = candidate
                else:
                    lines.append(line)
                    line = char
            lines.append(line)
        return lines

    def _parse_color(self, value: str, opacity: float = 1) -> tuple[int, int, int, int]:
        try:
            r, g, b = ImageColor.getrgb(value)
        except Exception:
            r, g, b = (255, 255, 255)
        return r, g, b, int(max(0, min(opacity, 1)) * 255)
