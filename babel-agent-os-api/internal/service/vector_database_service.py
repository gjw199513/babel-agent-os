#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Application facade for the LlamaIndex-backed vector database adapters."""

from dataclasses import dataclass, field
from typing import Iterable
from uuid import UUID

from flask import current_app
from flask_weaviate import FlaskWeaviate
from injector import inject, singleton

from internal.core.rag.entities import KnowledgeNode, RetrievalHit
from internal.runtime import VectorProvider
from .embeddings_service import EmbeddingsService
from .vector_database import VectorDatabase, VectorDatabaseFactory


@inject
@singleton
@dataclass
class VectorDatabaseService:
    """Vector database facade owning Babel Agent OS filtering and lifecycle semantics."""

    weaviate: FlaskWeaviate
    embeddings_service: EmbeddingsService
    _database: VectorDatabase | None = field(default=None, init=False)
    _provider: str | None = field(default=None, init=False)
    _path: str | None = field(default=None, init=False)

    @property
    def database(self) -> VectorDatabase:
        provider = current_app.config.get(
            "BABEL_AGENT_OS_VECTOR_PROVIDER", VectorProvider.WEAVIATE.value
        )
        path = (
            current_app.config.get("BABEL_AGENT_OS_QDRANT_PATH")
            if provider == VectorProvider.QDRANT.value
            else None
        )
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

    def add_nodes(self, nodes: Iterable[KnowledgeNode]) -> list[str]:
        return self.database.add_nodes(nodes)

    def semantic_search(
        self,
        query: str,
        dataset_ids: list[UUID],
        k: int = 4,
        score_threshold: float = 0,
        account_id: UUID | None = None,
        **search_kwargs,
    ) -> list[RetrievalHit]:
        return self.database.semantic_search(
            query=query,
            dataset_ids=dataset_ids,
            k=k,
            score_threshold=score_threshold,
            account_id=account_id,
            **search_kwargs,
        )

    @property
    def collection_name(self) -> str:
        from .vector_database.base import COLLECTION_NAME

        return COLLECTION_NAME

    def update_document_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self.database.update_document_enabled(node_id, enabled)

    def update_segment_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self.database.update_segment_enabled(node_id, enabled)

    def update_segment_content(
        self,
        node_id: UUID | str,
        content: str,
        metadata: dict | None = None,
    ) -> None:
        self.database.update_segment_content(node_id, content, metadata)

    def delete_by_node_id(self, node_id: UUID | str) -> None:
        self.database.delete_by_node_id(node_id)

    def delete_by_document_id(self, document_id: UUID) -> None:
        self.database.delete_by_document_id(document_id)

    def delete_by_dataset_id(self, dataset_id: UUID) -> None:
        self.database.delete_by_dataset_id(dataset_id)

    def clear(self) -> None:
        self.database.clear()

    def close(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None
            self._provider = None
            self._path = None
