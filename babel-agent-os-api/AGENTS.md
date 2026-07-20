# AGENTS.md

## Scope

These instructions apply to the `babel-agent-os-api` repository only.

The parent `babel-agent-os` directory is a multi-repo workspace. Do not edit or commit `babel-agent-os-ui`, `babel-agent-os-docker`, or sibling folders from this repo unless the user explicitly asks for cross-repo work.

## Backend cross-platform and dependency compatibility

All backend code and dependencies must remain compatible with Windows, macOS, and Linux. This is a release requirement, not an optional follow-up task.

- Before adding or upgrading a backend library, verify that it supports all three platforms, the project's supported Python version, and the architectures we publish. Check its official package metadata, supported wheels/native dependencies, and any OS-specific prerequisites.
- After adding a dependency, run the lockfile/resolution and environment installation flow (`uv lock` and `uv sync` or the project's equivalent), then verify that the package can be imported and the API startup path still works. Do not rely only on a successful installation on the development machine.
- Do not import Unix-only modules such as `fcntl`, or assume POSIX shell commands, paths, signals, permissions, process behavior, or filesystem semantics in shared backend code. Use a cross-platform library or an explicit, tested platform adapter when the operating systems differ.
- For platform-sensitive behavior (file locks, subprocesses, paths, networking, native extensions, and model/runtime backends), add a focused regression test and document the Windows/macOS/Linux verification status. If a platform cannot be run locally, record the limitation and perform the strongest available static, package-metadata, and import-level checks before merging.
- A dependency is not considered accepted until its compatibility check and the affected backend tests are complete; document any unavoidable platform restriction and provide a supported fallback or a clear startup error.

Planning and product documents under `docs/` are reference material only. Do not treat them as active implementation requirements unless the user explicitly cites one for the current task.

## Project Shape

`babel-agent-os-api` is the Flask backend for the Babel Agent OS platform. It provides REST APIs for AI apps, conversations, workflows, assistants, datasets, tools, model providers, upload/storage, OpenAPI access, and built-in app/workflow catalogs.

Important entry points and layers:

- `app/http/app.py`: Flask application bootstrap. It loads `.env`, builds `Config`, creates the `Http` application, and exposes `celery`.
- `app/http/module.py`: dependency injection bindings.
- `internal/server/http.py`: `Http` subclass wiring config, SQLAlchemy, Flask-Migrate, Flask-Weaviate, Redis, Celery, logging, CORS, login middleware, routers, and CLI commands.
- `internal/router/router.py`: API route registration.
- `internal/handler/`: HTTP request handlers. Keep these thin.
- `internal/service/`: domain logic and orchestration.
- `internal/schema/`: request validation schemas.
- `internal/model/`: SQLAlchemy ORM models.
- `internal/core/`: core AI runtime, including agents, language models, tools, workflows, memory, retrieval, embeddings, built-in apps, and built-in workflows.
- `internal/migration/`: Alembic/Flask-Migrate database migrations.
- `pkg/`: shared response, pagination, password, SQLAlchemy, OAuth, and utility packages.
- `prompts/`: prompt templates used by runtime features.
- `test/`: pytest tests and fixtures.

## Current Conventions

### Pagination contract

- Standard list endpoints that inherit `pkg.paginator.PaginatorReq` accept `current_page` in `1-9999` and `page_size` in `1-50` (default `20`). Keep this validation as the single backend contract; do not silently widen one endpoint without updating all clients and tests.
- When adding or changing a paginated endpoint, add a boundary regression for `page_size=50` and an invalid-value regression for `page_size=51` (or higher). A `validate_error` response for an out-of-range value is expected behavior, not a database or serialization failure.
- Endpoints with a deliberately different limit must document that exception in their schema/service and must not be presented as a standard `PaginatorReq` endpoint.

- Python version is `3.12` as declared by `.python-version` and `pyproject.toml`.
- Put new planning and implementation documents under `docs/`. Prefix every new planning document filename with the local timestamp to the minute using `YYYYMMDD-HHMM-`, for example `20260705-2103-Babel Agent OS_AgentOS_第一批后端基础兼容层实施计划.md`.
- Put specification documents under `docs/specs/`. This includes every generated spec or requirements document, and every filename ending with `-spec.md`.
- Put deferred TODO documents under `docs/todos/`, and write TODO document names and body text in Chinese. When a TODO is left in code, also add or update a matching TODO document that explains the product context, current decision, unresolved question, priority, and current impact. Use one TODO document per feature area or implementation batch instead of mixing unrelated TODOs.
- Put test plans, acceptance matrices, control-variable cases, manual test scripts, regression checklists, and test-result records under `docs/tests/`. Test documents must contain only test scope, prerequisites, fixtures, steps, assertions, commands, results, and defect records. Product planning and architecture decisions belong in `docs/specs/`; unfinished implementation work belongs in `docs/todos/`. Do not mix those contents into test documents.
- For one feature area, keep one canonical specification under `docs/specs/` and one canonical backlog under `docs/todos/`. Split additional files only when they are test documents under `docs/tests/` or genuinely separate feature domains. Update indexes and cross-references when consolidating or moving documents.
- Use the existing Flask app object from `app/http/app.py`; do not introduce a second application factory unless the task is specifically about bootstrapping.
- Preserve the route -> handler -> service -> model/schema layering.
- Put request parsing and validation in `internal/schema/`, not directly in services.
- Put business behavior in `internal/service/` or the relevant `internal/core/` module, not in route registration.
- Use existing `pkg.response` response helpers and existing exception patterns when adding API responses.
- Add or update Alembic migration files under `internal/migration/versions/` when changing persisted models.
- Keep provider/tool changes aligned across implementation files, YAML metadata, icons/assets, and category/position files when those exist.
- Keep secrets in environment/config files. Do not hardcode API keys, OAuth secrets, database credentials, or provider tokens in source.
- Avoid committing generated caches, `.DS_Store`, local IDE metadata, runtime logs, or storage outputs unless the user explicitly asks for artifact capture.
- Resolve runtime paths from `Config`, `PROJECT_ROOT`, or explicit environment variables. Do not build source-relative runtime paths with `os.getcwd()` inside `internal/` modules or tests; this can create accidental directories such as `internal/service/internal/...` when the process is launched from a nested cwd. Runtime data, uploaded files, embedding caches, vector stores, downloaded model caches, logs, and validation artifacts should go under `storage/local` or another configured data/cache directory, not under source packages.

## Abstraction Decisions

- Before adding or replacing infrastructure-like behavior, check whether the change is a business feature or a provider/backend concern. This includes storage, vector databases, task execution, runtime state/cache/locks, Agent streaming event channels, model/embedding providers, queues, and local-vs-enterprise runtime behavior.
- If a capability has multiple options, providers, runtimes, or backend implementations now or in a plausible near-term path, default to designing an abstraction boundary first. Tell the user what the options are, name the proposed interface/backend boundary, explain why abstraction will reduce future replacement cost, and ask whether to implement that abstraction unless the user has already explicitly requested it.
- Prefer a small interface plus backend implementations under one business-owned folder, for example `internal/runtime/agent_event/backends/` or `internal/service/storage/`. Keep business services depending on the interface, not on Redis, Celery, MinIO, Qdrant, or local filesystem details.
- Use dependency injection for app-wide abstractions. A small factory may select the concrete backend at the extension/config edge, but provider branching should not leak into handlers or business services.
- Do not over-abstract a one-off path with only one realistic implementation. If abstraction is not recommended, tell the user why: current scope, blast radius, future replacement likelihood, and whether a later extraction would be cheap.

## Local Commands

Common commands:

```bash
./my-run.sh
uv sync --dev
uv run pytest
uv run pytest test/path/to/test_file.py
```

`./my-run.sh` is the current local Flask runner and starts the API on port `5000` using the configured Conda interpreter. Check this script before changing local runtime assumptions.

Do not start the backend service by default. The user normally starts local frontend and backend services manually. Only start Flask, Celery, Docker Compose, or any long-running local service when the user explicitly asks you to start it yourself.

Database migration commands should use the same Flask app entry point:

```bash
FLASK_APP=app/http/app.py flask db migrate
FLASK_APP=app/http/app.py flask db upgrade
```

## Verification

- For backend behavior changes, run the narrowest relevant pytest target first, then broaden to `uv run pytest` when the change touches shared services, models, routing, workflow execution, tools, authentication, or storage.
- For API contract changes, verify the matching handler, schema, service, and frontend-facing response shape.
- For model or migration changes, verify migration generation and upgrade behavior against the active local database configuration.
