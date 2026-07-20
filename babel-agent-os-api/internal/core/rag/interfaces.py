"""Project-owned contracts that keep RAG independent of framework adapters."""

from typing import Any, Protocol

from .entities import SourceDocument


class DocumentParser(Protocol):
    def parse(self, upload_file: Any) -> list[SourceDocument]:
        """Parse an uploaded source into normalized documents."""
        ...


class Chunker(Protocol):
    def split_text(self, text: str) -> list[str]:
        """Split normalized text into knowledge chunks."""
        ...
