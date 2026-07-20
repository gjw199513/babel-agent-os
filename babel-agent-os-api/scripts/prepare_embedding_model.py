#!/usr/bin/env python
"""Prepare the local embedding model in the repository runtime directory."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# When PowerShell invokes this file by absolute path, Python puts only the
# ``scripts`` directory on ``sys.path``. Add the API project root explicitly so
# imports such as ``internal.service`` work from any caller's working folder.
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from internal.service.embeddings_service import ensure_local_embedding_model  # noqa: E402


load_dotenv(PROJECT_ROOT / ".env")


if __name__ == "__main__":
    provider = (os.getenv("BABEL_AGENT_OS_EMBEDDING_PROVIDER") or "local").strip().lower()
    if provider not in {"local", "huggingface", "nomic"}:
        print(f"Skipping local embedding model preparation for provider: {provider}")
        raise SystemExit(0)
    model_path = ensure_local_embedding_model()
    print(f"Local embedding model is ready: {model_path}")
