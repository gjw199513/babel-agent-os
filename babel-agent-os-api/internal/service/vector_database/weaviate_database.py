#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""LlamaIndex Weaviate adapter."""

from dataclasses import dataclass
from uuid import UUID

from flask_weaviate import FlaskWeaviate
from llama_index.vector_stores.weaviate import WeaviateVectorStore
from weaviate.classes.query import Filter

from internal.service.embeddings_service import EmbeddingsService
from .base import COLLECTION_NAME, VectorDatabase


@dataclass
class WeaviateVectorDatabase(VectorDatabase):
    weaviate: FlaskWeaviate
    embeddings_service: EmbeddingsService

    def __post_init__(self):
        super().__init__(self.embeddings_service)

    @property
    def vector_store(self) -> WeaviateVectorStore:
        return WeaviateVectorStore(
            weaviate_client=self.weaviate.client,
            index_name=COLLECTION_NAME,
            text_key="text",
        )

    def update_node_metadata(self, node_id: UUID | str, values: dict) -> None:
        self._collection.data.update(uuid=str(node_id), properties=values)

    def delete_by_node_id(self, node_id: UUID | str) -> None:
        self._collection.data.delete_by_id(str(node_id))

    def delete_by_document_id(self, document_id: UUID) -> None:
        self._collection.data.delete_many(
            where=Filter.by_property("document_id").equal(str(document_id))
        )

    def delete_by_dataset_id(self, dataset_id: UUID) -> None:
        self._collection.data.delete_many(
            where=Filter.by_property("dataset_id").equal(str(dataset_id))
        )

    def clear(self) -> None:
        for collection_name in (COLLECTION_NAME, "Dataset"):
            if self.weaviate.client.collections.exists(collection_name):
                self.weaviate.client.collections.delete(collection_name)

    @property
    def _collection(self):
        return self.weaviate.client.collections.get(COLLECTION_NAME)
