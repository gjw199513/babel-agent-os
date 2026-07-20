# Changelog / 版本更新

This file records product-facing version milestones for the runnable root distribution. API and UI keep their own Git histories; a root release is recorded here only when those histories are brought together into a coherent product milestone.

本文件记录可运行根发行版面向产品的版本里程碑。API 与 UI 分别保留自己的 Git 历史；只有当两者被整合为一个完整产品里程碑时，才在此记录根发行版版本。

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) in spirit. Before `v1.0.0`, feature, data, and API compatibility may change between minor releases.

## [v0.1.0] — 2026-07-20

**Milestone:** establish the first usable local AgentOS workbench loop: organize assets, assemble AI capabilities, run and debug workflows, inspect outputs, and prepare delivery from one local product surface.

**里程碑：**建立第一条可用的本地 AgentOS 工作台闭环：在一个本地产品界面中管理资产、组装 AI 能力、运行并调试工作流、检查产物并准备交付。

### Added / 新增

- Unified workbench projects, categories, favorites, reusable asset cards, and dedicated asset-detail routes.
- File-backed Skills with local workspaces, versioning, comparison, rollback, scanning, and chat-service references.
- Agent files, file-backed memory, local data assets, and their workbench management surfaces.
- Unified built-in/API/MCP tool discovery, normalized OpenAPI import, controlled CLI compatibility, and additional local tool packages.
- Richer workflow inputs and references, parameter-extraction template rendering, debug-output rendering, run traces, and graph/container persistence.
- Guarded preview URLs for externally stored file artifacts.
- A root `VERSION` marker and cross-platform update helpers that permit only clean, fast-forward source upgrades.

### Changed / 调整

- Standardized list, category, search, card, and detail navigation patterns across the workbench.
- Strengthened workflow runtime boundaries and removed the retired human-in-loop workflow runtime from the supported execution path.
- Moved the product status from the initial `v0.0.1` public snapshot to the `v0.1.0` beta milestone.

### Compatibility / 兼容性

- This is a pre-`v1.0.0` beta release; public APIs, persisted graph data, and runtime behavior can change in later `0.x` releases.
- Back up local database and storage data before upgrading. Existing workflows that use the retired human-in-loop node must be reviewed and redesigned before they are expected to run under this version.
- CLI access is deliberately restricted by default. Configure explicit permitted roots and operation grants for each chat-service workspace instead of expecting unrestricted shell or filesystem access.

Full scope, evidence, non-goals, and the pre-tag release checklist are in [docs/releases/v0.1.0.md](docs/releases/v0.1.0.md).

[v0.1.0]: docs/releases/v0.1.0.md
