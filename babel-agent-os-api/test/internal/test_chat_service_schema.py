#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime

from internal.model.chat_service import ChatServiceConfigVersion
from internal.schema.chat_service_schema import GetPublishHistoriesWithPageResp


def test_publish_history_schema_allows_legacy_string_resource_lists():
    published_config = ChatServiceConfigVersion(
        version=1,
        model_config={"model": "qwen2.5"},
        dialog_round=3,
        preset_prompt="hello",
        prompt_reference={},
        tools=["legacy-tool-id"],
        workflows=["legacy-workflow-id"],
        datasets=["legacy-dataset-id"],
        retrieval_config={},
        long_term_memory={"enable": False},
        opening_statement="hi",
        opening_questions=["question"],
        speech_to_text={"enable": False},
        text_to_speech={"enable": False},
        suggested_after_answer={"enable": False},
        review_config={},
        created_at=datetime(2026, 7, 9, 12, 0, 0),
        updated_at=datetime(2026, 7, 9, 12, 0, 0),
    )
    published_config.resource_details = {
        "datasets": [{"id": "legacy-dataset-id", "name": "历史知识库"}],
        "tools": [{"id": "legacy-tool-id", "name": "历史工具"}],
        "workflows": [{"id": "legacy-workflow-id", "name": "历史工作流"}],
    }

    data = GetPublishHistoriesWithPageResp().dump(published_config)

    assert data["tools"] == ["legacy-tool-id"]
    assert data["workflows"] == ["legacy-workflow-id"]
    assert data["datasets"] == ["legacy-dataset-id"]
    assert data["resource_details"]["datasets"][0]["name"] == "历史知识库"
    assert data["resource_details"]["tools"][0]["name"] == "历史工具"
    assert data["resource_details"]["workflows"][0]["name"] == "历史工作流"
