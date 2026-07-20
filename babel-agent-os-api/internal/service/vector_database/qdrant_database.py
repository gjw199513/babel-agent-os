#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""LlamaIndex Qdrant adapter."""

from dataclasses import dataclass, field
import json
from pathlib import Path
from uuid import UUID

from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient, models

from internal.service.embeddings_service import EmbeddingsService
from .base import COLLECTION_NAME, VectorDatabase


@dataclass
class QdrantVectorDatabase(VectorDatabase):
    embeddings_service: EmbeddingsService
    path: str
    _client: QdrantClient | None = field(default=None, init=False)
    _vector_store: QdrantVectorStore | None = field(default=None, init=False)

    def __post_init__(self):
        super().__init__(self.embeddings_service)

    @property
    def vector_store(self) -> QdrantVectorStore:
        if self._vector_store is None:
            self._vector_store = QdrantVectorStore(
                client=self.client,
                collection_name=COLLECTION_NAME,
                text_key="text",
                dense_vector_name="text-dense",
                flat_metadata=True,
            )
        return self._vector_store

    @property
    def client(self) -> QdrantClient:
        if self._client is None:
            qdrant_path = Path(self.path)
            qdrant_path.mkdir(parents=True, exist_ok=True)
            self._client = QdrantClient(path=str(qdrant_path))
        return self._client

    def update_node_metadata(self, node_id: UUID | str, values: dict) -> None:
        if not self.client.collection_exists(COLLECTION_NAME):
            return
        payload: dict = dict(values)
        # LlamaIndex rebuilds TextNode metadata from ``_node_content``.  Keep
        # that serialized copy in sync with the flat payload so enable/disable
        # mutations are visible to subsequent queries in local and server
        # Qdrant alike.
        points = self.client.retrieve(
            collection_name=COLLECTION_NAME,
            ids=[str(node_id)],
            with_payload=True,
            with_vectors=False,
        )
        if points:
            current_payload = dict(points[0].payload or {})
            node_content = current_payload.get("_node_content")
            if isinstance(node_content, str):
                try:
                    serialized_node = json.loads(node_content)
                    metadata = serialized_node.setdefault("metadata", {})
                    metadata.update(values)
                    current_payload["_node_content"] = json.dumps(
                        serialized_node,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                except (TypeError, ValueError):
                    pass
            current_payload.update(payload)
            payload = current_payload
        self.client.set_payload(
            collection_name=COLLECTION_NAME,
            payload=payload,
            points=[str(node_id)],
        )

    def delete_by_node_id(self, node_id: UUID | str) -> None:
        if not self.client.collection_exists(COLLECTION_NAME):
            return
        self.client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=models.PointIdsList(points=[str(node_id)]),
        )

    def delete_by_document_id(self, document_id: UUID) -> None:
        self._delete_by_metadata("document_id", str(document_id))

    def delete_by_dataset_id(self, dataset_id: UUID) -> None:
        self._delete_by_metadata("dataset_id", str(dataset_id))

    def clear(self) -> None:
        for collection_name in (COLLECTION_NAME, "Dataset"):
            if self.client.collection_exists(collection_name):
                self.client.delete_collection(collection_name)
        self._vector_store = None

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None
            self._vector_store = None

    def _delete_by_metadata(self, field: str, value: str) -> None:
        if not self.client.collection_exists(COLLECTION_NAME):
            return
        self.client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key=field,
                            match=models.MatchValue(value=value),
                        )
                    ]
                )
            ),
        )
