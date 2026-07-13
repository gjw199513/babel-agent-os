#!/usr/bin/env python
# -*- coding: utf-8 -*-
import abc
from uuid import UUID

from langchain_core.documents import Document as LCDocument
from langchain_core.vectorstores import VectorStore, VectorStoreRetriever


COLLECTION_NAME = "Dataset"


class VectorDatabase(abc.ABC):
    """Business-level vector database adapter.

    LangChain's VectorStore is used underneath, but this interface owns Babel Agent OS
    semantics such as dataset/document/segment filtering and enable flags.
    """

    @property
    @abc.abstractmethod
    def vector_store(self) -> VectorStore:
        pass

    def get_retriever(self) -> VectorStoreRetriever:
        return self.vector_store.as_retriever()

    @abc.abstractmethod
    def semantic_search(
            self,
            query: str,
            dataset_ids: list[UUID],
            k: int = 4,
            score_threshold: float = 0,
            **search_kwargs,
    ) -> list[LCDocument]:
        pass

    @abc.abstractmethod
    def update_document_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        pass

    @abc.abstractmethod
    def update_segment_enabled(self, node_id: UUID | str, enabled: bool) -> None:
        pass

    @abc.abstractmethod
    def update_segment_content(self, node_id: UUID | str, content: str) -> None:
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

    def close(self) -> None:
        pass
