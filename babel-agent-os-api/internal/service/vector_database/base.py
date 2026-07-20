#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Project-owned vector database boundary for the LlamaIndex RAG backend."""

import abc
from typing import Iterable
from uuid import UUID

from llama_index.core.schema import TextNode
from llama_index.core.vector_stores.types import (
    BasePydanticVectorStore,
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
    VectorStoreQuery,
)

from internal.core.rag.entities import KnowledgeNode, RetrievalHit
from internal.service.embeddings_service import EmbeddingsService


COLLECTION_NAME = "DatasetLlamaIndexV1"


class VectorDatabase(abc.ABC):
    """Business-level vector database adapter backed by LlamaIndex stores."""

    def __init__(self, embeddings_service: EmbeddingsService):
        self.embeddings_service = embeddings_service

    @property
    @abc.abstractmethod
    def vector_store(self) -> BasePydanticVectorStore:
        pass

    def add_nodes(self, nodes: Iterable[KnowledgeNode]) -> list[str]:
        llama_nodes: list[TextNode] = []
        for node in nodes:
            llama_node = TextNode(
                id_=str(node.node_id),
                text=node.text,
                metadata={str(key): value for key, value in node.metadata.items()},
            )
            llama_node.embedding = self.embeddings_service.llama_embeddings.get_text_embedding(node.text)
            record_dimension = getattr(self.embeddings_service, "record_dimension", None)
            if record_dimension is not None:
                record_dimension(len(llama_node.embedding))
            llama_nodes.append(llama_node)
        return self.vector_store.add(llama_nodes)

    def semantic_search(
        self,
        query: str,
        dataset_ids: list[UUID],
        k: int = 4,
        score_threshold: float = 0,
        account_id: UUID | None = None,
        **search_kwargs,
    ) -> list[RetrievalHit]:
        del search_kwargs
        metadata_filters: list[MetadataFilter | MetadataFilters] = [MetadataFilter(
            key="dataset_id",
            value=[str(dataset_id) for dataset_id in dataset_ids],
            operator=FilterOperator.IN,
        )]
        if account_id is not None:
            metadata_filters.append(MetadataFilter(key="account_id", value=str(account_id)))
        filters = MetadataFilters(filters=metadata_filters)
        result = self.vector_store.query(
            VectorStoreQuery(
                query_embedding=self.embeddings_service.llama_embeddings.get_query_embedding(query),
                query_str=query,
                similarity_top_k=k,
                filters=filters,
            )
        )
        hits: list[RetrievalHit] = []
        nodes = list(result.nodes or [])
        similarities = list(result.similarities or [0.0] * len(nodes))
        for index, node in enumerate(nodes):
            score = float(similarities[index] or 0.0)
            if score_threshold and score < score_threshold:
                continue
            metadata = {str(key): value for key, value in (node.metadata or {}).items()}
            if account_id is not None and str(metadata.get("account_id")) != str(account_id):
                continue
            if metadata.get("document_enabled") is False or metadata.get("segment_enabled") is False:
                continue
            metadata["score"] = score
            hits.append(
                RetrievalHit(
                    page_content=node.get_content(),
                    metadata=metadata,
                    score=score,
                )
            )
        return hits[:k]

    def update_document_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self.update_node_metadata(node_id, {"document_enabled": enabled})

    def update_segment_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        self.update_node_metadata(node_id, {"segment_enabled": enabled})

    def update_segment_content(
        self,
        node_id: UUID | str,
        content: str,
        metadata: dict | None = None,
    ) -> None:
        if metadata is None:
            raise ValueError("metadata is required when replacing a vector node")
        self.delete_by_node_id(node_id)
        self.add_nodes(
            [
                KnowledgeNode(
                    node_id=str(node_id),
                    text=content,
                    metadata=metadata,
                )
            ]
        )

    @abc.abstractmethod
    def update_node_metadata(self, node_id: UUID | str, values: dict) -> None:
        pass

    @abc.abstractmethod
    def delete_by_node_id(self, node_id: UUID | str) -> None:
        pass

    @abc.abstractmethod
    def delete_by_document_id(self, document_id: UUID) -> None:
        pass

    @abc.abstractmethod
    def delete_by_dataset_id(self, dataset_id: UUID) -> None:
        pass

    @abc.abstractmethod
    def clear(self) -> None:
        """Clear the entire user knowledge-base index for a destructive rebuild."""
        pass

    def close(self) -> None:
        pass
