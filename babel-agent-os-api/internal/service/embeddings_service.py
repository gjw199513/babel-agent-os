#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""LlamaIndex embedding and versioned cache service for knowledge-base RAG."""

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote
from urllib.request import Request, urlopen

import tiktoken
from flask import current_app, has_app_context
from injector import inject
from langchain_core.embeddings import Embeddings as LangChainEmbeddings
from llama_index.core.embeddings import BaseEmbedding
from llama_index.core.storage.kvstore.types import BaseKVStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.embeddings.openai import OpenAIEmbedding
from pydantic import PrivateAttr

from internal.extension.redis_extension import redis_client
from internal.runtime import RedisProvider


class _FileEmbeddingKVStore(BaseKVStore):
    """Small persistent KV store used by LlamaIndex embedding caches."""

    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str, collection: str) -> Path:
        content_hash = hashlib.sha256(key.encode()).hexdigest()
        digest = hashlib.sha256(f"{collection}:{content_hash}".encode()).hexdigest()
        return self.root / f"{digest}.json"

    def put(self, key: str, val: dict, collection: str = "embeddings") -> None:
        path = self._path(key, collection)
        temp_path = path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(val), encoding="utf-8")
        temp_path.replace(path)

    async def aput(self, key: str, val: dict, collection: str = "embeddings") -> None:
        self.put(key, val, collection)

    def get(self, key: str, collection: str = "embeddings") -> Optional[dict]:
        path = self._path(key, collection)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    async def aget(self, key: str, collection: str = "embeddings") -> Optional[dict]:
        return self.get(key, collection)

    def get_all(self, collection: str = "embeddings") -> dict[str, dict]:
        values: dict[str, dict] = {}
        for path in self.root.glob("*.json"):
            try:
                values[path.stem] = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
        return values

    async def aget_all(self, collection: str = "embeddings") -> dict[str, dict]:
        return self.get_all(collection)

    def delete(self, key: str, collection: str = "embeddings") -> bool:
        path = self._path(key, collection)
        if not path.exists():
            return False
        path.unlink()
        return True

    async def adelete(self, key: str, collection: str = "embeddings") -> bool:
        return self.delete(key, collection)


class _RedisEmbeddingKVStore(BaseKVStore):
    """Redis-backed equivalent of the local embedding cache."""

    def __init__(self, client, namespace: str):
        self.client = client
        self.namespace = namespace

    def _key(self, key: str, collection: str) -> str:
        content_hash = hashlib.sha256(key.encode()).hexdigest()
        digest = hashlib.sha256(f"{collection}:{content_hash}".encode()).hexdigest()
        return f"{self.namespace}:{digest}"

    def put(self, key: str, val: dict, collection: str = "embeddings") -> None:
        self.client.set(self._key(key, collection), json.dumps(val))

    async def aput(self, key: str, val: dict, collection: str = "embeddings") -> None:
        self.put(key, val, collection)

    def get(self, key: str, collection: str = "embeddings") -> Optional[dict]:
        value = self.client.get(self._key(key, collection))
        if value is None:
            return None
        try:
            return json.loads(value.decode() if isinstance(value, bytes) else value)
        except (TypeError, ValueError):
            return None

    async def aget(self, key: str, collection: str = "embeddings") -> Optional[dict]:
        return self.get(key, collection)

    def get_all(self, collection: str = "embeddings") -> dict[str, dict]:
        return {}

    async def aget_all(self, collection: str = "embeddings") -> dict[str, dict]:
        return self.get_all(collection)

    def delete(self, key: str, collection: str = "embeddings") -> bool:
        return bool(self.client.delete(self._key(key, collection)))

    async def adelete(self, key: str, collection: str = "embeddings") -> bool:
        return self.delete(key, collection)


