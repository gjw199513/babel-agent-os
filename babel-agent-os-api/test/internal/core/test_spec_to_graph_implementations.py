#!/usr/bin/env python
# -*- coding: utf-8 -*-
from io import BytesIO

from docx import Document
from flask import Flask

from internal.core.agentos.spec_to_graph_implementations import header_footer_code
from internal.core.agentos.spec_to_graph_implementations import (
    validate_code_implementation,
)
from internal.core.agentos.spec_to_graph_implementations import word_parse_code
from internal.core.agentos.spec_to_graph_implementations import word_render_code


def _run(code: str, params: dict):
    namespace = {}
    exec(code, namespace)  # noqa: S102 - executes compiler-owned workflow source in a unit test
    return namespace["main"](params)


def test_word_to_markdown_implementations_execute_end_to_end(tmp_path):
    document = Document()
    section = document.sections[0]
    section.header.paragraphs[0].text = "内部页眉"
    section.footer.paragraphs[0].text = "第 1 页"
    document.add_heading("交付说明", level=1)
    document.add_paragraph("这是需要保留的正式正文。")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "字段"
    table.cell(0, 1).text = "内容"
    table.cell(1, 0).text = "状态"
    table.cell(1, 1).text = "完成"
    buffer = BytesIO()
    document.save(buffer)

    programs = [
        word_parse_code(),
        header_footer_code("删除全部 Word 页眉页脚区域，正文保持不变。"),
        word_render_code("标准映射", "同级 images 目录", "Markdown 文本和图片清单"),
    ]
    assert all(validate_code_implementation(program) == [] for program in programs)

    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_STORAGE_PROVIDER"] = "local"
    app.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"] = str(tmp_path / "files")
    app.add_url_rule(
        "/upload-files/local/<path:key>",
        endpoint="static_local_file",
        view_func=lambda key: key,
    )
    with app.app_context():
        parsed = _run(programs[0], {"input": buffer.getvalue()})["output"]
        assert parsed["headers"] == ["内部页眉"]
        assert parsed["footers"] == ["第 1 页"]
        cleaned = _run(programs[1], {"input": parsed})["output"]
        assert cleaned["headers"] == []
        assert cleaned["footers"] == []
        rendered = _run(programs[2], {"input": cleaned})["output"]
    assert "# 交付说明" in rendered["markdown"]
    assert "这是需要保留的正式正文。" in rendered["markdown"]
    assert "| 字段 | 内容 |" in rendered["markdown"]
    assert "| 字段 | 内容 |\n| --- | --- |\n| 状态 | 完成 |" in rendered["markdown"]
    assert "内部页眉" not in rendered["markdown"]
    assert (tmp_path / "files" / rendered["markdown_file"]["key"]).is_file()
