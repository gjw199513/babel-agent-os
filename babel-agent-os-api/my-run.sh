#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required. Install it first: https://docs.astral.sh/uv/" >&2
  exit 1
fi

export FLASK_APP="${FLASK_APP:-app.http.app}"
export FLASK_ENV="${FLASK_ENV:-development}"
export FLASK_DEBUG="${FLASK_DEBUG:-1}"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-52301}"

exec uv run flask --app "$FLASK_APP" run --host "$HOST" --port "$PORT" --debug "$@"
