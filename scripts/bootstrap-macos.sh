#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_DIR="$ROOT_DIR/babel-agent-os-api"
UI_DIR="$ROOT_DIR/babel-agent-os-ui"
RUNTIME_DIR="$ROOT_DIR/.runtime"
LOG_DIR="$RUNTIME_DIR/logs"
STARTUP_LOG="$LOG_DIR/startup.log"
API_URL="http://127.0.0.1:52301/runtime/bootstrap-status"
UI_URL="http://127.0.0.1:52300"

# Keep one easy-to-find diagnostic file for the latest launch attempt. It is
# intentionally overwritten on every start so users only need to send one
# stable path to the developer when startup fails.
mkdir -p "$LOG_DIR"
: > "$STARTUP_LOG"
exec > >(tee "$STARTUP_LOG") 2>&1

API_PID=""
UI_PID=""
cleanup() {
  local status=$?
  trap - EXIT INT TERM
  [[ -n "$API_PID" ]] && kill "$API_PID" 2>/dev/null || true
  [[ -n "$UI_PID" ]] && kill "$UI_PID" 2>/dev/null || true
  # Ctrl+C is an intentional manual shutdown after a successful launch, not
  # a bootstrap failure that should be reported to the developer.
  if [[ "$status" -ne 0 && "$status" -ne 130 ]]; then
    echo
    echo "Babel Agent OS startup failed (exit code: $status)."
    echo "Please send this file to the developer: $STARTUP_LOG"
  fi
  exit "$status"
}
trap cleanup EXIT INT TERM

# Keep the bootstrap toolchain and its caches inside this project. This avoids
# changing or depending on another project's global Python, UV, Node or npm
# state.
export UV_PYTHON_INSTALL_DIR="$RUNTIME_DIR/python"
export UV_PYTHON_BIN_DIR="$RUNTIME_DIR/python-bin"
export UV_CACHE_DIR="$RUNTIME_DIR/uv-cache"
export UV_HTTP_TIMEOUT=180
export UV_HTTP_CONNECT_TIMEOUT=30
export UV_HTTP_RETRIES=8
export NPM_CONFIG_CACHE="$RUNTIME_DIR/npm-cache"
export HF_HOME="$RUNTIME_DIR/huggingface"

# Some networks serve the registry over IPv4 but refuse Node.js IPv6
# connections. Browsers usually fall back automatically; npm may not.
if [[ "${NODE_OPTIONS:-}" != *"--dns-result-order"* ]]; then
  export NODE_OPTIONS="${NODE_OPTIONS:-} --dns-result-order=ipv4first"
fi

if [[ ! -d "$API_DIR" || ! -d "$UI_DIR" ]]; then
  echo "This script must run from the project root." >&2
  exit 1
fi

step() { echo; echo "[$1/9] $2"; }

detect_global_network() {
  local network_override="${BABEL_AGENT_OS_NETWORK:-${BABEL_AGENT_OS_REGION:-auto}}"
  case "$network_override" in
    global) return 0 ;;
    cn) return 1 ;;
  esac

  local google_ok=0 huggingface_ok=0
  /usr/bin/curl -fsSL --max-time 6 -o /dev/null https://www.google.com/generate_204 && google_ok=1 || true
  /usr/bin/curl -fsSL --max-time 6 -o /dev/null \
    https://huggingface.co/api/models/nomic-ai/nomic-embed-text-v1.5 && huggingface_ok=1 || true
  [[ "$google_ok" == 1 && "$huggingface_ok" == 1 ]]
}

