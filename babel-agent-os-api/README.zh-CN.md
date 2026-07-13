# Babel AgentOS API

[English](README.md) | [中文](README.zh-CN.md)

Babel AgentOS 的 Python 3.12 与 Flask 后端，为账号、AI 应用、会话、工作流、知识库、工具、模型供应商、文件、发布和 AgentOS 功能提供 HTTP API 与运行时服务。

## 快速启动

环境要求：Python 3.12 和 [UV](https://docs.astral.sh/uv/)。

```bash
uv sync --dev
cp .env.example .env
./my-run.sh
```

API 默认监听 <http://127.0.0.1:52301>。可以覆盖监听地址和端口：

```bash
HOST=127.0.0.1 PORT=52302 ./my-run.sh
```

对应的 Flask 命令：

```bash
uv run flask --app app.http.app run --host 127.0.0.1 --port 52301 --debug
```

总项目启动器会自动准备 `.env`、项目专用 Python 运行时、依赖和本地缓存。

## 主要服务

- 账号注册、认证、会话和本地账号状态
- 语言模型、Embedding、供应商配置和运行时 Profile
- AI 应用、WebApp、会话、消息和长期记忆
- 可视化工作流、结构化服务、调试、运行轨迹和版本历史
- 知识库、文档、分段、检索、OCR、上传和文件产物
- 内置工具、API 工具、MCP 工具、Prompt 和 OpenAPI
- Spec-to-Graph、多 Agent 编排、多模型对比和代码项目
- OAuth、平台集成、音频扩展、运行分析和发布渠道

## 请求架构

```text
route → handler → schema → service → model / core runtime
```

- `internal/router/router.py` 注册 HTTP 路由。
- `internal/handler/` 处理请求与响应。
- `internal/schema/` 校验请求数据。
- `internal/service/` 实现业务逻辑和编排。
- `internal/model/` 保存 SQLAlchemy 模型。
- `internal/core/` 实现 Agent、工作流、工具、模型、记忆、检索和文件处理。

## 运行时 Profile

在 `.env` 中设置 `BABEL_AGENT_OS_PROFILE`。

| Profile | 数据库 | 文件存储 | 向量服务 | 任务执行 | Redis 类状态 |
| --- | --- | --- | --- | --- | --- |
| `local` | SQLite | 本地文件 | Qdrant Local | 进程内 | 进程内 |
| `enterprise` | PostgreSQL | MinIO | Weaviate | Celery | Redis |

各 Profile 通过以下变量选择具体实现：

- `BABEL_AGENT_OS_LOCAL_DATABASE_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_STORAGE_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_VECTOR_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_TASK_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_REDIS_PROVIDER`
- `BABEL_AGENT_OS_LOCAL_AGENT_EVENT_PROVIDER`

本地运行数据默认保存在 `storage/local/`。本地 Embedding 模型默认为 `nomic-ai/nomic-embed-text-v1.5`，首次使用向量能力时加载。

## 配置

将 `.env.example` 复制为 `.env`，只配置当前使用的供应商和集成。主要配置分组包括：

- Flask、JWT、API 前缀和本地账号
- 数据库、存储、向量、任务、Redis 和事件通道
- 模型与 Embedding 供应商
- OAuth 与外部工具集成
- 观测与链路追踪

密钥和私有服务地址不得写入已跟踪文件。不要提交 `.env`、账号数据、数据库、上传文件、日志或运行时缓存。

## 目录说明

```text
babel-agent-os-api/
├── app/http/app.py        # Flask 与 Celery 入口
├── config/                # 配置加载与默认值
├── internal/router/       # 路由注册
├── internal/handler/      # HTTP 处理器
├── internal/schema/       # 请求校验 Schema
├── internal/service/      # 业务服务
├── internal/model/        # SQLAlchemy 模型
├── internal/core/         # AI 与工作流运行时
├── internal/migration/    # Alembic 数据库迁移
├── pkg/                   # 通用响应与工具包
├── prompts/               # 运行时 Prompt 模板
├── test/                  # 后端测试
├── storage/local/         # 已忽略的本地运行数据
├── pyproject.toml         # 项目元数据与依赖
└── uv.lock                # 可复现依赖锁
```

## 测试

运行后端测试目录：

```bash
uv run --dev pytest -q test
```

开发过程中可以只运行相关测试文件：

```bash
uv run --dev pytest -q test/path/to/test_file.py
```

不要让 pytest 扫描整个工作目录。`storage/` 可能包含用户生成的代码项目，其中也可能存在测试文件。

## 数据库迁移

应用现有迁移：

```bash
FLASK_APP=app/http/app.py uv run flask db upgrade
```

修改持久化模型后创建迁移：

```bash
FLASK_APP=app/http/app.py uv run flask db migrate -m "描述本次变更"
```

应用或提交前检查生成的迁移文件。
