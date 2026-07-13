#!/usr/bin/env python
# -*- coding: utf-8 -*-
from flask import current_app
from flask_weaviate import FlaskWeaviate

from internal.runtime import VectorProvider
from internal.service.embeddings_service import EmbeddingsService
from .base import VectorDatabase
from .qdrant_database import QdrantVectorDatabase
from .weaviate_database import WeaviateVectorDatabase


class VectorDatabaseFactory:
    @staticmethod
    def create(
            provider: str,
            embeddings_service: EmbeddingsService,
            weaviate: FlaskWeaviate | None = None,
    ) -> VectorDatabase:
        if provider == VectorProvider.QDRANT.value:
            return QdrantVectorDatabase(
                embeddings_service=embeddings_service,
                path=current_app.config["BABEL_AGENT_OS_QDRANT_PATH"],
            )
        if provider == VectorProvider.WEAVIATE.value:
            if weaviate is None:
                raise RuntimeError("Weaviate vector provider requires FlaskWeaviate")
            return WeaviateVectorDatabase(
                weaviate=weaviate,
                embeddings_service=embeddings_service,
            )
        if provider == VectorProvider.MILVUS.value:
            raise NotImplementedError("Milvus vector provider is reserved but not implemented")
        raise ValueError(f"Unsupported vector provider: {provider}")
