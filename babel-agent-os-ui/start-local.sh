#!/usr/bin/env bash
set -euo pipefail

UI_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOST="${BABEL_AGENT_OS_UI_HOST:-127.0.0.1}"
PORT="${BABEL_AGENT_OS_UI_PORT:-52300}"
NPM_BIN="${NPM_BIN:-npm}"

command -v "$NPM_BIN" >/dev/null 2>&1 || { echo "npm is not installed." >&2; exit 1; }
cd "$UI_DIR"

if [[ ! -x "$UI_DIR/node_modules/.bin/vite" ]]; then
  echo "Installing frontend packages; progress will appear below."
  "$NPM_BIN" ci --progress=true --loglevel=info --replace-registry-host=always --registry "${NPM_CONFIG_REGISTRY:-https://registry.npmjs.org}"
fi

exec "$NPM_BIN" run dev -- --host "$HOST" --port "$PORT"
