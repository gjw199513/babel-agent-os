#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/09/19 13:39
@Author  : opensource@example.invalid
@File    : semantic_retriever.py
"""
from typing import List
from uuid import UUID

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document as LCDocument
from pydantic import ConfigDict, Field
from langchain_core.retrievers import BaseRetriever

from internal.service.vector_database_service import VectorDatabaseService


class SemanticRetriever(BaseRetriever):
    """相似性检索器/向量检索器"""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    dataset_ids: list[UUID]
    vector_database_service: VectorDatabaseService
    search_kwargs: dict = Field(default_factory=dict)

    def _get_relevant_documents(
            self, query: str, *, run_manager: CallbackManagerForRetrieverRun,
    ) -> List[LCDocument]:
        """根据传递的query执行相似性检索"""
        # 1.提取最大搜索条件k，默认值为4
        search_kwargs = dict(self.search_kwargs)
        k = search_kwargs.pop("k", 4)
        score_threshold = search_kwargs.pop("score_threshold", 0)

        # 2.执行相似性检索并获取得分信息
        return self.vector_database_service.semantic_search(
            query=query,
            dataset_ids=self.dataset_ids,
            k=k,
            score_threshold=score_threshold,
            **search_kwargs,
        )
