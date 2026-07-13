#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from uuid import UUID

from flask_weaviate import FlaskWeaviate
from langchain_core.documents import Document as LCDocument
from langchain_core.vectorstores import VectorStore
from langchain_weaviate import WeaviateVectorStore
from weaviate.classes.query import Filter

from internal.service.embeddings_service import EmbeddingsService
from .base import COLLECTION_NAME, VectorDatabase


@dataclass
class WeaviateVectorDatabase(VectorDatabase):
    weaviate: FlaskWeaviate
    embeddings_service: EmbeddingsService

    @property
    def vector_store(self) -> VectorStore:
        return WeaviateVectorStore(
            client=self.weaviate.client,
            index_name=COLLECTION_NAME,
            text_key="text",
            embedding=self.embeddings_service.cache_backed_embeddings,
        )

    def semantic_search(
            self,
            query: str,
            dataset_ids: list[UUID],
            k: int = 4,
            score_threshold: float = 0,
            **search_kwargs,
    ) -> list[LCDocument]:
        result = self.vector_store.similarity_search_with_relevance_scores(
            query=query,
            k=k,
            filters=Filter.all_of([
                Filter.by_property("dataset_id").contains_any([str(dataset_id) for dataset_id in dataset_ids]),
                Filter.by_property("document_enabled").equal(True),
                Filter.by_property("segment_enabled").equal(True),
            ]),
            score_threshold=score_threshold,
            **search_kwargs,
        )
        return self._with_scores(result)

    def update_document_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self._collection.data.update(uuid=node_id, properties={"document_enabled": enabled})

    def update_segment_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self._collection.data.update(uuid=node_id, properties={"segment_enabled": enabled})

    def update_segment_content(self, node_id: UUID | str, content: str) -> None:
        self._collection.data.update(
            uuid=str(node_id),
            properties={"text": content},
            vector=self.embeddings_service.embeddings.embed_query(content),
        )

    def delete_by_node_id(self, node_id: UUID | str) -> None:
        self._collection.data.delete_by_id(str(node_id))

    def delete_by_document_id(self, document_id: UUID) -> None:
        self._collection.data.delete_many(where=Filter.by_property("document_id").equal(document_id))

    def delete_by_dataset_id(self, dataset_id: UUID) -> None:
        self._collection.data.delete_many(where=Filter.by_property("dataset_id").equal(str(dataset_id)))

    @property
    def _collection(self):
        return self.weaviate.client.collections.get(COLLECTION_NAME)

    @staticmethod
    def _with_scores(result) -> list[LCDocument]:
        if not result:
            return []
        documents, scores = zip(*result)
        for document, score in zip(documents, scores):
            document.metadata["score"] = score
        return list(documents)