configure_network() {
  if detect_global_network; then
    export BABEL_AGENT_OS_NETWORK=global
    unset UV_DEFAULT_INDEX UV_INDEX_URL UV_PYTHON_INSTALL_MIRROR NPM_CONFIG_REGISTRY HF_ENDPOINT
    unset GIT_CONFIG_COUNT GIT_CONFIG_KEY_0 GIT_CONFIG_VALUE_0
    echo "Network: international endpoints available; using native Git, PyPI, npm and Hugging Face."
    echo "Sources: Node.js=nodejs.org | PyPI=pypi.org | npm=registry.npmjs.org | models=huggingface.co"
  else
    export BABEL_AGENT_OS_NETWORK=cn
    export UV_DEFAULT_INDEX="https://mirrors.cloud.tencent.com/pypi/simple/"
    export UV_INDEX_URL="$UV_DEFAULT_INDEX"
    export UV_PYTHON_INSTALL_MIRROR="https://ghfast.top/https://github.com/astral-sh/python-build-standalone/releases/download"
    export NPM_CONFIG_REGISTRY="https://registry.npmmirror.com"
    export HF_ENDPOINT="https://hf-mirror.com"
    export GIT_CONFIG_COUNT=1
    export GIT_CONFIG_KEY_0='url.https://ghfast.top/https://github.com/.insteadOf'
    export GIT_CONFIG_VALUE_0='https://github.com/'
    echo "Network: international endpoints unavailable; using Tencent PyPI, ghfast.top, npmmirror and hf-mirror."
    echo "Sources: Node.js=cdn.npmmirror.com | PyPI=mirrors.cloud.tencent.com | npm=registry.npmmirror.com | models=hf-mirror.com"
  fi
  echo "Node.js network mode: IPv4 first (for networks that reject IPv6 connections)."
  export HF_HUB_DISABLE_TELEMETRY=1
}

run_with_retry() {
  local label="$1" attempts="$2" attempt status
  shift 2
  for ((attempt = 1; attempt <= attempts; attempt++)); do
    echo "$label (attempt $attempt/$attempts)..."
    if "$@"; then
      return 0
    else
      status=$?
    fi
    if (( attempt < attempts )); then
      echo "$label failed with exit code $status; retrying from the project cache..." >&2
      sleep $((attempt * 5 < 15 ? attempt * 5 : 15))
    fi
  done
  return "$status"
}

export_locked_requirements() {
  uv export --project "$API_DIR" --dev --frozen --no-hashes --no-emit-project \
    --output-file "$RUNTIME_DIR/api-requirements.txt" >/dev/null
}

install_frontend_dependencies() {
  local registry="${NPM_CONFIG_REGISTRY:-https://registry.npmjs.org}"
  (
    cd "$UI_DIR"
    echo "npm registry: $registry"
    echo "npm is downloading and unpacking frontend packages; progress will appear below. This may take a few minutes on the first run."
    if npm ci --no-audit --no-fund --prefer-offline --progress=true --loglevel=info --replace-registry-host=always --maxsockets=4 --fetch-retries=5 --fetch-retry-factor=2 --fetch-retry-mintimeout=2000 --fetch-retry-maxtimeout=30000 --registry "$registry"; then
      exit 0
    fi
    echo "npm ci could not use package-lock.json; falling back to npm install without rewriting the lockfile..." >&2
    echo "npm is retrying with the project package manifest; progress will appear below."
    npm install --no-package-lock --no-audit --no-fund --prefer-offline --progress=true --loglevel=info --replace-registry-host=always --maxsockets=4 --fetch-retries=5 --fetch-retry-factor=2 --fetch-retry-mintimeout=2000 --fetch-retry-maxtimeout=30000 --registry "$registry"
  )
}

