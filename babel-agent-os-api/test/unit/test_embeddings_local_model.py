from pathlib import Path

from internal.service.embeddings_service import (
    _find_existing_local_model,
    _resolve_project_model_cache_dir,
    ensure_local_embedding_model,
)


def _write_complete_embedding_model(path: Path) -> None:
    (path / "1_Pooling").mkdir(parents=True)
    (path / "config.json").write_text("{}", encoding="utf-8")
    (path / "modules.json").write_text("[]", encoding="utf-8")
    (path / "1_Pooling" / "config.json").write_text("{}", encoding="utf-8")
    (path / "model.safetensors").write_bytes(b"0" * 1_000_001)


def test_finds_complete_model_in_default_huggingface_hub_cache(monkeypatch, tmp_path: Path):
    model_id = "example-org/example-embed"
    snapshot = (
        tmp_path
        / ".cache"
        / "huggingface"
        / "hub"
        / "models--example-org--example-embed"
        / "snapshots"
        / "revision"
    )
    _write_complete_embedding_model(snapshot)

    monkeypatch.delenv("HF_HOME", raising=False)
    monkeypatch.delenv("HF_HUB_CACHE", raising=False)
    monkeypatch.delenv("HUGGINGFACE_HUB_CACHE", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))

    assert _find_existing_local_model(model_id, None) == str(snapshot)


def test_finds_complete_model_in_configured_huggingface_hub_cache(monkeypatch, tmp_path: Path):
    model_id = "example-org/mirrored-embed"
    hub_cache = tmp_path / "mirror-cache"
    snapshot = hub_cache / "models--example-org--mirrored-embed" / "snapshots" / "revision"
    _write_complete_embedding_model(snapshot)

    monkeypatch.setenv("HF_HUB_CACHE", str(hub_cache))
    monkeypatch.delenv("HUGGINGFACE_HUB_CACHE", raising=False)

    assert _find_existing_local_model(model_id, None) == str(snapshot)


def test_relative_model_cache_is_resolved_from_api_project_not_working_directory(monkeypatch):
    monkeypatch.chdir("/")

    cache_dir = _resolve_project_model_cache_dir("../.runtime/models")

    assert cache_dir.name == "models"
    assert cache_dir.parent.name == ".runtime"
    assert cache_dir.parent.parent.name == "babel-agent-os"


def test_prepare_reuses_a_complete_project_local_model(tmp_path: Path):
    model_id = "example-org/local-embed"
    model_path = tmp_path / "models--example-org--local-embed" / "snapshots" / "revision"
    _write_complete_embedding_model(model_path)

    assert ensure_local_embedding_model(
        model_id, source="huggingface", cache_folder=str(tmp_path)
    ) == str(model_path)
