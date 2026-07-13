# Babel AgentOS UI

[English](README.md) | [中文](README.zh-CN.md)

The Vue 3 and TypeScript frontend for Babel AgentOS. It provides the workspace for AI applications, conversations, knowledge bases, workflows, tools, structured services, model configuration, publishing, and runtime debugging.

## Quick start

Requirements: Node.js 20 and Yarn.

```bash
yarn install --frozen-lockfile
yarn dev
```

Open <http://127.0.0.1:52300>. The development server proxies `/api` to <http://127.0.0.1:52301>, so the API must also be running.

The root `start.command` and `start.cmd` launchers prepare Node.js, dependencies, local configuration, the API, and the UI automatically.

## Main areas

- Administrator registration, login, and account settings
- Personal workspace, navigation, pinned items, and preferences
- AI applications, Web Chat, conversations, and agent interactions
- Workflow canvas, node configuration, debugging, run traces, and version history
- Multi-agent orchestration, model comparison, Spec-to-Graph, and code-first projects
- Knowledge bases, documents, files, and artifact previews
- Models, runtime profiles, prompts, API keys, tools, and OpenAPI
- Structured service forms and rich result rendering
- Markdown, HTML, code, JSON, Mermaid, Office, PDF, image, audio, and video previews

## Frontend architecture

```text
view → hook → service → request wrapper → Babel AgentOS API
```

- Views own page layout and feature interactions.
- Hooks coordinate reusable feature state and actions.
- Services define the API contract for each product area.
- `src/utils/request.ts` handles authentication, errors, standard requests, and SSE streams.
- Models define request, response, and domain types.
- Pinia stores hold shared client state.

## Technology stack

- Vue 3, TypeScript, and Vite
- Vue Router, Pinia, and Vue I18n
- Arco Design Vue and Tailwind CSS
- Vue Flow, Mermaid, ECharts, Fabric, and Three.js
- Vitest, Vue Test Utils, ESLint, and Prettier

## Directory map

```text
babel-agent-os-ui/
├── src/views/          # Pages grouped by product area
├── src/components/     # Shared UI, preview, message, and icon components
├── src/hooks/          # Feature composition hooks
├── src/services/       # API service modules
├── src/models/         # TypeScript domain and API types
├── src/stores/         # Pinia stores
├── src/router/         # Routes and authentication guard
├── src/i18n/           # Chinese and English interface copy
├── src/theme/          # Theme registry and application
├── src/assets/styles/  # Global, theme, and Markdown styles
├── public/             # Static assets
├── package.json        # Scripts and dependencies
└── vite.config.ts      # Vite server and API proxy
```

## Commands

```bash
# Development server
yarn dev

# Type checking
yarn type-check

# Type checking and production build
yarn build

# Unit tests
yarn test:unit --run

# Theme compatibility audit
yarn audit:theme

# ESLint with automatic fixes
yarn lint

# Format src/
yarn format
```

`yarn lint` and `yarn format` modify files. Review their diffs before committing.

## Environment

| Variable | Development value | Description |
| --- | --- | --- |
| `VITE_API_PREFIX` | `/api` | API prefix used by frontend services |
| `VITE_TITLE` | Project title | Browser and application title |
| `VITE_DESCRIPTION` | Project description | Build-time application description |

Use `.env.local` for machine-specific overrides. Vite environment variables are bundled into client code; never place secrets, provider keys, OAuth secrets, account data, or private credentials in any `VITE_*` variable.

## Development rules

- Use Vue 3 Composition API and `<script setup lang="ts">`.
- Keep API calls in `src/services/` and shared request behavior in `src/utils/request.ts`.
- Add user-visible text to both locale files under `src/i18n/locales/`.
- Use the existing theme variables and Arco Design components for standard controls.
- Keep route definitions lazy-loaded in `src/router/index.ts`.
- Do not commit `node_modules/`, `dist/`, `.env.local`, IDE metadata, or local runtime files.