install_uv_from_release() {
  local arch asset release_base latest_url version archive extract_dir uv_path
  arch="$(uname -m)"
  case "$arch" in
    arm64) asset="uv-aarch64-apple-darwin.tar.gz" ;;
    x86_64) asset="uv-x86_64-apple-darwin.tar.gz" ;;
    *) echo "Unsupported macOS architecture: $arch" >&2; return 1 ;;
  esac

  if [[ "$BABEL_AGENT_OS_NETWORK" == global ]]; then
    release_base="https://github.com/astral-sh/uv/releases"
  else
    release_base="https://ghfast.top/https://github.com/astral-sh/uv/releases"
  fi
  latest_url="$(/usr/bin/curl -fL --retry 3 --retry-delay 2 --connect-timeout 30 --max-time 120 -sS -o /dev/null -w '%{url_effective}' \
    "$release_base/latest")"
  version="${latest_url##*/}"
  [[ "$version" == 0.* ]] || { echo "Could not resolve the latest UV release." >&2; return 1; }

  extract_dir="$RUNTIME_DIR/uv"
  mkdir -p "$extract_dir"
  archive="$extract_dir/$asset"
  echo "Downloading UV $version from the selected release endpoint..."
  /usr/bin/curl -fL --retry 3 --retry-delay 2 --connect-timeout 30 --max-time 180 \
    "$release_base/download/$version/$asset" -o "$archive"
  tar -xzf "$archive" -C "$extract_dir"
  uv_path="$(find "$extract_dir" -type f -name uv -print -quit)"
  [[ -n "$uv_path" ]] || { echo "UV executable was not found after extraction." >&2; return 1; }
  chmod +x "$uv_path"
  export PATH="$(dirname "$uv_path"):$PATH"
}

ensure_uv() {
  local local_uv
  local_uv="$(find "$RUNTIME_DIR/uv" -type f -name uv -perm -111 -print -quit 2>/dev/null || true)"
  if [[ -n "$local_uv" ]]; then
    export PATH="$(dirname "$local_uv"):$PATH"
    return
  fi
  step 2 "Installing UV (only if it is missing)"
  install_uv_from_release
  if ! command -v uv >/dev/null 2>&1; then
    echo "UV installation failed. Check the network and retry." >&2
    exit 1
  fi
}

ensure_node() {
  local local_node local_node_bin
  local_node="$(find "$RUNTIME_DIR/node" -type f -path '*/bin/node' -perm -111 -print 2>/dev/null | while IFS= read -r candidate; do
    major="$("$candidate" --version 2>/dev/null | sed -E 's/^v([0-9]+).*$/\1/')"
    if [[ "$major" =~ ^[0-9]+$ && "$major" -ge 22 ]]; then
      echo "$candidate"
      break
    fi
  done)"
  if [[ -n "$local_node" && -x "${local_node%/node}/npm" ]]; then
    local_node_bin="${local_node%/node}"
    export PATH="$local_node_bin:$PATH"
    return
  fi
  step 4 "Installing Node.js 22 (only if Node.js 22 is missing)"
  local arch node_arch base checksums node_file expected actual archive node_dir
  arch="$(uname -m)"
  case "$arch" in
    arm64) node_arch="arm64" ;;
    x86_64) node_arch="x64" ;;
    *) echo "Unsupported macOS architecture: $arch" >&2; exit 1 ;;
  esac
  if [[ "$BABEL_AGENT_OS_NETWORK" == global ]]; then
    base="https://nodejs.org/dist/latest-v22.x"
  else
    base="https://cdn.npmmirror.com/binaries/node/latest-v22.x"
  fi
  mkdir -p "$RUNTIME_DIR/node"
  checksums="$(/usr/bin/curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 30 --max-time 180 "$base/SHASUMS256.txt")"
  node_file="$(printf '%s\n' "$checksums" | awk -v suffix="darwin-${node_arch}.tar.gz" '$2 ~ suffix "\$" {print $2; exit}')"
  expected="$(printf '%s\n' "$checksums" | awk -v file="$node_file" '$2 == file {print $1; exit}')"
  [[ -n "$node_file" && -n "$expected" ]] || { echo "Could not resolve Node.js 22 archive." >&2; exit 1; }
  archive="$RUNTIME_DIR/node/$node_file"
  echo "Downloading Node.js archive..."
  /usr/bin/curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 30 --max-time 180 \
    "$base/$node_file" -o "$archive"
  echo "Node.js archive downloaded."
  actual="$(shasum -a 256 "$archive" | awk '{print $1}')"
  [[ "$actual" == "$expected" ]] || { echo "Node.js checksum verification failed." >&2; exit 1; }
  tar -xzf "$archive" -C "$RUNTIME_DIR/node"
  node_dir="${node_file%.tar.gz}"
  export PATH="$RUNTIME_DIR/node/$node_dir/bin:$PATH"
  command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1 || {
    echo "Node.js installation failed." >&2
    exit 1
  }
}

