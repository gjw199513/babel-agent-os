#!/usr/bin/env bash
set -u

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
"$ROOT_DIR/scripts/update.sh" --apply "$@"
STATUS=$?

if [[ -t 0 ]]; then
  echo
  read -r -p "Press Enter to close this window..." _ || true
fi

exit "$STATUS"
