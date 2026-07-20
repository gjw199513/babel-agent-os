#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Document preprocessing rules and the project-owned recursive splitter."""

import re
from dataclasses import dataclass
from typing import Callable, Iterable, cast

from injector import inject

from internal.core.rag.interfaces import Chunker
from internal.model import ProcessRule


class RecursiveTextSplitter:
    """Compatibility implementation of the former regex recursive splitter."""

    def __init__(
        self,
        chunk_size: int,
        chunk_overlap: int,
        separators: list[str],
        length_function: Callable[[str], int] = len,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators
        self.length_function = length_function

    def split_text(self, text: str) -> list[str]:
        return self._split_text(text, self.separators)

    def _split_text(self, text: str, separators: list[str]) -> list[str]:
        final_chunks: list[str] = []
        separator = separators[-1]
        new_separators: list[str] = []
        for index, candidate in enumerate(separators):
            if not candidate:
                separator = candidate
                break
            if re.search(candidate, text):
                separator = candidate
                new_separators = separators[index + 1 :]
                break

        splits = self._split_with_regex(text, separator)
        good_splits: list[str] = []
        for split in splits:
            if self.length_function(split) < self.chunk_size:
                good_splits.append(split)
                continue
            if good_splits:
                final_chunks.extend(self._merge_splits(good_splits))
                good_splits = []
            if not new_separators:
                final_chunks.append(split)
            else:
                final_chunks.extend(self._split_text(split, new_separators))
        if good_splits:
            final_chunks.extend(self._merge_splits(good_splits))
        return final_chunks

    @staticmethod
    def _split_with_regex(text: str, separator: str) -> list[str]:
        if not separator:
            return list(text)
        parts = re.split(f"({separator})", text)
        # Preserve delimiters at the end of each piece, matching the former
        # RecursiveCharacterTextSplitter keep_separator behavior.
        splits = []
        for index in range(0, len(parts), 2):
            piece = parts[index]
            if index + 1 < len(parts):
                piece += parts[index + 1]
            if piece:
                splits.append(piece)
        return [part for part in splits if part]

    def _merge_splits(self, splits: Iterable[str]) -> list[str]:
        docs: list[str] = []
        current: list[str] = []
        total = 0
        for split in splits:
            length = self.length_function(split)
            if total + length > self.chunk_size:
                if current:
                    docs.append("".join(current).strip())
                while current and (total > self.chunk_overlap or total + length > self.chunk_size):
                    total -= self.length_function(current.pop(0))
            current.append(split)
            total += length
        if current:
            docs.append("".join(current).strip())
        return [doc for doc in docs if doc]


@inject
@dataclass
class ProcessRuleService:
    """处理规则服务"""

    @classmethod
    def get_text_splitter_by_process_rule(
        cls,
        process_rule: ProcessRule,
        length_function: Callable[[str], int] = len,
        **kwargs,
    ) -> Chunker:
        del kwargs
        rule = cast(dict, process_rule.rule)
        return RecursiveTextSplitter(
            chunk_size=int(rule["segment"]["chunk_size"]),
            chunk_overlap=int(rule["segment"]["chunk_overlap"]),
            separators=list(rule["segment"]["separators"]),
            length_function=length_function,
        )

    @classmethod
    def clean_text_by_process_rule(cls, text: str, process_rule: ProcessRule) -> str:
        rule = cast(dict, process_rule.rule)
        for pre_process_rule in rule["pre_process_rules"]:
            if pre_process_rule["id"] == "remove_extra_space" and pre_process_rule["enabled"] is True:
                text = re.sub(r"\n{3,}", "\n\n", text)
                text = re.sub(r"[\t\f\r\x20\u00a0\u1680\u180e\u2000-\u200a\u202f\u205f\u3000]{2,}", " ", text)
            if pre_process_rule["id"] == "remove_url_and_email" and pre_process_rule["enabled"] is True:
                text = re.sub(r"([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", "", text)
                text = re.sub(r"https?://[^\s]+", "", text)
        return text
