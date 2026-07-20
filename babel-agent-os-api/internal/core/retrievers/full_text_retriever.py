#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Project-owned Jieba keyword retriever used by LlamaIndex Hybrid RAG."""

from collections import Counter
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from internal.core.rag.entities import RetrievalHit
from internal.model import KeywordTable, Segment
from internal.service.jieba_service import JiebaService
from pkg.sqlalchemy import SQLAlchemy


@dataclass
class FullTextRetriever:
    db: SQLAlchemy
    dataset_ids: list[UUID]
    jieba_service: JiebaService
    account_id: UUID | None = None

    def search(self, query: str, k: int = 4) -> list[RetrievalHit]:
        keywords = self.jieba_service.extract_keywords(query, 10)
        keyword_tables = [
            keyword_table
            for keyword_table, in self.db.session.query(KeywordTable.keyword_table).filter(
                KeywordTable.dataset_id.in_(self.dataset_ids)
            ).all()
        ]
        all_ids: list[str] = []
        for keyword_table in keyword_tables:
            for keyword, segment_ids in keyword_table.items():
                if keyword in keywords:
                    all_ids.extend(segment_ids)

        top_k_ids = Counter(all_ids).most_common(k)
        if not top_k_ids:
            return []
        segment_filters = [
            Segment.id.in_([segment_id for segment_id, _ in top_k_ids]),
            Segment.dataset_id.in_(self.dataset_ids),
            Segment.enabled.is_(True),
            Segment.status == "completed",
        ]
        if self.account_id is not None:
            segment_filters.append(Segment.account_id == self.account_id)
        segments = self.db.session.query(Segment).filter(
            *segment_filters,
        ).all()
        segment_dict = {str(segment.id): segment for segment in segments}

        return [
            RetrievalHit(
                page_content=cast(str, segment_dict[str(segment_id)].content),
                metadata={
                    "account_id": str(segment_dict[str(segment_id)].account_id),
                    "dataset_id": str(segment_dict[str(segment_id)].dataset_id),
                    "document_id": str(segment_dict[str(segment_id)].document_id),
                    "segment_id": str(segment_dict[str(segment_id)].id),
                    "node_id": str(segment_dict[str(segment_id)].node_id),
                    "document_enabled": True,
                    "segment_enabled": True,
                    "score": float(match_count),
                },
                score=float(match_count),
            )
            for segment_id, match_count in top_k_ids
            if str(segment_id) in segment_dict
        ]
