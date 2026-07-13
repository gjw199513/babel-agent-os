# Babel AgentOS UI

[English](README.md) | [中文](README.zh-CN.md)

Babel AgentOS 的 Vue 3 与 TypeScript 前端，提供 AI 应用、会话、知识库、工作流、工具、结构化服务、模型配置、发布和运行调试工作台。

## 快速启动

环境要求：Node.js 20 和 Yarn。

```bash
yarn install --frozen-lockfile
yarn dev
```

打开 <http://127.0.0.1:52300>。开发服务器会将 `/api` 代理到 <http://127.0.0.1:52301>，因此需要同时启动 API。

总项目的 `start.command` 和 `start.cmd` 会自动准备 Node.js、依赖、本地配置、API 和 UI。

## 主要功能

- 管理员注册、登录和账号设置
- 个人工作台、导航、固定项目和偏好设置
- AI 应用、Web Chat、会话和 Agent 交互
- 工作流画布、节点配置、调试、运行轨迹和版本历史
- 多 Agent 编排、多模型对比、Spec-to-Graph 和代码项目
- 知识库、文档、文件和产物预览
- 模型、运行时 Profile、Prompt、API Key、工具和 OpenAPI
- 结构化服务表单与丰富结果渲染
- Markdown、HTML、代码、JSON、Mermaid、Office、PDF、图片、音频和视频预览

## 前端架构

```text
view → hook → service → request wrapper → Babel AgentOS API
```

- View 负责页面布局和功能交互。
- Hook 组织可复用的功能状态与操作。
- Service 定义各产品模块的 API 契约。
- `src/utils/request.ts` 统一处理认证、异常、普通请求和 SSE 流。
- Model 定义请求、响应和领域类型。
- Pinia Store 保存共享客户端状态。

## 技术栈

- Vue 3、TypeScript、Vite
- Vue Router、Pinia、Vue I18n
- Arco Design Vue、Tailwind CSS
- Vue Flow、Mermaid、ECharts、Fabric、Three.js
- Vitest、Vue Test Utils、ESLint、Prettier

## 目录说明

```text
babel-agent-os-ui/
├── src/views/          # 按产品模块组织的页面
├── src/components/     # 通用 UI、预览、消息和图标组件
├── src/hooks/          # 功能组合式逻辑
├── src/services/       # API 服务模块
├── src/models/         # TypeScript 领域与 API 类型
├── src/stores/         # Pinia Store
├── src/router/         # 路由与认证守卫
├── src/i18n/           # 中英文界面文案
├── src/theme/          # 主题注册与应用
├── src/assets/styles/  # 全局、主题与 Markdown 样式
├── public/             # 静态资源
├── package.json        # 脚本与依赖
└── vite.config.ts      # Vite 服务与 API 代理
```

## 常用命令

```bash
# 开发服务器
yarn dev

# 类型检查
yarn type-check

# 类型检查与生产构建
yarn build

# 单元测试
yarn test:unit --run

# 主题兼容性检查
yarn audit:theme

# ESLint 自动修复
yarn lint

# 格式化 src/
yarn format
```

`yarn lint` 和 `yarn format` 会修改文件，提交前需要检查对应 diff。

## 环境变量

| 变量 | 开发环境值 | 说明 |
| --- | --- | --- |
| `VITE_API_PREFIX` | `/api` | 前端服务使用的 API 前缀 |
| `VITE_TITLE` | 项目标题 | 浏览器与应用标题 |
| `VITE_DESCRIPTION` | 项目描述 | 构建时应用描述 |

机器专用覆盖项写入 `.env.local`。Vite 环境变量会打包到客户端代码中，任何 `VITE_*` 变量都不得保存密钥、供应商 Key、OAuth Secret、账号数据或私有凭据。

## 开发约定

- 使用 Vue 3 Composition API 和 `<script setup lang="ts">`。
- API 调用放在 `src/services/`，通用请求逻辑放在 `src/utils/request.ts`。
- 用户可见文案同时写入 `src/i18n/locales/` 下的中英文文件。
- 标准控件使用现有主题变量与 Arco Design 组件。
- 路由在 `src/router/index.ts` 中按需加载。
- 不要提交 `node_modules/`、`dist/`、`.env.local`、IDE 配置或本地运行文件。
