#!/usr/bin/env python
# -*- coding: utf-8 -*-
from internal.service.prompt_service import build_markdown_diff, parse_markdown_sections


def test_parse_markdown_sections_uses_heading_blocks():
    sections = parse_markdown_sections("# 角色\n你是助手\n\n## 输出\nMarkdown")

    assert [section["title"] for section in sections] == ["角色", "输出"]
    assert sections[0]["level"] == 1
    assert "你是助手" in sections[0]["content"]


def test_build_markdown_diff_marks_structural_blocks():
    before = "# 角色\n你是助手\n\n## 输出\nMarkdown"
    after = "# 角色\n你是课程助手\n\n## 约束\n不要编造\n\n## 输出\nMarkdown"

    diff = build_markdown_diff(before, after)
    statuses = {block["title"]: block["status"] for block in diff["blocks"]}

    assert statuses["角色"] == "modified"
    assert statuses["约束"] == "added"
    assert statuses["输出"] == "unchanged"
    assert diff["summary"]["modified"] == 1
    assert diff["summary"]["added"] == 1
