#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Executable implementations emitted by the Spec-to-Graph compiler.

The functions in this module return source code for workflow ``code`` nodes.
Every generated program follows the runtime contract: one top-level
``main(params)`` function and a dictionary result.
"""

from __future__ import annotations

import ast
import json
import re
from typing import Any


FORBIDDEN_CODE_MARKERS = ("TODO", "NotImplemented", "伪代码", "占位")


def validate_code_implementation(code: str) -> list[str]:
    """Return blocking validation errors for a generated code-node program."""
    errors: list[str] = []
    if any(marker.lower() in code.lower() for marker in FORBIDDEN_CODE_MARKERS):
        errors.append("代码包含占位或未实现标记")
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [f"代码语法错误：{exc.msg}"]
    top_level = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    main_functions = [node for node in top_level if node.name == "main"]
    if len(main_functions) != 1 or len(top_level) != 1:
        errors.append("代码必须且只能声明一个顶层 main 函数")
        return errors
    main = main_functions[0]
    if len(main.args.args) != 1 or main.args.args[0].arg != "params":
        errors.append("main 必须只接收 params 参数")
    if any(isinstance(node, ast.Pass) for node in ast.walk(main)):
        errors.append("代码不能包含 pass")
    if not any(isinstance(node, ast.Return) for node in ast.walk(main)):
        errors.append("main 必须返回字典结果")
    return errors


def word_parse_code() -> str:
    return """def main(params):
    import base64
    import io
    import os
    import tempfile
    import urllib.request
    from docx import Document

    source = params.get("input") or params.get("file")
    if not source:
        raise ValueError("请上传 Word DOCX 文件")

    cleanup_path = ""
    if isinstance(source, dict):
        source_name = str(source.get("name") or source.get("filename") or source.get("key") or "source.docx")
        file_key = source.get("key") or source.get("file_key")
        if file_key:
            suffix = os.path.splitext(source_name)[1] or ".docx"
            handle = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
            handle.close()
            cleanup_path = handle.name
            from internal.service.storage import get_runtime_storage_service
            get_runtime_storage_service().download_file(str(file_key), cleanup_path)
            source = cleanup_path
        else:
            source = source.get("path") or source.get("url") or source.get("data") or source.get("content")
            source_name = os.path.basename(str(source or "source.docx"))
    else:
        source_name = os.path.basename(str(source)) if isinstance(source, (str, os.PathLike)) else "source.docx"
    if isinstance(source, str) and source.startswith("data:"):
        source = base64.b64decode(source.split(",", 1)[1])
    if isinstance(source, str) and source.startswith(("http://", "https://")):
        with urllib.request.urlopen(source, timeout=30) as response:
            source = response.read()
    if isinstance(source, (bytes, bytearray)):
        handle = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
        handle.write(bytes(source))
        handle.close()
        cleanup_path = handle.name
        source = cleanup_path
    if not isinstance(source, (str, os.PathLike)):
        raise ValueError("Word 输入必须是文件路径、URL、base64 或字节内容")
    if str(source).lower().endswith(".doc"):
        raise ValueError("当前 Word 转 Markdown 流程仅支持 DOCX；请在 Word 中另存为 .docx 后重试")

    try:
        document = Document(source)
        blocks = []
        for paragraph in document.paragraphs:
            text = paragraph.text.strip()
            if not text:
                continue
            style = paragraph.style.name if paragraph.style else ""
            heading_level = 0
            match = __import__("re").search(r"(?:Heading|标题)\\s*([1-6])", style, __import__("re").IGNORECASE)
            if match:
                heading_level = int(match.group(1))
            blocks.append({"type": "paragraph", "text": text, "style": style, "heading_level": heading_level})

        for table in document.tables:
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            if rows:
                blocks.append({"type": "table", "rows": rows})

        images = []
        for relationship in document.part.rels.values():
            if "image" not in relationship.reltype:
                continue
            part = relationship.target_part
            filename = os.path.basename(str(part.partname))
            images.append({
                "filename": filename,
                "content_type": part.content_type,
                "base64": base64.b64encode(part.blob).decode("ascii"),
            })

        headers = []
        footers = []
        for section in document.sections:
            headers.extend(p.text.strip() for p in section.header.paragraphs if p.text.strip())
            footers.extend(p.text.strip() for p in section.footer.paragraphs if p.text.strip())

        return {"output": {
            "source_name": source_name,
            "blocks": blocks,
            "images": images,
            "headers": list(dict.fromkeys(headers)),
            "footers": list(dict.fromkeys(footers)),
        }}
    finally:
        if cleanup_path and os.path.exists(cleanup_path):
            os.unlink(cleanup_path)
