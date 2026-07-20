"""Framework-neutral objects exchanged by the knowledge-base RAG pipeline."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SourceDocument:
    """Normalized text extracted from an uploaded source file."""

    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class KnowledgeNode:
    """A persistable knowledge chunk before it is converted to a vector node."""

    node_id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalHit:
    """Stable retrieval result consumed by services, APIs and Agent Tools."""

    page_content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    score: float = 0.0


@dataclass(frozen=True)
class RetrievalRequest:
    """Framework-neutral retrieval input used by all RAG strategies."""

    query: str
    dataset_ids: list[str]
    account_id: str
    k: int = 4
    score_threshold: float = 0.0


@dataclass(frozen=True)
class IndexManifest:
    """Immutable description of the pipeline that produced an index."""

    pipeline_version: str
    parser_profile: str
    chunker_profile: str
    embedding_profile: dict[str, Any]
    embedding_dimension: int | None
    vector_provider: str
    vector_index: str
    content_hash_algorithm: str = "sha256"

    def as_dict(self) -> dict[str, Any]:
        return {
            "pipeline_version": self.pipeline_version,
            "parser_profile": self.parser_profile,
            "chunker_profile": self.chunker_profile,
            "embedding_profile": dict(self.embedding_profile),
            "embedding_dimension": self.embedding_dimension,
            "vector_provider": self.vector_provider,
            "vector_index": self.vector_index,
            "content_hash_algorithm": self.content_hash_algorithm,
        }
