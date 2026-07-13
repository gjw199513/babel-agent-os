#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID

from langchain_core.documents import Document as LCDocument
from langchain_core.vectorstores import VectorStore
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient, models

from internal.service.embeddings_service import EmbeddingsService
from .base import COLLECTION_NAME, VectorDatabase


@dataclass
class QdrantVectorDatabase(VectorDatabase):
    embeddings_service: EmbeddingsService
    path: str
    _client: QdrantClient | None = field(default=None, init=False)
    _vector_store: QdrantVectorStore | None = field(default=None, init=False)

    @property
    def vector_store(self) -> VectorStore:
        if self._vector_store is None:
            self._ensure_collection()
            self._vector_store = QdrantVectorStore(
                client=self.client,
                collection_name=COLLECTION_NAME,
                embedding=self.embeddings_service.cache_backed_embeddings,
                content_payload_key="page_content",
                metadata_payload_key="metadata",
            )
        return self._vector_store

    @property
    def client(self) -> QdrantClient:
        if self._client is None:
            qdrant_path = Path(self.path)
            qdrant_path.mkdir(parents=True, exist_ok=True)
            self._client = QdrantClient(path=str(qdrant_path))
        return self._client

    def semantic_search(
            self,
            query: str,
            dataset_ids: list[UUID],
            k: int = 4,
            score_threshold: float = 0,
            **search_kwargs,
    ) -> list[LCDocument]:
        qdrant_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="metadata.dataset_id",
                    match=models.MatchAny(any=[str(dataset_id) for dataset_id in dataset_ids]),
                ),
                models.FieldCondition(
                    key="metadata.document_enabled",
                    match=models.MatchValue(value=True),
                ),
                models.FieldCondition(
                    key="metadata.segment_enabled",
                    match=models.MatchValue(value=True),
                ),
            ]
        )
        result = self.vector_store.similarity_search_with_relevance_scores(
            query=query,
            k=k,
            filter=qdrant_filter,
            score_threshold=score_threshold or None,
            **search_kwargs,
        )
        return self._with_scores(result)

    def update_document_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self._update_metadata(node_id, {"document_enabled": enabled})

    def update_segment_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self._update_metadata(node_id, {"segment_enabled": enabled})

    def update_segment_content(self, node_id: UUID | str, content: str) -> None:
        if not self._collection_exists():
            return
        self.client.set_payload(
            collection_name=COLLECTION_NAME,
            payload={"page_content": content},
            points=[str(node_id)],
        )
        self.client.update_vectors(
            collection_name=COLLECTION_NAME,
            points=[
                models.PointVectors(
                    id=str(node_id),
                    vector=self.embeddings_service.embeddings.embed_query(content),
                )
            ],
        )

    def delete_by_node_id(self, node_id: UUID | str) -> None:
        if not self._collection_exists():
            return
        self.client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=models.PointIdsList(points=[str(node_id)]),
        )

    def delete_by_document_id(self, document_id: UUID) -> None:
        self._delete_by_metadata("document_id", str(document_id))

    def delete_by_dataset_id(self, dataset_id: UUID) -> None:
        self._delete_by_metadata("dataset_id", str(dataset_id))

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None
            self._vector_store = None

    def _ensure_collection(self) -> None:
        if self._collection_exists():
            return
        dimension = len(self.embeddings_service.cache_backed_embeddings.embed_query("dimension probe"))
        self.client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE),
        )

    def _collection_exists(self) -> bool:
        return self.client.collection_exists(COLLECTION_NAME)

    def _update_metadata(self, node_id: UUID | str, values: dict) -> None:
        if not self._collection_exists():
            return
        points = self.client.retrieve(COLLECTION_NAME, ids=[str(node_id)])
        metadata = {}
        if points:
            metadata = dict((points[0].payload or {}).get("metadata") or {})
        metadata.update(values)
        self.client.set_payload(
            collection_name=COLLECTION_NAME,
            payload={"metadata": metadata},
            points=[str(node_id)],
        )

    def _delete_by_metadata(self, field: str, value: str) -> None:
        if not self._collection_exists():
            return
        self.client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=models.FilterSelector(
                filter=models.Filter(must=[
                    models.FieldCondition(
                        key=f"metadata.{field}",
                        match=models.MatchValue(value=value),
                    )
                ])
            ),
        )

    @staticmethod
    def _with_scores(result) -> list[LCDocument]:
        if not result:
            return []
        documents, scores = zip(*result)
        for document, score in zip(documents, scores):
            document.metadata["score"] = score
        return list(documents)