class DualEmbedding(BaseEmbedding):
    """LlamaIndex embedding with the tiny duck-typed API used by FAISS."""

    _delegate: BaseEmbedding = PrivateAttr()

    def __init__(self, delegate: BaseEmbedding, model_name: str, embeddings_cache: BaseKVStore):
        super().__init__(
            model_name=model_name,
            embed_batch_size=delegate.embed_batch_size,
            embeddings_cache=embeddings_cache,
        )
        self._delegate = delegate

    def _get_query_embedding(self, query: str) -> list[float]:
        return self._delegate.get_query_embedding(query)

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return await self._delegate.aget_query_embedding(query)

    def _get_text_embedding(self, text: str) -> list[float]:
        return self._delegate.get_text_embedding(text)

    async def _aget_text_embedding(self, text: str) -> list[float]:
        return await self._delegate.aget_text_embedding(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.get_text_embedding_batch(texts)

    def embed_query(self, text: str) -> list[float]:
        return self.get_query_embedding(text)


class LegacyEmbeddingAdapter(LangChainEmbeddings):
    """Compatibility boundary for the out-of-scope legacy FAISS store."""

    def __init__(self, delegate: DualEmbedding):
        self.delegate = delegate

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.delegate.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self.delegate.embed_query(text)


class LazyProviderEmbedding(BaseEmbedding):
    """Keep local transformer loading lazy, as the previous RAG service did."""

    _factory: Any = PrivateAttr()
    _delegate: BaseEmbedding | None = PrivateAttr(default=None)

    def __init__(self, factory, model_name: str):
        super().__init__(model_name=model_name, embed_batch_size=10)
        self._factory = factory

    def _get_delegate(self) -> BaseEmbedding:
        if self._delegate is None:
            self._delegate = self._factory()
        assert self._delegate is not None
        return self._delegate

    def _get_query_embedding(self, query: str) -> list[float]:
        return self._get_delegate().get_query_embedding(query)

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return await self._get_delegate().aget_query_embedding(query)

    def _get_text_embedding(self, text: str) -> list[float]:
        return self._get_delegate().get_text_embedding(text)

    async def _aget_text_embedding(self, text: str) -> list[float]:
        return await self._get_delegate().aget_text_embedding(text)


@inject
@dataclass
class EmbeddingsService:
    """Embedding provider facade shared by LlamaIndex RAG and legacy FAISS."""

    _embeddings: DualEmbedding
    _legacy_embeddings: LegacyEmbeddingAdapter
    _store: BaseKVStore
    _profile: dict[str, Any]
    _embedding_dimension: int | None
    _cache_path: Path | None
    _cache_namespace: str | None

    def __init__(self):
        provider = (os.getenv("BABEL_AGENT_OS_EMBEDDING_PROVIDER") or "").strip().lower()
        if not provider:
            # The bootstrap process provisions the local model for every
            # installation.  Never switch to a remote provider implicitly
            # merely because an API key happens to be present.
            provider = "local"

        if provider in {"local", "huggingface", "nomic"}:
            model_id = os.getenv(
                "BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL",
                "nomic-ai/nomic-embed-text-v1.5",
            )
            model_name = model_id
            # The cache belongs to the installation, rather than to a user
            # profile or the current working directory.  A relative value in
            # .env is resolved from the API project root so launching Flask
            # from a different directory cannot redirect a 500 MB+ model into
            # a global/default cache.
            cache_folder = str(
                _resolve_project_model_cache_dir(
                    os.getenv("BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL_CACHE_DIR")
                )
            )
            source = (os.getenv("BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE") or "huggingface").strip().lower()
            if source not in {"huggingface", "modelscope"}:
                raise RuntimeError(
                    "Unsupported local embedding source. Use huggingface or modelscope in "
                    "BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE."
                )
            # Prefer an already complete local artifact, even when the source
            # flag says ``huggingface``.  The project ships/keeps the local
            # model cache outside the source tree; changing the adapter must
            # not trigger a new download.
            model_path = _find_bundled_model(model_name) or _find_existing_local_model(
                model_name, cache_folder
            )
            allow_download = _is_truthy_value(
                os.getenv("BABEL_AGENT_OS_EMBEDDING_ALLOW_DOWNLOAD")
                or _get_runtime_config_value("BABEL_AGENT_OS_EMBEDDING_ALLOW_DOWNLOAD", "True")
            )
            if model_path:
                model_name = model_path
                cache_folder = None
            elif allow_download and source == "modelscope":
                model_name = _ensure_modelscope_model(model_name, cache_folder)
                cache_folder = None
            elif not allow_download:
                raise RuntimeError(
                    "本地 Embedding 模型未找到。请先运行启动初始化流程，或显式配置 "
                    "BABEL_AGENT_OS_EMBEDDING_PROVIDER=ollama/openai。默认不会从 Hugging Face 自动下载。"
                )
            dimension_hint = _embedding_dimension_hint(model_name)
            profile = {
                "provider": provider,
                "model": model_id,
                "source": source,
                "pipeline_version": "llamaindex-rag-v1",
                "parser_profile": "file-extractor-v1",
                "chunker_profile": "recursive-text-v1",
                "embedding_dimension": dimension_hint,
            }
            delegate_factory = lambda: HuggingFaceEmbedding(
                model_name=model_name,
                cache_folder=cache_folder,
                trust_remote_code=False,
                normalize=True,
            )
        elif provider in {"openai", "openai-compatible", "openai_compatible", "ollama"}:
            if provider == "ollama":
                model_name = os.getenv(
                    "BABEL_AGENT_OS_OLLAMA_EMBEDDING_MODEL",
                    os.getenv("BABEL_AGENT_OS_EMBEDDING_MODEL", "nomic-embed-text"),
                )
                base_url = os.getenv(
                    "BABEL_AGENT_OS_OLLAMA_EMBEDDING_BASE_URL",
                    "http://127.0.0.1:11434/v1",
                )
                api_key = os.getenv("BABEL_AGENT_OS_OLLAMA_API_KEY", "ollama")
            else:
                model_name = os.getenv(
                    "BABEL_AGENT_OS_EMBEDDING_MODEL",
                    os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large"),
                )
                base_url = os.getenv("BABEL_AGENT_OS_EMBEDDING_BASE_URL") or os.getenv(
                    "OPENAI_API_BASE", ""
                )
                api_key = os.getenv("BABEL_AGENT_OS_EMBEDDING_API_KEY") or os.getenv(
                    "OPENAI_API_KEY"
                )
            profile = {
                "provider": provider,
                "model": model_name,
                "base_url": base_url,
                "pipeline_version": "llamaindex-rag-v1",
                "parser_profile": "file-extractor-v1",
                "chunker_profile": "recursive-text-v1",
                "embedding_dimension": _embedding_dimension_hint(model_name),
            }
            delegate_factory = lambda: OpenAIEmbedding(
                model=model_name,
                api_key=api_key,
                api_base=base_url,
            )
        else:
            raise RuntimeError(
                "Unsupported embedding provider. Use local, ollama, openai or openai-compatible in "
                "BABEL_AGENT_OS_EMBEDDING_PROVIDER."
            )

        fingerprint = _profile_fingerprint(profile)
        redis_provider = _get_runtime_config_value(
            "BABEL_AGENT_OS_REDIS_PROVIDER", RedisProvider.REDIS.value
        )
        if redis_provider == RedisProvider.LOCAL.value:
            cache_path = _get_runtime_config_value("BABEL_AGENT_OS_LOCAL_EMBEDDING_CACHE_DIR")
            if not cache_path:
                data_dir = _get_runtime_config_value("BABEL_AGENT_OS_LOCAL_DATA_DIR") or "./storage/local"
                cache_path = Path(str(data_dir)) / "embedding_cache"
            self._cache_path = Path(str(cache_path))
            self._cache_namespace = None
            store: BaseKVStore = _FileEmbeddingKVStore(self._cache_path / "llamaindex" / fingerprint)
        else:
            self._cache_path = None
            self._cache_namespace = f"babel:llamaindex:embedding:{fingerprint}"
            store = _RedisEmbeddingKVStore(redis_client, self._cache_namespace)

        delegate = LazyProviderEmbedding(delegate_factory, str(profile["model"]))

        self._store = store
        self._profile = {**profile, "fingerprint": fingerprint}
        self._embedding_dimension = (
            int(profile["embedding_dimension"])
            if isinstance(profile.get("embedding_dimension"), int)
            else None
        )
        self._embeddings = DualEmbedding(delegate, str(profile["model"]), store)
        self._legacy_embeddings = LegacyEmbeddingAdapter(self._embeddings)

    @classmethod
    def calculate_token_count(cls, query: str) -> int:
        encoding = tiktoken.encoding_for_model("gpt-3.5")
        return len(encoding.encode(query))

    @property
    def store(self) -> BaseKVStore:
        return self._store

    @property
    def embeddings(self) -> LegacyEmbeddingAdapter:
        return self._legacy_embeddings

    @property
    def llama_embeddings(self) -> DualEmbedding:
        return self._embeddings

    @property
    def profile(self) -> dict[str, Any]:
        return dict(self._profile)

    @property
    def fingerprint(self) -> str:
        return str(self._profile["fingerprint"])

    @property
    def embedding_dimension(self) -> int | None:
        return self._embedding_dimension

    def record_dimension(self, dimension: int) -> None:
        if dimension > 0:
            self._embedding_dimension = dimension

    def clear_cache(self) -> int:
        """Clear embedding result caches without touching model artifacts."""
        removed = 0
        if self._cache_path is not None:
            for path in (
                self._cache_path / "llamaindex" / self.fingerprint,
                self._cache_path,
            ):
                if not path.exists():
                    continue
                for entry in path.glob("*"):
                    if entry.is_file():
                        entry.unlink(missing_ok=True)
                        removed += 1
            # Legacy cache files are flat JSON blobs. Keep the directory itself.
            for entry in self._cache_path.glob("*"):
                if entry.is_file() and entry.suffix in {"", ".json"}:
                    entry.unlink(missing_ok=True)
                    removed += 1
        elif self._cache_namespace:
            try:
                keys = list(redis_client.scan_iter(match=f"{self._cache_namespace}:*"))
                if keys:
                    removed = int(redis_client.delete(*keys))  # type: ignore[arg-type]
            except Exception:
                removed = 0
        return removed


def _profile_fingerprint(profile: dict[str, Any]) -> str:
    payload = json.dumps(profile, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def _embedding_dimension_hint(model_name: str) -> int | None:
    configured = os.getenv("BABEL_AGENT_OS_EMBEDDING_DIMENSION")
    if configured and configured.isdigit():
        return int(configured)
    known = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-ada-002": 1536,
    }
    if model_name in known:
        return known[model_name]
    config_path = Path(model_name) / "config.json"
    if config_path.is_file():
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
            for key in ("projection_dim", "hidden_size", "dim"):
                if isinstance(config.get(key), int):
                    return int(config[key])
        except (OSError, ValueError):
            pass
    return None


def _is_truthy_env(key: str) -> bool:
    return _is_truthy_value(os.getenv(key))


def _is_truthy_value(value: object) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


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


def _resolve_project_model_cache_dir(cache_folder: str | None) -> Path:
    """Resolve the local model cache independently of the launch directory."""
    project_root = Path(__file__).resolve().parents[2]
    if not cache_folder:
        return project_root.parent / ".runtime" / "models"

    configured = Path(cache_folder).expanduser()
    if configured.is_absolute():
        return configured
    return (project_root / configured).resolve()


def _find_existing_local_model(model_id: str, cache_folder: str | None) -> str | None:
    """Locate a complete model already present in either local cache layout."""
    if "/" not in model_id:
        return None
    project_root = Path(__file__).resolve().parents[2]
    roots: list[Path] = []
    if cache_folder:
        roots.append(_resolve_project_model_cache_dir(cache_folder))
    roots.append(project_root / "storage" / "local" / "embedding_models")
    # The bootstrap-managed runtime cache is shared by all local users and is
    # deliberately outside the source tree.  Include it even when the env
    # file has not been loaded yet (for example during a CLI bootstrap).
    roots.append(_resolve_project_model_cache_dir(None))
    # A model downloaded by HuggingFace is normally stored in the user's hub
    # cache, not in the project runtime cache.  Treat that cache as a local
    # artifact too: starting the application must not fail or re-download a
    # model that is already complete on disk.
    hf_home = Path(os.getenv("HF_HOME") or (Path.home() / ".cache" / "huggingface")).expanduser()
    hf_hub_cache = (
        os.getenv("HF_HUB_CACHE")
        or os.getenv("HUGGINGFACE_HUB_CACHE")
        or (hf_home / "hub")
    )
    roots.append(Path(hf_hub_cache).expanduser())
    model_key = model_id.replace("/", "--")
    for root in roots:
        for candidate in (
            root / "modelscope" / model_key,
            root / "huggingface" / f"models--{model_key}",
            root / f"models--{model_key}",
        ):
            if _is_complete_embedding_model(candidate):
                return str(candidate)
            snapshots = candidate / "snapshots"
            if snapshots.is_dir():
                for snapshot in sorted(path for path in snapshots.iterdir() if path.is_dir()):
                    if _is_complete_embedding_model(snapshot):
                        return str(snapshot)
    return None


def _is_complete_embedding_model(path: Path) -> bool:
    return (
        path.is_dir()
        and (path / "config.json").is_file()
        and (path / "modules.json").is_file()
        and (path / "1_Pooling" / "config.json").is_file()
        and (path / "model.safetensors").is_file()
        and (path / "model.safetensors").stat().st_size > 1_000_000
    )


def _ensure_modelscope_model(model_id: str, cache_folder: str | None) -> str:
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
    missing = [name for name in _MODELSCOPE_FILES if "/" not in name and name not in files]
    if missing:
        raise RuntimeError(f"ModelScope model is missing required files: {missing}")

    for filename in _MODELSCOPE_FILES:
        target = model_dir / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        file_url = (
            f"{_MODELSCOPE_ENDPOINT}/api/v1/models/{quote(model_id, safe='')}"
            f"/repo?Revision=master&FilePath={quote(filename, safe='/')}"
        )
        request = Request(file_url, headers={"User-Agent": "Babel-Agent-OS/1.0"})
        with urlopen(request, timeout=120) as response, target.open("wb") as output:
            output.write(response.read())
    marker.write_text("complete", encoding="utf-8")
    return str(model_dir)


def ensure_local_embedding_model(
    model_id: str | None = None,
    source: str | None = None,
    cache_folder: str | None = None,
) -> str:
    """Ensure the configured local embedding model is available in project runtime.

    Bootstrap and platform-specific start scripts call this function before
    Flask is started.  Keeping the download here makes the Windows, macOS and
    Linux paths use the same cache layout and mirror selection logic.
    """
    model_id = (
        model_id
        or os.getenv("BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL")
        or "nomic-ai/nomic-embed-text-v1.5"
    ).strip()
    source = (
        source
        or os.getenv("BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE")
        or "huggingface"
    ).strip().lower()
    if source not in {"huggingface", "modelscope"}:
        raise RuntimeError("Unsupported local embedding source. Use huggingface or modelscope.")

    cache_root = _resolve_project_model_cache_dir(
        cache_folder or os.getenv("BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL_CACHE_DIR")
    )
    existing = _find_bundled_model(model_id) or _find_existing_local_model(
        model_id, str(cache_root)
    )
    if existing:
        return existing

    if source == "modelscope":
        return _ensure_modelscope_model(model_id, str(cache_root))

    # Hugging Face Hub honors HF_ENDPOINT (including hf-mirror.com) and keeps
    # the snapshot under the caller-provided project runtime cache.
    try:
        from huggingface_hub import snapshot_download

        snapshot_download(repo_id=model_id, cache_dir=str(cache_root))
    except Exception as exc:  # noqa: BLE001 - preserve an actionable startup error
        endpoint = os.getenv("HF_ENDPOINT") or "https://huggingface.co"
        raise RuntimeError(
            f"Could not download local embedding model {model_id} from {endpoint}. "
            "Check network/mirror settings or provide a complete project-local model cache."
        ) from exc

    existing = _find_existing_local_model(model_id, str(cache_root))
    if not existing:
        raise RuntimeError(
            f"Downloaded embedding model {model_id}, but its snapshot is incomplete in {cache_root}."
        )
    return existing
