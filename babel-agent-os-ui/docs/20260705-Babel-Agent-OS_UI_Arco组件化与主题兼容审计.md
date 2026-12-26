# Babel Agent OS UI Arco 组件化与主题兼容审计

## 目标

前端主题系统应尽量依赖 Arco Design Vue 组件和全局 token，而不是每个页面维护一套自定义按钮、输入框、下拉框、卡片和颜色。这样后续新增主题时，优先只需要扩展 `src/theme/registry.ts` 和 `src/assets/styles/theme.css`，而不是逐页重构。

## 当前基线

审计命令：

```bash
yarn audit:theme
```

当前结果：

| 指标 | 数量 | 结论 |
| --- | ---: | --- |
| Vue 文件总数 | 170 | 已覆盖 `src/views` 和 `src/components` |
| 使用 Arco 组件的文件 | 103 | 主业务 UI 已经以 Arco 为主 |
| 仍包含原生交互控件的文件 | 6 | 需要逐个判断是否可替换 |
| 存在中性色 Tailwind 硬编码的文件 | 114 | 主题一致性的主要风险 |
| 存在字面量颜色的文件 | 46 | 多集中在预览、背景特效和复杂编辑器 |

## 已处理

- 设置弹窗主题卡片从原生 `button` 改为 `a-button`，保留 token 化卡片样式。
- HTML 预览操作按钮从原生 `button` 改为 `a-button`。
- 文件上传列表删除按钮从原生 `button` 改为 `a-button`。
- 新增 `scripts/audit-ui-theme.mjs`，用于持续检查 Arco 使用、原生控件、硬编码颜色。

## 剩余原生控件

| 文件 | 原因 | 建议 |
| --- | --- | --- |
| `src/views/pages/HomeView.vue` | 聊天输入使用原生文本输入，文件选择使用隐藏 input | 文本输入迁移到 `a-input`；隐藏 `input[type=file]` 可保留或改为 `a-upload` |
| `src/views/space/apps/components/PreviewDebugChat.vue` | 调试聊天输入和附件选择 | 与 `HomeView` 同步改造，避免两套聊天输入 |
| `src/views/web-apps/IndexView.vue` | WebApp 聊天输入和文件选择 | 与主聊天输入抽成共享 Arco 组件 |
| `src/views/space/apps/components/PresetPromptTextarea.vue` | 特殊提示词输入交互 | 优先评估是否可用 `a-textarea` + suffix/slot 实现 |
| `src/components/ui/file-upload/FileUpload.vue` | 隐藏文件选择 input | 允许保留；这是浏览器文件选择能力入口 |
| `src/components/ui/backgrounds/file-upload/FileUpload.vue` | 同上，且与上一文件内容重复 | 后续建议去重，只保留一个上传组件实现 |

## 高风险主题债务

第一优先级：

- `src/views/space/assistants/components/abilities/NodeConfig.vue`
- `src/views/space/assistants/components/abilities/FormConfig.vue`
- `src/views/space/assistants/components/abilities/FormPreview.vue`
- `src/views/space/workflows/DetailView.vue`
- `src/views/space/workflows/components/infos/*NodeInfo.vue`

这些文件虽然大量使用 Arco 控件，但同时有大量 `bg-gray-*`、`text-gray-*`、`bg-white`、字面量颜色和 CSS Module。主题切换时容易出现局部白底、黑字、边框不一致。

第二优先级：

- `src/components/preview/HtmlOutput.vue`
- `src/components/preview/MarkdownOutput.vue`
- `src/components/preview/JsonOutput.vue`
- `src/components/preview/MermaidOutput.vue`

这些组件需要展示用户生成内容，不能完全继承应用主题，但容器、工具栏、按钮应使用 Arco 和 token；渲染内容区域可以保留独立白底或代码主题。

第三优先级：

- `src/components/ui/backgrounds/*`
- `src/views/space/assistants/components/abilities/BackgroundConfigPanel.vue`
- `src/views/space/assistants/components/abilities/ComponentSelector.vue`

背景和视觉特效允许自定义，但控制面板必须使用 Arco；颜色参数应尽量走主题 token 或表单配置，不要散落在模板里。

## 组件使用规则

- 按钮、输入框、文本域、选择器、单选、多选、开关、滑块、数字输入、日期选择、弹窗、抽屉、下拉菜单、标签、空状态、卡片、表格：默认使用 Arco。
- 只有以下情况允许自定义：
  - 隐藏的 `input[type=file]` 作为浏览器文件选择入口。
  - Vue Flow、Mermaid、iframe、canvas、WebGL、代码高亮、用户 HTML 预览等第三方或渲染型组件。
  - Arco 不能表达的复杂拖拽、画布和动画容器。
- 自定义组件必须接入 `--app-*` token，不能直接假设白底、黑字或灰色边框。
- 业务页面不要新增裸 `button/input/select/textarea`。新增前先确认 Arco 是否能通过 slot、prefix、suffix、custom icon 或 upload/custom-request 实现。

## 后续改造顺序

1. 抽出共享聊天输入组件，用 Arco 统一 `HomeView`、`PreviewDebugChat`、`web-apps/IndexView`。
2. 去重 `src/components/ui/file-upload/FileUpload.vue` 和 `src/components/ui/backgrounds/file-upload/FileUpload.vue`。
3. 为工作流节点和助手配置面板新增语义 class/token，逐步替换 `bg-gray-*`、`text-gray-*`、`bg-white`。
4. 预览组件工具栏全面 Arco 化，内容渲染区保留必要隔离。
5. 把 `yarn audit:theme` 纳入 UI 改造验收步骤。
