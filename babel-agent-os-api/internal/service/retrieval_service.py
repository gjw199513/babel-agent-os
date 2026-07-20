#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Knowledge-base retrieval service with a LlamaIndex semantic backend."""

from dataclasses import dataclass
from uuid import UUID

from flask import Flask
from injector import inject
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, tool
from sqlalchemy import update

from internal.core.agent.entities.agent_entity import DATASET_RETRIEVAL_TOOL_NAME
from internal.core.rag.entities import RetrievalHit, RetrievalRequest
from internal.entity.dataset_entity import RetrievalSource, RetrievalStrategy, SegmentStatus
from internal.exception import NotFoundException, ValidateErrorException
from internal.lib.helper import combine_documents
from internal.model import Dataset, DatasetQuery, Segment
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .embeddings_service import EmbeddingsService
from .jieba_service import JiebaService
from .vector_database_service import VectorDatabaseService


@inject
@dataclass
class RetrievalService(BaseService):
    """检索服务"""

    db: SQLAlchemy
    jieba_service: JiebaService
    vector_database_service: VectorDatabaseService
    embeddings_service: EmbeddingsService

    def search_in_datasets(
        self,
        dataset_ids: list[UUID],
        query: str,
        account_id: UUID,
        retrieval_strategy: str = RetrievalStrategy.SEMANTIC,
        k: int = 4,
        score: float = 0,
        retrival_source: str = RetrievalSource.HIT_TESTING,
    ) -> list[RetrievalHit]:
        request = RetrievalRequest(
            query=query,
            dataset_ids=[str(dataset_id) for dataset_id in dataset_ids],
            account_id=str(account_id),
            k=k,
            score_threshold=score,
        )
        datasets = self.db.session.query(Dataset).filter(
            Dataset.id.in_(dataset_ids),
            Dataset.account_id == account_id,
        ).all()
        if not datasets:
            raise NotFoundException("当前无知识库可执行检索")
        stale_datasets = [
            dataset
            for dataset in datasets
            if getattr(dataset, "embedding_fingerprint", "")
            and getattr(dataset, "embedding_fingerprint", "") != self.embeddings_service.fingerprint
        ]
        if stale_datasets:
            with self.db.auto_commit():
                for dataset in stale_datasets:
                    setattr(dataset, "embedding_reindex_required", True)
            raise ValidateErrorException(
                "当前 Embedding 模型已变更，会影响 RAG 检索结果，请重新建立索引后再检索"
            )
        dataset_ids = [UUID(str(dataset.id)) for dataset in datasets]

        from internal.core.retrievers import FullTextRetriever, SemanticRetriever

        semantic_results = SemanticRetriever(
            dataset_ids=dataset_ids,
            vector_database_service=self.vector_database_service,
            account_id=account_id,
        )
        full_text_results = FullTextRetriever(
            db=self.db,
            dataset_ids=dataset_ids,
            jieba_service=self.jieba_service,
            account_id=account_id,
        )

        if retrieval_strategy == RetrievalStrategy.SEMANTIC:
            hits = semantic_results.search(request.query, k=request.k, score_threshold=request.score_threshold)
        elif retrieval_strategy == RetrievalStrategy.FULL_TEXT:
            hits = full_text_results.search(request.query, k=request.k)
        else:
            hits = self._weighted_reciprocal_rank(
                semantic_results.search(request.query, k=request.k, score_threshold=request.score_threshold),
                full_text_results.search(request.query, k=request.k),
                k=request.k,
            )

        unique_dataset_ids = {str(hit.metadata["dataset_id"]) for hit in hits}
        for dataset_id in unique_dataset_ids:
            self.create(
                DatasetQuery,
                dataset_id=dataset_id,
                query=query,
                source=retrival_source,
                source_chat_service_id=None,
                created_by=account_id,
            )

        segment_ids = [hit.metadata["segment_id"] for hit in hits]
        if segment_ids:
            with self.db.auto_commit():
                self.db.session.execute(
                    update(Segment)
                    .where(Segment.id.in_(segment_ids))
                    .values(hit_count=Segment.hit_count + 1)
                )
        return hits

    @staticmethod
    def _weighted_reciprocal_rank(
        semantic_hits: list[RetrievalHit],
        full_text_hits: list[RetrievalHit],
        k: int,
        weights: tuple[float, float] = (0.5, 0.5),
        c: int = 60,
    ) -> list[RetrievalHit]:
        score_by_id: dict[str, float] = {}
        hit_by_id: dict[str, RetrievalHit] = {}
        source_scores: dict[str, dict[str, float]] = {}
        for source_name, results, weight in zip(("semantic", "full_text"), (semantic_hits, full_text_hits), weights, strict=False):
            for rank, hit in enumerate(results, start=1):
                key = str(hit.metadata.get("segment_id") or hit.page_content)
                score_by_id[key] = score_by_id.get(key, 0.0) + weight / (rank + c)
                hit_by_id.setdefault(key, hit)
                source_scores.setdefault(key, {})[f"{source_name}_score"] = hit.score
        ranked = sorted(score_by_id, key=lambda item: score_by_id[item], reverse=True)[:k]
        return [
            RetrievalHit(
                page_content=hit_by_id[key].page_content,
                metadata={
                    **hit_by_id[key].metadata,
                    **source_scores.get(key, {}),
                    "fusion_score": score_by_id[key],
                    "score": score_by_id[key],
                },
                score=score_by_id[key],
            )
            for key in ranked
        ]

    def create_langchain_tool_from_search(
        self,
        flask_app: Flask,
        dataset_ids: list[UUID],
        account_id: UUID,
        retrieval_strategy: str = RetrievalStrategy.SEMANTIC,
        k: int = 4,
        score: float = 0,
        retrival_source: str = RetrievalSource.HIT_TESTING,
    ) -> BaseTool:
        """Keep the LangChain Tool protocol while the RAG backend is LlamaIndex."""

        class DatasetRetrievalInput(BaseModel):
            query: str = Field(description="知识库搜索query语句，类型为字符串")

        @tool(DATASET_RETRIEVAL_TOOL_NAME, args_schema=DatasetRetrievalInput)
        def dataset_retrieval(query: str) -> str:
            """Search the configured datasets and combine the matched documents."""
            with flask_app.app_context():
                documents = self.search_in_datasets(
                    dataset_ids=dataset_ids,
                    query=query,
                    account_id=account_id,
                    retrieval_strategy=retrieval_strategy,
                    k=k,
                    score=score,
                    retrival_source=retrival_source,
                )
            if not documents:
                return "知识库内没有检索到对应内容"
            return combine_documents(documents)

        return dataset_retrieval