ensure_env_line() {
  local file="$1" key="$2" value="$3"
  touch "$file"
  if ! /usr/bin/grep -qE "^${key}=" "$file"; then
    printf '%s=%s\n' "$key" "$value" >> "$file"
  fi
}

set_env_line() {
  local file="$1" key="$2" value="$3"
  touch "$file"
  if /usr/bin/grep -qE "^${key}=" "$file"; then
    /usr/bin/sed -i '' "s|^${key}=.*$|${key}=${value}|" "$file"
  else
    printf '%s=%s\n' "$key" "$value" >> "$file"
  fi
}

prepare_environment() {
  step 5 "Preparing local configuration and installing project dependencies"
  umask 077
  local local_embedding_source="${BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE:-}"
  if [[ -z "$local_embedding_source" ]]; then
    local_embedding_source="huggingface"
    [[ "$BABEL_AGENT_OS_NETWORK" == cn ]] && local_embedding_source="modelscope"
  fi
  if [[ ! -f "$API_DIR/.env" ]]; then
    local jwt_secret
    jwt_secret="$(/usr/bin/openssl rand -hex 32)"
    printf '%s\n' \
      'BABEL_AGENT_OS_PROFILE=local' \
      'BABEL_AGENT_OS_LOCAL_DATABASE_PROVIDER=sqlite' \
      'BABEL_AGENT_OS_LOCAL_STORAGE_PROVIDER=local' \
      'BABEL_AGENT_OS_LOCAL_VECTOR_PROVIDER=qdrant' \
      'BABEL_AGENT_OS_LOCAL_TASK_PROVIDER=local' \
      'BABEL_AGENT_OS_LOCAL_REDIS_PROVIDER=local' \
      'BABEL_AGENT_OS_LOCAL_AGENT_EVENT_PROVIDER=local' \
      'BABEL_AGENT_OS_EMBEDDING_PROVIDER=local' \
      "BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE=$local_embedding_source" \
      'BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL=nomic-ai/nomic-embed-text-v1.5' \
      'FLASK_ENV=development' \
      'FLASK_DEBUG=1' \
      "JWT_SECRET_KEY=$jwt_secret" \
      'WTF_CSRF_ENABLED=False' \
      'SQLALCHEMY_ECHO=False' > "$API_DIR/.env"
  else
    ensure_env_line "$API_DIR/.env" BABEL_AGENT_OS_EMBEDDING_PROVIDER local
    set_env_line "$API_DIR/.env" BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE "$local_embedding_source"
    ensure_env_line "$API_DIR/.env" BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL nomic-ai/nomic-embed-text-v1.5
  fi
  ensure_env_line "$API_DIR/.env" BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL_CACHE_DIR ../.runtime/models
  set_env_line "$API_DIR/.env" BABEL_AGENT_OS_EMBEDDING_ALLOW_DOWNLOAD true
  set_env_line "$API_DIR/.env" TRANSFORMERS_OFFLINE 0
  if [[ ! -f "$UI_DIR/.env.local" ]]; then
    printf '%s\n' \
      'VITE_API_PREFIX=http://127.0.0.1:52301' \
      'VITE_RUNTIME_PROFILE=local' > "$UI_DIR/.env.local"
  fi

  if find "$UV_PYTHON_INSTALL_DIR" -type f -name python3.12 -print -quit 2>/dev/null | /usr/bin/grep -q .; then
    echo "Project Python 3.12 is already installed; skipping Python download."
  else
    run_with_retry "Installing project-local Python 3.12" 3 uv python install 3.12
  fi
  local venv_python="$API_DIR/.venv/bin/python"
  if [[ ! -x "$venv_python" ]]; then
    run_with_retry "Creating the API virtual environment" 3 \
      uv venv --python 3.12 "$API_DIR/.venv"
  fi
  local requirements_file="$RUNTIME_DIR/api-requirements.txt"
  run_with_retry "Exporting locked Python dependencies" 2 \
    export_locked_requirements
  local python_index="${UV_DEFAULT_INDEX:-https://pypi.org/simple}"
  run_with_retry "Installing Python dependencies from the selected index" 3 \
    uv pip sync --python "$venv_python" --default-index "$python_index" "$requirements_file"
  local frontend_lock="$UI_DIR/package-lock.json"
  local frontend_lock_marker="$RUNTIME_DIR/ui-package-lock.sha256"
  local frontend_lock_hash=""
  if [[ -f "$frontend_lock" ]]; then
    frontend_lock_hash="$(shasum -a 256 "$frontend_lock" | awk '{print $1}')"
  fi
  if [[ ! -x "$UI_DIR/node_modules/.bin/vite" || -z "$frontend_lock_hash" || ! -f "$frontend_lock_marker" || "$(cat "$frontend_lock_marker")" != "$frontend_lock_hash" ]]; then
    echo "Frontend lockfile changed or dependencies are missing; reconciling frontend dependencies."
    run_with_retry "Installing frontend dependencies" 3 \
      install_frontend_dependencies
    printf '%s\n' "$frontend_lock_hash" > "$frontend_lock_marker"
  else
    echo "Frontend dependencies already installed; skipping npm ci."
  fi
}