"""


def header_footer_code(policy: str) -> str:
    policy_literal = json.dumps(
        policy or "删除 Word 页眉和页脚区域，正文保持不变", ensure_ascii=False
    )
    return f"""def main(params):
    document = params.get("input")
    if not isinstance(document, dict):
        raise ValueError("页眉页脚处理需要上游 Word 解析结果")
    result = dict(document)
    policy = {policy_literal}
    if "人工" in policy:
        result["header_footer_review"] = {{
            "headers": list(result.get("headers") or []),
            "footers": list(result.get("footers") or []),
            "required": True,
        }}
    elif "保留" not in policy:
        result["headers"] = []
        result["footers"] = []
    result["header_footer_policy"] = policy
    return {{"output": result}}
"""


def word_render_code(heading_mapping: str, image_policy: str, delivery: str) -> str:
    heading_literal = json.dumps(
        heading_mapping or "Word 标题 1-6 对应 Markdown # 到 ######", ensure_ascii=False
    )
    image_literal = json.dumps(
        image_policy or "保存到同级 images 目录并使用相对路径", ensure_ascii=False
    )
    delivery_literal = json.dumps(
        delivery or "返回 Markdown 文本和图片清单", ensure_ascii=False
    )
    return f"""def main(params):
    document = params.get("input")
    if not isinstance(document, dict):
        raise ValueError("Markdown 渲染需要上游 Word 解析结果")
    import base64
    import os
    import re
    import uuid
    from internal.service.storage import get_runtime_storage_service

    heading_mapping = {heading_literal}
    image_policy = {image_literal}
    delivery = {delivery_literal}
    lines = []
    for block in document.get("blocks") or []:
        if block.get("type") == "paragraph":
            text = str(block.get("text") or "").strip()
            if not text:
                continue
            level = int(block.get("heading_level") or 0)
            lines.append(("#" * max(1, min(level, 6)) + " " + text) if level else text)
        elif block.get("type") == "table":
            rows = block.get("rows") or []
            if not rows:
                continue
            width = max(len(row) for row in rows)
            normalized = [list(row) + [""] * (width - len(row)) for row in rows]
            table_lines = [
                "| " + " | ".join(normalized[0]) + " |",
                "| " + " | ".join(["---"] * width) + " |",
                *("| " + " | ".join(row) + " |" for row in normalized[1:]),
            ]
            # A table must stay one Markdown block: blank lines between its
            # rows make common renderers terminate the table early.
            lines.append("\\n".join(table_lines))
    storage = get_runtime_storage_service()
    source_name = str(document.get("source_name") or "document.docx")
    source_stem = os.path.splitext(os.path.basename(source_name))[0] or "document"
    safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "-", source_stem).strip("-") or "document"
    artifact_prefix = f"workflow-outputs/word-to-markdown/{{safe_stem}}-{{uuid.uuid4().hex[:12]}}"
    images = []
    for index, image in enumerate(document.get("images") or [], start=1):
        filename = os.path.basename(str(image.get("filename") or f"image-{{index}}.bin"))
        relative_path = f"images/{{filename}}"
        encoded = image.get("base64")
        if not isinstance(encoded, str) or not encoded:
            raise ValueError(f"图片{{index}}缺少可保存的二进制内容")
        image_key = f"{{artifact_prefix}}/{{relative_path}}"
        image_url = storage.put_bytes(
            image_key,
            base64.b64decode(encoded),
            image.get("content_type") or "application/octet-stream",
        )
        images.append({{
            "filename": filename,
            "path": relative_path,
            "key": image_key,
            "url": image_url,
            "content_type": image.get("content_type") or "application/octet-stream",
        }})
        if "不单独" not in image_policy:
            lines.append(f"![图片{{index}}]({{relative_path}})")
    markdown = "\\n\\n".join(lines).strip() + "\\n"
    markdown_key = f"{{artifact_prefix}}/{{safe_stem}}.md"
    markdown_url = storage.put_bytes(markdown_key, markdown.encode("utf-8"), "text/markdown; charset=utf-8")
    return {{"output": {{
        "markdown": markdown,
        "markdown_file": {{"name": f"{{safe_stem}}.md", "key": markdown_key, "url": markdown_url}},
        "images": images,
        "delivery": delivery,
        "heading_mapping": heading_mapping,
    }}}}
