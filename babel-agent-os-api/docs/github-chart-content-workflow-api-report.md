# GitHub 复刻｜图表与内容生成 API 闭环

更新时间：2026-07-17

## 项目与资产

本项目线把能表达为确定性节点的能力优先落成 Workflow，统一通过
`github_verticals` provider → `ToolNode` 执行。共 8 个上游项目：

| 上游项目 | Agent OS 工具 | Workflow 调用名 | 类型 | 结果 |
| --- | --- | --- | --- | --- |
| antvis/mcp-server-chart | `antv_chart_generate` | `github_antv_chart_generate_workflow` | MCP | passed |
| antvis/Infographic | `infographic_render` | `github_infographic_render_workflow` | Tool | passed |
| linshenkx/prompt-optimizer | `prompt_optimize` | `github_prompt_optimize_workflow` | Tool | passed |
| axtonliu/smart-illustrator | `illustration_plan` | `github_illustration_plan_workflow` | Tool / `workflow_tool`（确定性 Workflow 节点） | passed |
| iamgio/quarkdown | `quarkdown_render` | `github_quarkdown_render_workflow` | Tool | passed |
| bubkoo/html-to-image | `html_to_image` | `github_html_to_image_workflow` | Tool | deferred |
| harehare/mq | `mq_transform` | `github_mq_transform_workflow` | Tool | passed |
| krisk/Fuse | `fuzzy_search` | `github_fuzzy_search_workflow` | Tool | passed |

每条 Workflow 只有一个 `github_verticals` ToolNode，保留上游仓库、锁定
commit、Get 笔记 ID、包 ID、`workflow_role=node` 和输入 schema，添加到空间后
写入当前账号的 `workflow.account_id`，不会泄露到其他账号。

## API 验收

命令：

```bash
babel-agent-os-api/.venv/bin/python -m pytest -q \
  babel-agent-os-api/test/api/test_github_workflow_catalog_api.py
```

结果：`3 passed`。

覆盖范围：

- `BuiltinProviderManager` 注册的 `github_verticals` 与 `positions.yaml` 完整一致（20 工具，包含本项目线 6 工具）。
- `/builtin-tools` 返回 20 工具及包元数据；`/builtin-workflow` 返回 20 个 GitHub Workflow。
- `POST /builtin-workflows/add-to-space` 生成的草稿图绑定当前登录账号，并保留正确 provider/tool 引用。
- 本项目线图表、信息图、提示词、插图规划、Markdown→HTML、Markdown 任务抽取和模糊搜索均实际调用并断言输出结构。
- HTML→PNG 未启动浏览器；缺少 Playwright runtime 时返回明确依赖错误并记录为延期。

全量真实 Workflow 运行结果与输入/原始输出/产物位于：
`babel-agent-os-website-research/getnote-mny56zLn/github-tool-workflow-demos/`，汇总
`github-tool-workflow-demos.{json,md,html}`。全量为 20 条：18 passed、1 failed、1 deferred。

## 延期项

`html_to_image` 的适配器实现和 Workflow 已保留，当前仅因 API-only 验证禁止启动
浏览器且环境没有 Playwright 浏览器运行时而延期；结果 JSON 保留，后续补齐浏览器
runtime 后可直接重跑同一 Workflow，无需修改图结构。

`firecrawl_extract` 的最新运行因公开 `example.com` 连接被远端关闭而失败；这是外部网络条件，不是前端测试结论。输入、错误和结果 JSON 已保留，网络恢复后可重跑同一 Workflow。
