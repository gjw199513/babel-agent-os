#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Knowledge-base ingestion orchestration for the LlamaIndex RAG backend."""

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from flask import current_app, has_app_context
from injector import inject
from sqlalchemy import func

from internal.core.rag.document_parser import KnowledgeBaseDocumentParser
from internal.core.rag.entities import IndexManifest, KnowledgeNode, SourceDocument
from internal.entity.cache_entity import LOCK_DOCUMENT_UPDATE_ENABLED
from internal.entity.dataset_entity import DocumentStatus, SegmentStatus
from internal.exception import NotFoundException
from internal.lib.helper import generate_text_hash
from internal.model import (
    ChatServiceDatasetJoin,
    Dataset,
    DatasetQuery,
    Document,
    KeywordTable,
    ProcessRule,
    Segment,
    UploadFile,
)
from internal.runtime.state_store import RuntimeStateStore
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .embeddings_service import EmbeddingsService
from .jieba_service import JiebaService
from .keyword_table_service import KeywordTableService
from .process_rule_service import ProcessRuleService
from .storage import StorageServiceFactory
from .vector_database_service import VectorDatabaseService


@inject
@dataclass
class IndexingService(BaseService):
    """Parse, split, keyword-index and vector-index knowledge documents."""

    db: SQLAlchemy
    runtime_state: RuntimeStateStore
    document_parser: KnowledgeBaseDocumentParser
    process_rule_service: ProcessRuleService
    embeddings_service: EmbeddingsService
    jieba_service: JiebaService
    keyword_table_service: KeywordTableService
    vector_database_service: VectorDatabaseService
    storage_service_factory: StorageServiceFactory

    def build_documents(self, document_ids: list[UUID]) -> None:
        documents = self.db.session.query(Document).filter(Document.id.in_(document_ids)).all()
        for document in documents:
            try:
                self.update(document, status=DocumentStatus.PARSING, processing_started_at=datetime.now())
                source_documents = self._parsing(document)
                knowledge_nodes = self._splitting(document, source_documents)
                self._indexing(document, knowledge_nodes)
                self._completed(document, knowledge_nodes)
            except Exception as exc:
                logging.exception("构建文档发生错误, error=%s", exc)
                self.update(
                    document,
                    status=DocumentStatus.ERROR,
                    error=str(exc),
                    stopped_at=datetime.now(),
                )

    def update_document_enabled(self, document_id: UUID) -> None:
        cache_key = LOCK_DOCUMENT_UPDATE_ENABLED.format(document_id=document_id)
        document = self.get(Document, document_id)
        if document is None:
            raise NotFoundException("当前文档不存在")

        segments = self.db.session.query(Segment).with_entities(
            Segment.id, Segment.node_id, Segment.enabled
        ).filter(
            Segment.document_id == document_id,
            Segment.status == SegmentStatus.COMPLETED,
        ).all()
        segment_ids = [segment_id for segment_id, _, _ in segments]
        try:
            for _, node_id, _ in segments:
                try:
                    self.vector_database_service.update_document_enabled(node_id, document.enabled)
                except Exception as exc:
                    with self.db.auto_commit():
                        self.db.session.query(Segment).filter(Segment.node_id == node_id).update({
                            "error": str(exc),
                            "status": SegmentStatus.ERROR,
                            "enabled": False,
                            "disabled_at": datetime.now(),
                            "stopped_at": datetime.now(),
                        })

            if document.enabled is True:
                enabled_segment_ids = [segment_id for segment_id, _, enabled in segments if enabled is True]
                self.keyword_table_service.add_keyword_table_from_ids(document.dataset_id, enabled_segment_ids)
            else:
                self.keyword_table_service.delete_keyword_table_from_ids(document.dataset_id, segment_ids)
        except Exception:
            logging.exception("修改向量数据库文档启用状态失败, document_id=%s", document_id)
            origin_enabled = not document.enabled
            self.update(document, enabled=origin_enabled, disabled_at=None if origin_enabled else datetime.now())
        finally:
            self.runtime_state.delete(cache_key)

    def delete_document(self, dataset_id: UUID, document_id: UUID) -> None:
        segment_ids = [
            segment_id
            for segment_id, in self.db.session.query(Segment.id).filter(Segment.document_id == document_id).all()
        ]
        self.vector_database_service.delete_by_document_id(document_id)
        with self.db.auto_commit():
            self.db.session.query(Segment).filter(Segment.document_id == document_id).delete()
        self.keyword_table_service.delete_keyword_table_from_ids(dataset_id, segment_ids)

    def delete_dataset(self, dataset_id: UUID) -> None:
        try:
            with self.db.auto_commit():
                self.db.session.query(Document).filter(Document.dataset_id == dataset_id).delete()
                self.db.session.query(Segment).filter(Segment.dataset_id == dataset_id).delete()
                self.db.session.query(KeywordTable).filter(KeywordTable.dataset_id == dataset_id).delete()
                self.db.session.query(DatasetQuery).filter(DatasetQuery.dataset_id == dataset_id).delete()
                self.db.session.query(ProcessRule).filter(ProcessRule.dataset_id == dataset_id).delete()
                self.db.session.query(ChatServiceDatasetJoin).filter(
                    ChatServiceDatasetJoin.dataset_id == dataset_id
                ).delete()
            self.vector_database_service.delete_by_dataset_id(dataset_id)
        except Exception:
            logging.exception("异步删除知识库关联内容出错, dataset_id=%s", dataset_id)

    def reset_knowledge_bases(self) -> dict[str, int]:
        """Destructively reset KB rows and the LlamaIndex vector collection only."""
        summary = self.knowledge_base_summary()
        dataset_ids = [dataset_id for (dataset_id,) in self.db.session.query(Dataset.id).all()]
        upload_file_ids = [
            upload_file_id
            for (upload_file_id,) in self.db.session.query(Document.upload_file_id).all()
        ]
        upload_files = self.db.session.query(UploadFile).filter(
            UploadFile.id.in_(upload_file_ids)
        ).all() if upload_file_ids else []
        storage_service = self.storage_service_factory.get_storage_service()
        for upload_file in upload_files:
            try:
                storage_service.delete_file(str(upload_file.key))
            except NotImplementedError:
                logging.warning("当前存储服务不支持删除知识库源文件, key=%s", upload_file.key)
            except Exception:
                logging.exception("删除知识库源文件失败, key=%s", upload_file.key)
        cache_entries = self.embeddings_service.clear_cache()
        self.vector_database_service.clear()
        self.vector_database_service.close()
        with self.db.auto_commit():
            self.db.session.query(ChatServiceDatasetJoin).delete()
            self.db.session.query(DatasetQuery).delete()
            self.db.session.query(KeywordTable).delete()
            self.db.session.query(Segment).delete()
            self.db.session.query(Document).delete()
            self.db.session.query(ProcessRule).delete()
            self.db.session.query(Dataset).delete()
            for upload_file in upload_files:
                self.db.session.delete(upload_file)
        return {
            "datasets": summary["datasets"],
            "documents": summary["documents"],
            "segments": summary["segments"],
            "upload_files": len(upload_file_ids),
            "cache_entries": cache_entries,
        }

    def knowledge_base_summary(self) -> dict[str, int]:
        return {
            "datasets": int(self.db.session.query(func.count(Dataset.id)).scalar() or 0),
            "documents": int(self.db.session.query(func.count(Document.id)).scalar() or 0),
            "segments": int(self.db.session.query(func.count(Segment.id)).scalar() or 0),
            "keyword_tables": int(self.db.session.query(func.count(KeywordTable.id)).scalar() or 0),
            "dataset_queries": int(self.db.session.query(func.count(DatasetQuery.id)).scalar() or 0),
            "process_rules": int(self.db.session.query(func.count(ProcessRule.id)).scalar() or 0),
            "joins": int(self.db.session.query(func.count(ChatServiceDatasetJoin.id)).scalar() or 0),
        }

    def _parsing(self, document: Document) -> list[SourceDocument]:
        source_documents = self.document_parser.parse(document.upload_file)
        source_documents = [
            SourceDocument(text=self._clean_extra_text(document.text), metadata=document.metadata)
            for document in source_documents
        ]
        self.update(
            document,
            character_count=sum(len(source_document.text) for source_document in source_documents),
            status=DocumentStatus.SPLITTING,
            parsing_completed_at=datetime.now(),
        )
        return source_documents

    def _splitting(
        self,
        document: Document,
        source_documents: list[SourceDocument],
    ) -> list[KnowledgeNode]:
        process_rule = document.process_rule
        splitter = self.process_rule_service.get_text_splitter_by_process_rule(
            process_rule,
            self.embeddings_service.calculate_token_count,
        )
        chunks = []
        for source_document in source_documents:
            cleaned_text = self.process_rule_service.clean_text_by_process_rule(
                source_document.text,
                process_rule,
            )
            chunks.extend((chunk, source_document.metadata) for chunk in splitter.split_text(cleaned_text))

        position = self.db.session.query(func.coalesce(func.max(Segment.position), 0)).filter(
            Segment.document_id == document.id
        ).scalar()
        nodes: list[KnowledgeNode] = []
        segments: list[Segment] = []
        for content, source_metadata in chunks:
            position += 1
            segment = self.create(
                Segment,
                account_id=document.account_id,
                dataset_id=document.dataset_id,
                document_id=document.id,
                node_id=uuid.uuid4(),
                position=position,
                content=content,
                character_count=len(content),
                token_count=self.embeddings_service.calculate_token_count(content),
                hash=generate_text_hash(content),
                status=SegmentStatus.WAITING,
            )
            metadata = {
                "account_id": str(document.account_id),
                "dataset_id": str(document.dataset_id),
                "document_id": str(document.id),
                "segment_id": str(segment.id),
                "node_id": str(segment.node_id),
                "document_enabled": False,
                "segment_enabled": False,
            }
            metadata.update({key: value for key, value in source_metadata.items() if key not in metadata})
            nodes.append(KnowledgeNode(node_id=str(segment.node_id), text=content, metadata=metadata))
            segments.append(segment)

        self.update(
            document,
            token_count=sum(segment.token_count for segment in segments),
            status=DocumentStatus.INDEXING,
            splitting_completed_at=datetime.now(),
        )
        return nodes

    def _indexing(self, document: Document, knowledge_nodes: list[KnowledgeNode]) -> None:
        for knowledge_node in knowledge_nodes:
            keywords = self.jieba_service.extract_keywords(knowledge_node.text, 10)
            self.db.session.query(Segment).filter(
                Segment.id == knowledge_node.metadata["segment_id"]
            ).update({
                "keywords": keywords,
                "status": SegmentStatus.INDEXING,
                "indexing_completed_at": datetime.now(),
            })

            keyword_table_record = self.keyword_table_service.get_keyword_table_from_dataset_id(
                cast(UUID, document.dataset_id)
            )
            keyword_table = {
                field: set(value) for field, value in keyword_table_record.keyword_table.items()
            }
            for keyword in keywords:
                keyword_table.setdefault(keyword, set()).add(knowledge_node.metadata["segment_id"])
            self.update(
                keyword_table_record,
                keyword_table={field: list(value) for field, value in keyword_table.items()},
            )
        self.update(document, indexing_completed_at=datetime.now())

    def _completed(self, document: Document, knowledge_nodes: list[KnowledgeNode]) -> None:
        enabled_nodes = [
            KnowledgeNode(
                node_id=node.node_id,
                text=node.text,
                metadata={**node.metadata, "document_enabled": True, "segment_enabled": True},
            )
            for node in knowledge_nodes
        ]
        try:
            for index in range(0, len(enabled_nodes), 10):
                chunks = enabled_nodes[index:index + 10]
                ids = [chunk.node_id for chunk in chunks]
                self.vector_database_service.add_nodes(chunks)
                with self.db.auto_commit():
                    self.db.session.query(Segment).filter(Segment.node_id.in_(ids)).update({
                        "status": SegmentStatus.COMPLETED,
                        "completed_at": datetime.now(),
                        "enabled": True,
                    })
        except Exception as exc:
            logging.exception("构建文档片段索引发生异常, error=%s", exc)
            ids = [node.node_id for node in enabled_nodes]
            with self.db.auto_commit():
                self.db.session.query(Segment).filter(Segment.node_id.in_(ids)).update({
                    "status": SegmentStatus.ERROR,
                    "completed_at": None,
                    "stopped_at": datetime.now(),
                    "enabled": False,
                    "error": str(exc),
                })
            raise

        self.update(
            document,
            status=DocumentStatus.COMPLETED,
            completed_at=datetime.now(),
            enabled=True,
        )
        dataset = self.get(Dataset, document.dataset_id)
        if dataset is not None:
            vector_provider = (
                current_app.config.get("BABEL_AGENT_OS_VECTOR_PROVIDER", "weaviate")
                if has_app_context()
                else "weaviate"
            )
            manifest = IndexManifest(
                pipeline_version="llamaindex-rag-v1",
                parser_profile="file-extractor-v1",
                chunker_profile="recursive-text-v1",
                embedding_profile=self.embeddings_service.profile,
                embedding_dimension=self.embeddings_service.embedding_dimension,
                vector_provider=vector_provider,
                vector_index=self.vector_database_service.collection_name,
            )
            self.update(
                dataset,
                embedding_fingerprint=self.embeddings_service.fingerprint,
                embedding_reindex_required=False,
                index_manifest=manifest.as_dict(),
            )

    @classmethod
    def _clean_extra_text(cls, text: str) -> str:
        text = re.sub(r"<\|", "<", text)
        text = re.sub(r"\|>", ">", text)
        text = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F\xEF\xBF\xBE]", "", text)
        return re.sub("\uFFFE", "", text)
