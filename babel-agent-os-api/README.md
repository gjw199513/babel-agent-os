# Babel AgentOS API

[English](README.md) | [中文](README.zh-CN.md)

The Python 3.12 and Flask backend for Babel AgentOS. It provides HTTP APIs and runtime services for accounts, AI applications, conversations, workflows, knowledge bases, tools, model providers, files, publishing, and AgentOS features.

## Quick start

Requirements: Python 3.12 and [UV](https://docs.astral.sh/uv/).

```bash
uv sync --dev
cp .env.example .env
./my-run.sh
```

The API listens on <http://127.0.0.1:52301>. Override the bind address or port when needed:

```bash
HOST=127.0.0.1 PORT=52302 ./my-run.sh
```

Direct Flask command:

```bash
uv run flask --app app.http.app run --host 127.0.0.1 --port 52301 --debug
```

The root project launchers prepare `.env`, the project-local Python runtime, dependencies, and local caches automatically.

## Main services

- Account registration, authentication, sessions, and local account state
- Language models, embeddings, provider configuration, and runtime profiles
- AI applications, WebApps, conversations, messages, and long-term memory
- Visual workflows, structured services, debugging, traces, and version history
- Knowledge bases, documents, segments, retrieval, OCR, uploads, and file artifacts
- Built-in tools, API tools, MCP tools, prompts, and OpenAPI access
- Spec-to-Graph, multi-agent orchestration, model comparison, and code-first projects
- OAuth, platform integrations, audio extensions, analytics, and publishing channels

## Request architecture

```text
route → handler → schema → service → model / core runtime
```

- `internal/router/router.py` registers HTTP routes.
- `internal/handler/` handles requests and responses.
- `internal/schema/` validates request data.
- `internal/service/` contains business behavior and orchestration.
- `internal/model/` contains SQLAlchemy models.
- `internal/core/` contains agents, workflows, tools, models, memory, retrieval, and file processing.

## Runtime profiles

Set `BABEL_AGENT_OS_PROFILE` in `.env`.

| Profile | Database | Storage | Vector | Tasks | Redis-compatible state |
| --- | --- | --- | --- | --- | --- |
| `local` | SQLite | Local files | Qdrant Local | In-process | In-process |
| `enterprise` | PostgreSQL | MinIO | Weaviate | Celery | Redis |

Provider selections use profile-specific variables such as:

- `BABEL_AGENT_OS_LOCAL_DATABASE_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_STORAGE_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_VECTOR_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_TASK_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_REDIS_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_AGENT_EVENT_PROVIDER`

Local runtime data defaults to `storage/local/`. The local embedding model defaults to
`nomic-ai/nomic-embed-text-v1.5` and is prepared under the repository's sibling
`.runtime/models/` directory. `start-local.sh` and `start-local.ps1` verify and prepare
the model before Flask starts, using `HF_ENDPOINT` or ModelScope when configured.
The model cache is installation-local and is intentionally not committed to Git.

## Configuration

Copy `.env.example` to `.env`, then configure only the providers and integrations in use. Important groups include:

- Flask, JWT, API prefix, and local account settings
- database, storage, vector, task, Redis, and event-channel providers
- model and embedding providers
- OAuth and external tool integrations
- observability and tracing

Keep secrets and private endpoints out of tracked files. Do not commit `.env`, account data, databases, uploads, logs, or runtime caches.

## Directory map

```text
babel-agent-os-api/
├── app/http/app.py        # Flask and Celery entry point
├── config/                # Configuration loading and defaults
├── internal/router/       # Route registration
├── internal/handler/      # HTTP handlers
├── internal/schema/       # Request schemas
├── internal/service/      # Business services
├── internal/model/        # SQLAlchemy models
├── internal/core/         # AI and workflow runtime
├── internal/migration/    # Alembic migrations
├── pkg/                   # Shared response and utility packages
├── prompts/               # Runtime prompt templates
├── test/                  # Maintained backend tests
├── storage/local/         # Ignored local runtime data
├── pyproject.toml         # Project metadata and dependencies
└── uv.lock                # Reproducible dependency lock
```

## Tests

Run the maintained backend suite explicitly:

```bash
uv run --dev pytest -q test
```

Run a focused test file during development:

```bash
uv run --dev pytest -q test/path/to/test_file.py
```

Do not target the entire working directory with pytest. `storage/` can contain generated user projects with files named like tests.

## Database migrations

```bash
FLASK_APP=app/http/app.py uv run flask db upgrade
```

Create a migration after changing persisted models:

```bash
FLASK_APP=app/http/app.py uv run flask db migrate -m "describe the change"
```

Review generated migration files before applying or committing them.
