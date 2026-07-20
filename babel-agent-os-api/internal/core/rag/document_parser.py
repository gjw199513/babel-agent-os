"""Knowledge-base document parser adapter."""

from dataclasses import dataclass
from typing import Any, cast

from injector import inject

from internal.core.file_extractor import FileExtractor

from .entities import SourceDocument


@inject
@dataclass
class KnowledgeBaseDocumentParser:
    """Adapt the shared file loader to the project RAG parser contract."""

    file_extractor: FileExtractor

    def parse(self, upload_file: Any) -> list[SourceDocument]:
        extracted_documents = self.file_extractor.load(upload_file, False, True)
        return [
            SourceDocument(
                text=cast(Any, document).page_content,
                metadata=dict(getattr(document, "metadata", {}) or {}),
            )
            for document in extracted_documents
        ]
