#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Semantic retrieval facade for the LlamaIndex vector adapter."""

from dataclasses import dataclass
from uuid import UUID

from internal.core.rag.entities import RetrievalHit
from internal.service.vector_database_service import VectorDatabaseService


@dataclass
class SemanticRetriever:
    dataset_ids: list[UUID]
    vector_database_service: VectorDatabaseService
    account_id: UUID | None = None

    def search(self, query: str, k: int = 4, score_threshold: float = 0) -> list[RetrievalHit]:
        return self.vector_database_service.semantic_search(
            query=query,
            dataset_ids=self.dataset_ids,
            k=k,
            score_threshold=score_threshold,
            account_id=self.account_id,
        )
