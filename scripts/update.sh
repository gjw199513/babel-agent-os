#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="check"
REMOTE=""
BRANCH=""
TAG=""

usage() {
  cat <<'EOF'
Usage: scripts/update.sh [--check|--apply] [--remote <name>] [--branch <name>|--tag <tag>]

Safely update a Babel AgentOS source checkout without overwriting local work.

Options:
  --check            Fetch and report whether a safe fast-forward update exists (default).
  --apply            Apply the update only when it is a clean fast-forward.
  --remote <name>    Git remote to use. Defaults to origin, then gitee, then github.
  --branch <name>    Remote branch to update from. Defaults to the current branch.
  --tag <tag>        Update to a release tag when it is a fast-forward from HEAD.
  -h, --help         Show this help.

The helper refuses to run when tracked or non-ignored untracked files exist.
It never runs git reset, git clean, stash, or an automatic conflict merge.
EOF
}

fail() {
  echo "Update stopped: $*" >&2
  exit 1
}

sync_local_database_schema() {
  local python_bin="$ROOT_DIR/babel-agent-os-api/.venv/bin/python"
  if [[ ! -x "$python_bin" ]]; then
    echo "Local API environment is not installed yet; database schema will be synchronized on first startup."
    return 0
  fi
  echo "Synchronizing the local SQLite schema..."
  (
    cd "$ROOT_DIR/babel-agent-os-api"
    "$python_bin" -c "from app.http.app import app; print('Local SQLite schema is ready.')"
  )
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check) MODE="check" ;;
    --apply) MODE="apply" ;;
    --remote)
      [[ $# -ge 2 ]] || fail "--remote requires a value"
      REMOTE="$2"
      shift
      ;;
    --branch)
      [[ $# -ge 2 ]] || fail "--branch requires a value"
      BRANCH="$2"
      shift
      ;;
    --tag)
      [[ $# -ge 2 ]] || fail "--tag requires a value"
      TAG="$2"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      usage >&2
      fail "unknown option: $1"
      ;;
  esac
  shift
done

[[ -z "$TAG" || -z "$BRANCH" ]] || fail "use either --branch or --tag, not both"
command -v git >/dev/null 2>&1 || fail "Git is required for source updates. Install Git and try again."
git -C "$ROOT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1 || fail "this script must run from a Git checkout"

HEAD_REF="$(git -C "$ROOT_DIR" symbolic-ref --quiet --short HEAD 2>/dev/null || true)"
[[ -n "$HEAD_REF" || -n "$TAG" ]] || fail "detached HEAD detected; rerun with --tag <release-tag> or switch to a branch first"

if [[ -z "$REMOTE" ]]; then
  for candidate in origin gitee github; do
    if git -C "$ROOT_DIR" remote get-url "$candidate" >/dev/null 2>&1; then
      REMOTE="$candidate"
      break
    fi
  done
fi
[[ -n "$REMOTE" ]] || fail "no Git remote found; pass --remote <name>"
git -C "$ROOT_DIR" remote get-url "$REMOTE" >/dev/null 2>&1 || fail "remote '$REMOTE' does not exist"

if [[ -z "$TAG" ]]; then
  BRANCH="${BRANCH:-$HEAD_REF}"
fi

STATUS="$(git -C "$ROOT_DIR" status --porcelain --untracked-files=all)"
if [[ -n "$STATUS" ]]; then
  echo "$STATUS" >&2
  fail "local changes detected. Commit them, move them to another branch, or copy the checkout before updating."
fi

echo "Checking Babel AgentOS source update"
echo "  current: $(git -C "$ROOT_DIR" rev-parse --short HEAD)${HEAD_REF:+ ($HEAD_REF)}"
echo "  remote:  $REMOTE ($(git -C "$ROOT_DIR" remote get-url "$REMOTE"))"
echo "  source:  ${TAG:+tag $TAG}${BRANCH:+branch $BRANCH}"
git -C "$ROOT_DIR" fetch --prune --tags "$REMOTE"

if [[ -n "$TAG" ]]; then
  TARGET="$(git -C "$ROOT_DIR" rev-parse --verify "refs/tags/$TAG^{commit}" 2>/dev/null || true)"
  TARGET_LABEL="tag $TAG"
else
  TARGET="$(git -C "$ROOT_DIR" rev-parse --verify "refs/remotes/$REMOTE/$BRANCH^{commit}" 2>/dev/null || true)"
  TARGET_LABEL="$REMOTE/$BRANCH"
fi
[[ -n "$TARGET" ]] || fail "cannot resolve $TARGET_LABEL after fetch"

HEAD_COMMIT="$(git -C "$ROOT_DIR" rev-parse HEAD)"
if [[ "$HEAD_COMMIT" == "$TARGET" ]]; then
  echo "Already up to date at $(git -C "$ROOT_DIR" rev-parse --short HEAD)."
  exit 0
fi

if ! git -C "$ROOT_DIR" merge-base --is-ancestor "$HEAD_COMMIT" "$TARGET"; then
  if git -C "$ROOT_DIR" merge-base --is-ancestor "$TARGET" "$HEAD_COMMIT"; then
    fail "local branch is ahead of $TARGET_LABEL. Push or preserve the local commits before updating."
  fi
  cat >&2 <<EOF
History has diverged from $TARGET_LABEL. No files were changed.

Create a safety branch, then resolve this intentionally:
  git switch -c babel-agent-os-local-$(date +%Y%m%d)
  git fetch $REMOTE --tags
  git rebase $TARGET_LABEL

If this checkout is an installation rather than a development copy, clone a fresh directory and keep this one as your backup.
EOF
  exit 1
fi

echo "Safe fast-forward available: $(git -C "$ROOT_DIR" rev-parse --short HEAD) → ${TARGET:0:7} ($TARGET_LABEL)"
git -C "$ROOT_DIR" diff --stat "$HEAD_COMMIT..$TARGET"

if [[ "$MODE" == "check" ]]; then
  echo "Check complete. Re-run with --apply to update source files."
  exit 0
fi

git -C "$ROOT_DIR" merge --ff-only "$TARGET"
echo "Updated to $(git -C "$ROOT_DIR" rev-parse --short HEAD)."
sync_local_database_schema
if [[ -f "$ROOT_DIR/VERSION" ]]; then
  echo "Product version: $(tr -d '[:space:]' < "$ROOT_DIR/VERSION")"
fi
echo "Run start.command or start.cmd next; dependency changes are reconciled during startup."
