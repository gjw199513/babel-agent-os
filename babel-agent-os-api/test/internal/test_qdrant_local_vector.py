#!/usr/bin/env python
# -*- coding: utf-8 -*-
import uuid
from typing import cast

from flask import Flask
from flask_weaviate import FlaskWeaviate
from injector import Injector, Module
from internal.core.rag.entities import KnowledgeNode
from internal.service.embeddings_service import EmbeddingsService
from internal.service.vector_database import QdrantVectorDatabase
from internal.service.vector_database_service import VectorDatabaseService


class FakeEmbeddings:
    def get_text_embedding(self, text: str) -> list[float]:
        return self._embed(text)

    def get_query_embedding(self, text: str) -> list[float]:
        return self._embed(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        lower = text.lower()
        if "alpha" in lower:
            return [1.0, 0.0, 0.0]
        if "beta" in lower:
            return [0.0, 1.0, 0.0]
        return [0.0, 0.0, 1.0]


class FakeEmbeddingsService:
    embeddings = FakeEmbeddings()
    llama_embeddings = embeddings


def _service() -> VectorDatabaseService:
    return VectorDatabaseService(
        weaviate=cast(FlaskWeaviate, None),
        embeddings_service=cast(EmbeddingsService, FakeEmbeddingsService()),
    )


def test_qdrant_local_persists_search_and_delete(tmp_path):
    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_VECTOR_PROVIDER"] = "qdrant"
    app.config["BABEL_AGENT_OS_QDRANT_PATH"] = str(tmp_path / "qdrant")

    dataset_id = uuid.uuid4()
    document_id = uuid.uuid4()
    segment_id = uuid.uuid4()
    node_id = uuid.uuid4()

    with app.app_context():
        service = _service()
        assert isinstance(service.database, QdrantVectorDatabase)
        service.add_nodes(
            [
                KnowledgeNode(
                    node_id=str(node_id),
                    text="alpha local vector payload",
                    metadata={
                        "account_id": str(uuid.uuid4()),
                        "dataset_id": str(dataset_id),
                        "document_id": str(document_id),
                        "segment_id": str(segment_id),
                        "node_id": str(node_id),
                        "document_enabled": True,
                        "segment_enabled": True,
                    },
                )
            ]
        )
        service.close()

        reopened = _service()
        results = reopened.semantic_search("alpha", [dataset_id], k=1)
        assert len(results) == 1
        assert results[0].metadata["segment_id"] == str(segment_id)

        reopened.delete_by_dataset_id(dataset_id)
        assert reopened.semantic_search("alpha", [dataset_id], k=1) == []
        reopened.close()


def test_qdrant_local_injector_reuses_service_and_client(tmp_path):
    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_VECTOR_PROVIDER"] = "qdrant"
    app.config["BABEL_AGENT_OS_QDRANT_PATH"] = str(tmp_path / "qdrant")
    embeddings_service = cast(EmbeddingsService, FakeEmbeddingsService())

    class TestModule(Module):
        def configure(self, binder):
            binder.bind(FlaskWeaviate, to=cast(FlaskWeaviate, None))
            binder.bind(EmbeddingsService, to=embeddings_service)

    with app.app_context():
        container = Injector([TestModule()])
        first = container.get(VectorDatabaseService)
        second = container.get(VectorDatabaseService)

        assert first is second
        database = first.database
        other_database = second.database
        assert isinstance(database, QdrantVectorDatabase)
        assert isinstance(other_database, QdrantVectorDatabase)
        assert database.client is other_database.client
        first.close()


def test_qdrant_local_metadata_update_changes_retrieval_visibility(tmp_path):
    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_VECTOR_PROVIDER"] = "qdrant"
    app.config["BABEL_AGENT_OS_QDRANT_PATH"] = str(tmp_path / "qdrant")

    dataset_id = uuid.uuid4()
    node_id = uuid.uuid4()
    account_id = uuid.uuid4()

    with app.app_context():
        service = _service()
        service.add_nodes(
            [
                KnowledgeNode(
                    node_id=str(node_id),
                    text="toggleable vector payload",
                    metadata={
                        "account_id": str(account_id),
                        "dataset_id": str(dataset_id),
                        "document_id": str(uuid.uuid4()),
                        "segment_id": str(uuid.uuid4()),
                        "node_id": str(node_id),
                        "document_enabled": True,
                        "segment_enabled": True,
                    },
                )
            ]
        )
        assert service.semantic_search("toggleable", [dataset_id], k=1)
        service.update_segment_enabled(node_id, False)
        assert service.semantic_search("toggleable", [dataset_id], k=1) == []
        service.update_segment_enabled(node_id, True)
        assert service.semantic_search("toggleable", [dataset_id], k=1)
        service.close()
