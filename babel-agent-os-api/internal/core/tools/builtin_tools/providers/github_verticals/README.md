# GitHub 项目工具包

这里不是一个把所有 GitHub 代码堆在一起的工具实现目录，而是一个兼容
`provider_id: github_verticals` 的项目包注册点。

每个上游项目都有自己的目录，目录内固定包含：

- `package.yaml`：项目边界、用途和对外服务面；
- `<tool>.yaml`：工具参数、来源提交、知识库笔记和工作流角色；
- `__init__.py` 与实现文件：该项目在 Agent OS 中暴露的窄化能力。

`positions.yaml` 只负责列出项目包和包内工具的关系。平台加载后仍使用原有
Provider ID 和工具调用名，所以已经保存的工作流无需迁移；工具实体会额外返回
`package_id`、`package_purpose` 和 `package_service_surface`，供工作流编排、工具
目录和未来的对外 API/服务层使用。

当前包的服务面只有三类：

- `workflow_tool`：现在可作为单工具节点挂入工作流；
- `workflow_tool`：确定性的 Tool/MCP/Skill 能力均可作为单工具节点挂入工作流；
- `deferred_skill_guard`：需要自主性的 Skill 先登记并标注，后续接入 Skill 系统；
- `deferred_skill_extension`：需要外部生图或其他运行时扩展的能力，先登记，不假装已经提供完整 Agent 服务。

每个包都只承担一个上游项目的一个窄化动作。需要组合能力时，在 Workflow 层组合，
而不是把多个上游项目继续塞回同一个 Python 文件。