http_ready() {
  /usr/bin/curl -fsSL --max-time 2 -o /dev/null "$1"
}

wait_for_http() {
  local url="$1" label="$2" pid="$3" timeout="${4:-300}" i
  for ((i = 1; i <= timeout; i++)); do
    if http_ready "$url"; then
      echo "$label is ready."
      return 0
    fi
    if [[ -n "$pid" ]] && ! kill -0 "$pid" 2>/dev/null; then
      echo "$label process exited before becoming ready (pid: $pid). Check $LOG_DIR." >&2
      return 1
    fi
    if (( i % 15 == 0 )); then
      echo "$label is still starting (${i}s elapsed)..."
    fi
    sleep 1
  done
  echo "$label did not become ready within ${timeout}s. Check $LOG_DIR." >&2
  return 1
}

configure_network
step 1 "Checking network access and selecting mirrors"
ensure_uv
step 3 "Checking local toolchain"
ensure_node
prepare_environment

step 6 "Starting API"
if http_ready "$API_URL"; then
  echo "API is already running."
else
  UV_BIN="$(command -v uv)" BABEL_AGENT_OS_API_HOST=127.0.0.1 BABEL_AGENT_OS_API_PORT=52301 \
    bash "$API_DIR/start-local.sh" >"$LOG_DIR/api.log" 2>&1 &
  API_PID=$!
  wait_for_http "$API_URL" "API" "$API_PID" 300
fi

step 7 "Starting UI after API health check"
if http_ready "$UI_URL"; then
  echo "UI is already running."
else
  BABEL_AGENT_OS_UI_HOST=127.0.0.1 BABEL_AGENT_OS_UI_PORT=52300 \
    bash "$UI_DIR/start-local.sh" >"$LOG_DIR/ui.log" 2>&1 &
  UI_PID=$!
  wait_for_http "$UI_URL" "UI" "$UI_PID" 120
fi

step 8 "Opening the local application"
open "$UI_URL" >/dev/null 2>&1 || true
echo "API: $API_URL"
echo "UI:  $UI_URL"
echo "Logs: $LOG_DIR"

step 9 "Startup complete"
if [[ -n "$API_PID" || -n "$UI_PID" ]]; then
  wait ${API_PID:-$UI_PID} ${UI_PID:-$API_PID}
fi