"""


def json_transform_code(step: str) -> str:
    step_literal = json.dumps(step, ensure_ascii=False)
    return f"""def main(params):
    import json

    value = params.get("input")
    if isinstance(value, str):
        stripped = value.strip()
        try:
            value = json.loads(stripped)
        except json.JSONDecodeError:
            value = {{"text": stripped}}

    def clean(item):
        if isinstance(item, dict):
            return {{key: clean(val) for key, val in item.items() if val not in (None, "", [], {{}})}}
        if isinstance(item, list):
            return [clean(val) for val in item if val not in (None, "", [], {{}})]
        return item

    result = clean(value)
    return {{"output": result, "json": json.dumps(result, ensure_ascii=False), "operation": {step_literal}}}
"""


def loop_candidate_code(step: str) -> str:
    """A deterministic local loop-body fallback used before a specialised tool exists."""
    step_literal = json.dumps(step, ensure_ascii=False)
    return f"""def main(params):
    source = params.get("previous")
    index = int(params.get("index") or 0)
    candidate_value = source if source is not None else params.get("item", params.get("seed", ""))
    candidate = {{
        "candidate": candidate_value,
        "score": index,
        "iteration": index + 1,
        "operation": {step_literal},
    }}
    return {{
        **candidate,
        "output": candidate,
    }}
"""


def document_extract_code() -> str:
    return """def main(params):
    import base64
    import os
    import tempfile
    import urllib.request
    from unstructured.partition.auto import partition

    source = params.get("input") or params.get("file")
    if isinstance(source, dict):
        source = source.get("path") or source.get("url") or source.get("data") or source.get("content")
    cleanup_path = ""
    if isinstance(source, str) and source.startswith("data:"):
        source = base64.b64decode(source.split(",", 1)[1])
    if isinstance(source, str) and source.startswith(("http://", "https://")):
        with urllib.request.urlopen(source, timeout=30) as response:
            source = response.read()
    if isinstance(source, (bytes, bytearray)):
        handle = tempfile.NamedTemporaryFile(delete=False)
        handle.write(bytes(source))
        handle.close()
        cleanup_path = handle.name
        source = cleanup_path
    if not isinstance(source, (str, os.PathLike)):
        raise ValueError("文档输入必须是文件路径、URL、base64 或字节内容")
    try:
        elements = partition(filename=str(source))
        content = "\\n\\n".join(str(element) for element in elements if str(element).strip())
        return {"output": content, "contents": content}
    finally:
        if cleanup_path and os.path.exists(cleanup_path):
            os.unlink(cleanup_path)
"""


def passthrough_join_code(input_names: list[str]) -> str:
    names_literal = json.dumps(input_names, ensure_ascii=False)
    return f"""def main(params):
    names = {names_literal}
    return {{"output": {{name: params.get(name) for name in names}}}}
"""


def implementation_dependencies(code: str) -> list[str]:
    dependencies = []
    if re.search(r"\bfrom docx\b|\bimport docx\b", code):
        dependencies.append("python-docx")
    if "unstructured" in code:
        dependencies.append("unstructured")
    return dependencies


def code_implementation(
    code: str, *, input_type: str = "object", output_type: str = "object"
) -> dict[str, Any]:
    errors = validate_code_implementation(code)
    if errors:
        raise ValueError("；".join(errors))
    return {
        "type": "code",
        "code": code,
        "dependencies": implementation_dependencies(code),
        "input_type": input_type,
        "output_type": output_type,
    }
