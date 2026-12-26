#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
META_ROOT="${BABEL_AGENT_OS_GITEE_META_DIR:-$ROOT_DIR/.git/gitee-repos}"

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <api|ui|docker> <git-command> [args...]" >&2
  echo "Example: $0 api status" >&2
  exit 2
fi

case "$1" in
  api) WORKTREE="$ROOT_DIR/babel-agent-os-api" ;;
  ui) WORKTREE="$ROOT_DIR/babel-agent-os-ui" ;;
  docker) WORKTREE="$ROOT_DIR/babel-agent-os-docker" ;;
  *) echo "Unknown project: $1" >&2; exit 2 ;;
esac

PROJECT="$1"
shift
GIT_DIR="$META_ROOT/babel-agent-os-$PROJECT.git"

if [[ ! -d "$GIT_DIR" ]]; then
  echo "Gitee Git metadata not found: $GIT_DIR" >&2
  echo "The top-level repository has not been initialized with the dual-Git layout yet." >&2
  exit 1
fi

exec git --git-dir="$GIT_DIR" --work-tree="$WORKTREE" "$@"
