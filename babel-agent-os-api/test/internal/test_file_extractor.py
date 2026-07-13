#!/usr/bin/env python
# -*- coding: utf-8 -*-
from internal.core.file_extractor import FileExtractor


def test_markdown_file_uses_plain_text_loader(tmp_path):
    markdown_path = tmp_path / "agentos.md"
    markdown_path.write_text(
        "# AgentOS\n\nLocal markdown parsing should not require external NLP models.\n",
        encoding="utf-8",
    )

    documents = FileExtractor.load_from_file(str(markdown_path), is_unstructured=True)

    assert len(documents) == 1
    assert "Local markdown parsing" in documents[0].page_content
