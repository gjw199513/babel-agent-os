#!/usr/bin/env bash
set -euo pipefail

API_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOST="${BABEL_AGENT_OS_API_HOST:-127.0.0.1}"
PORT="${BABEL_AGENT_OS_API_PORT:-52301}"
UV_BIN="${UV_BIN:-uv}"

if [[ ! -x "$API_DIR/.venv/bin/python" ]]; then
  echo "API environment is not ready. Run the root bootstrap script first." >&2
  exit 1
fi

if [[ "$UV_BIN" == */* ]]; then
  [[ -x "$UV_BIN" ]] || { echo "UV executable not found: $UV_BIN" >&2; exit 1; }
else
  command -v "$UV_BIN" >/dev/null 2>&1 || { echo "UV is not installed." >&2; exit 1; }
fi

cd "$API_DIR"
"$UV_BIN" run --no-sync --project "$API_DIR" python scripts/prepare_embedding_model.py
exec "$UV_BIN" run --no-sync --project "$API_DIR" flask --app app.http.app run \
  --host "$HOST" --port "$PORT" --debug
