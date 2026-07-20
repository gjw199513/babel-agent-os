#!/usr/bin/env python
"""Prepare the local embedding model in the repository runtime directory."""

import os
from pathlib import Path

from dotenv import load_dotenv

from internal.service.embeddings_service import ensure_local_embedding_model


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


if __name__ == "__main__":
    provider = (os.getenv("BABEL_AGENT_OS_EMBEDDING_PROVIDER") or "local").strip().lower()
    if provider not in {"local", "huggingface", "nomic"}:
        print(f"Skipping local embedding model preparation for provider: {provider}")
        raise SystemExit(0)
    model_path = ensure_local_embedding_model()
    print(f"Local embedding model is ready: {model_path}")
