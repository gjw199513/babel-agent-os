# Babel Agent OS UI 主题候选与首批实现计划

## 背景

本文件用于承接 `Babel Agent OS AgentOS 本地优先改造实施计划` 中的前端 UI 改造部分。多语言与主题机制同步落地，但主题不是简单深浅色切换，而是面向不同使用场景的视觉系统。

候选主题参考两个公开项目：

- `frontend-slides`: https://github.com/zarazhangrui/frontend-slides
- `awesome-design-md`: https://github.com/VoltAgent/awesome-design-md

这些来源只作为视觉语言与 token 结构参考，不复制品牌 logo、品牌命名、图片、营销页布局或专属资产。

## 筛选标准

- 必须适合 Babel Agent OS 的产品属性：AI 应用编排、知识库、插件、工作流、OpenAPI 与本地模型配置。
- 必须能承载高密度表单、列表、卡片、流程图、代码片段、状态提示和长时间配置工作。
- 避免过度营销化、娱乐化、消费品牌化、幻灯片化的主题。
- 颜色必须有清晰的信息层级，不使用单一色系堆叠，也不依赖装饰性渐变球或大面积插画。
- 首批主题必须能通过 token 化方式接入现有 Vue 3、Arco Design Vue、Tailwind CSS 结构。

## 20 个候选主题

| 序号 | 候选主题 | 来源参考 | 适合场景 | 备注 |
| --- | --- | --- | --- | --- |
| 1 | Babel Professional | Blue Professional + Vercel | 默认企业浅色、配置页、开放 API | 首批实现 |
| 2 | Agent Console | VoltAgent + Raycast | AI 工程暗色控制台、插件/MCP 调试 | 首批实现 |
| 3 | Local Lab | Ollama + Cobalt Grid | 本地优先、Ollama、终端/代码/实验室感 | 首批实现 |
| 4 | Workflow Grid | Neo-Grid Bold + Airtable | 工作流、知识库、数据密集面板 | 首批实现 |
| 5 | Quiet Analyst | Linear + Vellum | 长时间阅读、分析、低眩光配置 | 首批实现 |
| 6 | Command Dark | Raycast | 命令面板式暗色工具台 | 后续批次 |
| 7 | Software Craft | Linear | 精密软件工艺深色 | 后续批次 |
| 8 | Docs Minimal | Ollama | 文档优先极简白 | 后续批次 |
| 9 | Modular Ops | Airtable | 模块化运营浅色 | 后续批次 |
| 10 | Developer Minimal | Vercel | 开发者平台黑白浅色 | 后续批次 |
| 11 | Institutional Signal | Signal | 沉稳机构暗色 | 后续批次 |
| 12 | Scholarly Night | Vellum | 学术深蓝、研究报告 | 后续批次 |
| 13 | Ledger Mono | Monochrome | 报告/账本型黑白 | 后续批次 |
| 14 | Cobalt Research | Cobalt Grid | 研究型钴蓝网格 | 后续批次 |
| 15 | Editorial Broadside | Broadside | 中英双语编辑暗色 | 后续批次 |
| 16 | Executive Blue | Blue Professional | 咨询报告浅色 | 后续批次 |
| 17 | Raw Grid Ops | Raw Grid | 高对比运营面板 | 后续批次 |
| 18 | BlockFrame Pop | BlockFrame | 年轻化团队工作台 | 后续批次 |
| 19 | Notion Workspace | Notion | 安静知识工作区 | 后续批次 |
| 20 | Cursor Studio | Cursor | 代码与 AI 助手工作台 | 后续批次 |

## 首批实现主题

### 1. babel-professional

- 定位：默认企业浅色主题。
- 视觉：cream/white canvas、cobalt primary、克制企业感。
- 适合：普通企业用户、OpenAPI、设置、空间列表。
- 关键 token：暖白背景、钴蓝主色、低饱和边框、8px 以内圆角。

### 2. agent-console

- 定位：AI 工程暗色控制台。
- 视觉：near-black surface、electric green primary、少量 blue/yellow 状态色。
- 适合：插件、MCP、工作流调试、开发者用户。
- 关键 token：黑色层级表面、绿色主操作、代码/终端感。

### 3. local-lab

- 定位：本地版推荐主题。
- 视觉：paper white、black primary、cobalt grid accent、terminal/code 组件强化。
- 适合：本地优先、Ollama、本地模型、实验配置。
- 关键 token：白纸背景、黑色主按钮、钴蓝网格点缀。

### 4. workflow-grid

- 定位：流程图和知识库友好主题。
- 视觉：warm paper、ink text、lemon accent、细网格和高密度卡片。
- 适合：工作流画布、知识库列表、数据密集卡片。
- 关键 token：暖纸、黑墨、荧光黄强调、紧凑卡片。

### 5. quiet-analyst

- 定位：低眩光深色分析主题。
- 视觉：near-black/charcoal surface、lavender primary。
- 适合：长时间分析、配置、阅读、暗光环境。
- 关键 token：深色表面、紫蓝主色、细边框、低对比辅助文字。

## 后续实现建议

1. 第二批优先实现 `Command Dark`、`Software Craft`、`Docs Minimal`、`Modular Ops`、`Developer Minimal`，补齐开发者和运营浅色组合。
2. 第三批实现 `Institutional Signal`、`Scholarly Night`、`Ledger Mono`、`Cobalt Research`、`Editorial Broadside`，用于报告、研究和低眩光阅读。
3. 第四批实现 `Executive Blue`、`Raw Grid Ops`、`BlockFrame Pop`、`Notion Workspace`、`Cursor Studio`，用于更鲜明的团队偏好和演示场景。

## 实现边界

- 首批主题只做全局 token、核心页面和常用组件风格接入。
- 不重写深层工作流节点编辑器和复杂应用编排表单，只保证继承全局 token 后可读、不崩坏。
- 不引入外部字体加载，使用系统字体和中文 fallback。
- 不使用视口缩放字号，不使用负字距。
- 不在界面中展示来源项目名称，来源只记录在本设计文档中。
