#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/7/22 下午8:10
@Author  : Open Source Contributors
@File    : vector_database_service.py
"""
from dataclasses import dataclass, field
from uuid import UUID

from flask import current_app
from flask_weaviate import FlaskWeaviate
from injector import inject, singleton
from langchain_core.documents import Document as LCDocument
from langchain_core.vectorstores import VectorStore, VectorStoreRetriever

from internal.runtime import VectorProvider
from .embeddings_service import EmbeddingsService
from .vector_database import COLLECTION_NAME, VectorDatabase, VectorDatabaseFactory


@inject
@singleton
@dataclass
class VectorDatabaseService:
    """Vector database facade for Babel Agent OS business services."""

    weaviate: FlaskWeaviate
    embeddings_service: EmbeddingsService
    _database: VectorDatabase | None = field(default=None, init=False)
    _provider: str | None = field(default=None, init=False)
    _path: str | None = field(default=None, init=False)

    @property
    def database(self) -> VectorDatabase:
        provider = current_app.config.get("BABEL_AGENT_OS_VECTOR_PROVIDER", VectorProvider.WEAVIATE.value)
        path = current_app.config.get("BABEL_AGENT_OS_QDRANT_PATH") if provider == VectorProvider.QDRANT.value else None
        if self._database is None or self._provider != provider or self._path != path:
            if self._database is not None:
                self._database.close()
            self._database = VectorDatabaseFactory.create(
                provider=provider,
                embeddings_service=self.embeddings_service,
                weaviate=self.weaviate,
            )
            self._provider = provider
            self._path = path
        return self._database

    @property
    def vector_store(self) -> VectorStore:
        return self.database.vector_store

    def get_retriever(self) -> VectorStoreRetriever:
        return self.database.get_retriever()

    def semantic_search(
            self,
            query: str,
            dataset_ids: list[UUID],
            k: int = 4,
            score_threshold: float = 0,
            **search_kwargs,
    ) -> list[LCDocument]:
        return self.database.semantic_search(
            query=query,
            dataset_ids=dataset_ids,
            k=k,
            score_threshold=score_threshold,
            **search_kwargs,
        )

    def update_document_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self.database.update_document_enabled(node_id, enabled)

    def update_segment_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self.database.update_segment_enabled(node_id, enabled)

    def update_segment_content(self, node_id: UUID | str, content: str) -> None:
        self.database.update_segment_content(node_id, content)

    def delete_by_node_id(self, node_id: UUID | str) -> None:
        self.database.delete_by_node_id(node_id)

    def delete_by_document_id(self, document_id: UUID) -> None:
        self.database.delete_by_document_id(document_id)

    def delete_by_dataset_id(self, dataset_id: UUID) -> None:
        self.database.delete_by_dataset_id(dataset_id)

    def close(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None
            self._provider = None
            self._path = None
