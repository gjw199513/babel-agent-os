#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/8/30 13:35
@Author  : opensource@example.invalid
@File    : embeddings_service.py
"""
import os
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

import tiktoken
from flask import current_app, has_app_context
from injector import inject
from langchain_classic.embeddings import CacheBackedEmbeddings
from langchain_classic.storage import LocalFileStore
from langchain_community.storage import RedisStore
from langchain_core.embeddings import Embeddings
from langchain_core.stores import ByteStore
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import OpenAIEmbeddings
from pydantic import SecretStr

from internal.extension.redis_extension import redis_client
from internal.runtime import RedisProvider


class LazyOpenAIEmbeddings(Embeddings):
    """Create the provider client only when an embedding operation is used."""

    def __init__(self, model: str, api_key: str | None, base_url: str | None):
        self._model = model
        self._api_key = api_key
        self._base_url = base_url
        self._delegate: OpenAIEmbeddings | None = None

    def _get_delegate(self) -> OpenAIEmbeddings:
        if self._delegate is None:
            if not self._api_key:
                raise RuntimeError(
                    "Embedding provider is not configured. Set OPENAI_API_KEY before using vector features."
                )
            self._delegate = OpenAIEmbeddings(
                model=self._model,
                api_key=SecretStr(self._api_key),
                base_url=self._base_url,
            )
        return self._delegate

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._get_delegate().embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._get_delegate().embed_query(text)


class LazyHuggingFaceEmbeddings(Embeddings):
    """Load the local embedding model only when vector work is requested."""

    def __init__(
        self,
        model_name: str,
        cache_folder: str | None,
        source: str = "huggingface",
        trust_remote_code: bool = False,
    ):
        self._model_name = model_name
        self._cache_folder = cache_folder
        self._source = source
        self._trust_remote_code = trust_remote_code
        self._delegate: HuggingFaceEmbeddings | None = None

    def _get_delegate(self) -> HuggingFaceEmbeddings:
        if self._delegate is None:
            try:
                model_name = self._model_name
                cache_folder = self._cache_folder
                bundled_model = _find_bundled_model(model_name)
                if bundled_model:
                    model_name = bundled_model
                    cache_folder = None
                elif self._source == "modelscope":
                    model_name = _ensure_modelscope_model(model_name, cache_folder)
                    cache_folder = None
                kwargs: dict[str, object] = {
                    "model_name": model_name,
                    "model_kwargs": {"trust_remote_code": self._trust_remote_code},
                    "encode_kwargs": {"normalize_embeddings": True},
                }
                if cache_folder:
                    kwargs["cache_folder"] = cache_folder
                self._delegate = HuggingFaceEmbeddings(**kwargs)
            except Exception as exc:
                raise RuntimeError(
                    "Local embedding model could not be loaded. "
                    f"Model: {self._model_name}. Check network access or set "
                    "BABEL_AGENT_OS_EMBEDDING_PROVIDER=openai with OPENAI_API_KEY."
                ) from exc
        return self._delegate

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._get_delegate().embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._get_delegate().embed_query(text)


@inject
@dataclass
class EmbeddingsService:
    """文本嵌入模型服务"""
    _store: ByteStore
    _embeddings: Embeddings
    _cache_backed_embeddings: CacheBackedEmbeddings

    def __init__(self):
        """构造函数，初始化文本嵌入模型客户端、存储器、缓存客户端"""
        redis_provider = _get_runtime_config_value("BABEL_AGENT_OS_REDIS_PROVIDER", RedisProvider.REDIS.value)
        if redis_provider == RedisProvider.LOCAL.value:
            cache_path = _get_runtime_config_value("BABEL_AGENT_OS_LOCAL_EMBEDDING_CACHE_DIR")
            if not cache_path:
                data_dir = _get_runtime_config_value("BABEL_AGENT_OS_LOCAL_DATA_DIR") or "./storage/local"
                cache_path = Path(str(data_dir)) / "embedding_cache"
            cache_dir = Path(cache_path)
            cache_dir.mkdir(parents=True, exist_ok=True)
            self._store = LocalFileStore(cache_dir)
        else:
            self._store = RedisStore(client=redis_client)
        provider = (os.getenv("BABEL_AGENT_OS_EMBEDDING_PROVIDER") or "").strip().lower()
        if not provider:
            provider = "openai" if os.getenv("OPENAI_API_KEY") else "local"

        if provider in {"local", "huggingface", "nomic"}:
            model_name = os.getenv(
                "BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL",
                "nomic-ai/nomic-embed-text-v1.5",
            )
            cache_folder = os.getenv("BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL_CACHE_DIR") or None
            source = (os.getenv("BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE") or "huggingface").strip().lower()
            if source not in {"huggingface", "modelscope"}:
                raise RuntimeError(
                    "Unsupported local embedding source. Use huggingface or modelscope in "
                    "BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE."
                )
            self._embeddings = LazyHuggingFaceEmbeddings(
                model_name,
                cache_folder,
                source=source,
                trust_remote_code=False,
            )
        elif provider == "openai":
            self._embeddings = LazyOpenAIEmbeddings(
                model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large"),
                api_key=os.getenv("OPENAI_API_KEY"),
                base_url=os.getenv("OPENAI_API_BASE"),
            )
        else:
            raise RuntimeError(
                "Unsupported embedding provider. Use local or openai in "
                "BABEL_AGENT_OS_EMBEDDING_PROVIDER."
            )
        self._cache_backed_embeddings = CacheBackedEmbeddings.from_bytes_store(
            self._embeddings,
            self._store,
            namespace="embeddings",
        )

    @classmethod
    def calculate_token_count(cls, query: str) -> int:
        """计算传入文本的token数"""
        encoding = tiktoken.encoding_for_model("gpt-3.5")
        return len(encoding.encode(query))

    @property
    def store(self) -> ByteStore:
        return self._store

    @property
    def embeddings(self) -> Embeddings:
        return self._embeddings

    @property
    def cache_backed_embeddings(self) -> CacheBackedEmbeddings:
        return self._cache_backed_embeddings


def _get_runtime_config_value(key: str, default: str | None = None):
    if has_app_context():
        return current_app.config.get(key, default)

    from config import Config

    return getattr(Config(), key, default)


_MODELSCOPE_ENDPOINT = "https://www.modelscope.cn"
_MODELSCOPE_FILES = (
    "1_Pooling/config.json",
    "config.json",
    "config_sentence_transformers.json",
    "configuration.json",
    "model.safetensors",
    "modules.json",
    "sentence_bert_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
)


def _find_bundled_model(model_id: str) -> str | None:
    """Use a complete Git/LFS model checked into the project when present."""
    if "/" not in model_id:
        return None
    project_root = Path(__file__).resolve().parents[2]
    snapshots_dir = (
        project_root
        / "internal"
        / "core"
        / "embeddings"
        / f"models--{model_id.replace('/', '--')}"
        / "snapshots"
    )
    if not snapshots_dir.is_dir():
        return None
    for snapshot in sorted(path for path in snapshots_dir.iterdir() if path.is_dir()):
        weight = snapshot / "model.safetensors"
        if (
            (snapshot / "config.json").is_file()
            and (snapshot / "modules.json").is_file()
            and (snapshot / "1_Pooling" / "config.json").is_file()
            and weight.is_file()
            and weight.stat().st_size > 1_000_000
        ):
            return str(snapshot)
    return None


def _ensure_modelscope_model(model_id: str, cache_folder: str | None) -> str:
    """Download the small set of runtime files needed by the local model."""
    root = Path(cache_folder or "./storage/local/embedding_models")
    model_dir = root / "modelscope" / model_id.replace("/", "--")
    marker = model_dir / ".complete"
    if marker.exists() and all((model_dir / name).exists() for name in _MODELSCOPE_FILES):
        return str(model_dir)

    model_dir.mkdir(parents=True, exist_ok=True)
    api_url = f"{_MODELSCOPE_ENDPOINT}/api/v1/models/{quote(model_id, safe='')}/repo/files?Revision=master"
    request = Request(api_url, headers={"User-Agent": "Babel-Agent-OS/1.0"})
    with urlopen(request, timeout=30) as response:
        payload = json.load(response)
    files = {item.get("Path") for item in payload.get("Data", {}).get("Files", [])}
    # The repository API lists directories (for example `1_Pooling`) at the
    # top level; nested files are still available through the file endpoint.
    missing = [name for name in _MODELSCOPE_FILES if "/" not in name and name not in files]
    if missing:
        raise RuntimeError(f"ModelScope model is missing required files: {', '.join(missing)}")

    for filename in _MODELSCOPE_FILES:
        target = model_dir / filename
        if target.exists() and (filename != "model.safetensors" or target.stat().st_size > 1_000_000):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.part")
        file_url = (
            f"{_MODELSCOPE_ENDPOINT}/api/v1/models/{quote(model_id, safe='')}/repo"
            f"?Revision=master&FilePath={quote(filename, safe='')}"
        )
        print(f"Downloading local embedding model file: {filename}", flush=True)
        file_request = Request(file_url, headers={"User-Agent": "Babel-Agent-OS/1.0"})
        with urlopen(file_request, timeout=120) as response, temporary.open("wb") as output:
            total = int(response.headers.get("Content-Length", "0") or 0)
            copied = 0
            next_report = 10
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                copied += len(chunk)
                if total and copied * 100 // total >= next_report:
                    print(f"  {next_report}%", flush=True)
                    next_report += 10
        temporary.replace(target)

    marker.write_text("modelscope\n", encoding="utf-8")
    return str(model_dir)
