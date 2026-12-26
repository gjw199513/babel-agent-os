# AGENTS.md

## Scope

These instructions apply to the `babel-agent-os-ui` repository only.

The parent `babel-agent-os` directory is a multi-repo workspace. Do not edit or commit `babel-agent-os-api`, `babel-agent-os-docker`, or sibling folders from this repo unless the user explicitly asks for cross-repo work.

Planning and product documents from the API repo are reference material only. Do not treat them as active UI implementation requirements unless the user explicitly cites one for the current task.

## Project Shape

`babel-agent-os-ui` is a Vue 3 + Vite + TypeScript frontend for the Babel Agent OS platform. It uses Arco Design Vue, Tailwind CSS, Pinia, Vue Router, Vue Flow, Mermaid, and module-specific hooks/services.

Important entry points and layers:

- `src/main.ts`: Vue application bootstrap, Pinia, router, Arco Design Vue, icons, motion plugin, Mermaid setup, and global styles.
- `src/router/index.ts`: route definitions, lazy page imports, layouts, and auth guard.
- `src/views/`: page-level views grouped by product area.
- `src/views/layouts/`: `DefaultLayout` and `BlankLayout`.
- `src/components/`: reusable UI, message, preview, icon, and background components.
- `src/hooks/`: feature-level composition hooks used by pages/components.
- `src/services/`: API service modules.
- `src/models/`: TypeScript request/response/domain types.
- `src/stores/`: Pinia stores.
- `src/utils/request.ts`: shared fetch/SSE request wrappers, auth token injection, status-code handling, and notifications.
- `src/config/`: runtime config, HTTP codes, queue events, and request whitelist.
- `src/assets/styles/`: global and Markdown styles.

## Current Conventions

### Pagination contract

- The backend standard paginator accepts `page_size` only in the `1-50` range (default `20`). Never send `page_size` values above `50` from a list page, selector, hook, or route query.
- Use `PAGINATION_MAX_PAGE_SIZE` / `normalizePageSize` from `src/models/base.ts` for bulk list requests and user-controlled or route-derived values. Do not hardcode `100` as a way to mean “load all”.
- `src/utils/request.ts` also clamps GET query parameters named `page_size` as a last-line client guard, but callers still need to use the shared constants so the request contract is visible at the call site.

- Use Vue 3 Composition API with `<script setup lang="ts">` for new Vue components.
- Prefer existing Arco Design Vue components for forms, tables, modals, buttons, messages, notifications, drawers, and layout controls.
- Use Tailwind utilities for spacing and layout where the surrounding code already does so; avoid adding new UI libraries.
- Do not build new local UI primitives for standard controls. Buttons, inputs, textareas, selects, switches, radios, checkboxes, sliders, modals, drawers, tabs, cards, tags, alerts, empty states, uploads, and tables should default to Arco Design Vue unless the interaction cannot be represented by Arco.
- Hidden `input[type=file]`, canvas/WebGL effects, iframe previews, Mermaid, code highlighting, Vue Flow nodes, and user-content renderers may stay custom, but visible control shells around them should still use Arco and shared app styling.
- Keep theme support wired through the existing theme infrastructure. New shared styles should use `src/assets/styles/theme.css`, `src/theme/`, Arco tokens, or `--app-*` CSS variables instead of hardcoded `bg-white`, `text-gray-*`, `border-gray-*`, literal hex colors, or one-off dark-mode overrides.
- Keep multilingual support wired through `vue-i18n`. New user-visible labels, placeholders, validation messages, modal titles, button text, notifications, and empty-state copy should go into `src/i18n/locales/zh-CN.ts` and `src/i18n/locales/en-US.ts`; do not add new hardcoded Chinese or English UI copy in components.
- Do not add visible page copy that explains what the page is for, how the feature works, where data is stored, or how users should use the page unless the user explicitly asks for instructional copy. Product pages should present the actual controls, objects, status, and actions directly instead of explanatory prose.
- Keep page-level workflows inside `src/views/<area>/...`; keep reusable pieces in local `components/` folders or shared `src/components/` depending on reuse.
- Keep API calls behind `src/services/` and `src/utils/request.ts`; components should usually call feature hooks from `src/hooks/` instead of using `fetch` directly.
- Put shared TypeScript types in `src/models/` and keep service/hook signatures aligned with those types.
- Register new routes in `src/router/index.ts` with lazy imports and place them under the correct layout.
- Preserve the auth guard behavior unless the task is specifically about authentication.
- Development uses Vite on `http://127.0.0.1:52300`; `VITE_API_PREFIX=/api` is proxied to `http://127.0.0.1:52301`.
- Do not commit generated `dist/`, dependency folders, local IDE metadata, or unrelated formatting churn unless explicitly requested.
- Treat assistant detail and assistant ability-configuration pages as their own explicit scope. Do not include them in general UI debt cleanup unless the user specifically asks for assistant detail work; assistant list pages and simple create/update modals may follow the normal UI conventions above.

### Hover and Tooltip Stability

- For hover content that changes frequently while the pointer moves across adjacent items (file trees, workflow node pickers, dense lists), prefer one stable tooltip layer over per-item portal-based Tooltip instances.
- Keep the layer mounted, update only its text and position, and use `opacity`/`visibility` transitions with `pointer-events: none`. Use an opaque dark surface, explicit border, radius, shadow, and wrapping so the default white Tooltip surface cannot flash during switching.
- Avoid `hover:bg-white` on dense navigation rows when the surrounding surface is tinted; use a subtle neutral hover color so row switching does not create a white repaint flash.
- For scrollable containers, position the stable tooltip at the viewport level (or another non-clipped overlay layer), and verify both pointer hover and keyboard focus/blur behavior.

## Local Commands

Use Yarn for normal project work because the repo has `yarn.lock` and the README documents Yarn commands.

```bash
yarn install --frozen-lockfile
yarn dev
yarn type-check
yarn build
yarn test:unit
yarn lint
yarn format
```

Notes:

- `yarn build` runs type-check plus Vite build through the package scripts.
- `yarn lint` is configured with `--fix`, so it can modify files.
- Use `yarn dev` for local UI work. It expects the API to be reachable through `VITE_API_PREFIX`.
- Do not start the frontend dev server by default. The user normally starts local frontend and backend services manually. Only start Vite, preview servers, backend services, Docker Compose, or any other long-running local service when the user explicitly asks you to start it yourself.

## Verification

- For TypeScript, route, service, hook, or component changes, run `yarn type-check`.
- For production-impacting UI changes, run `yarn build`.
- For tested logic, run `yarn test:unit` or the narrowest matching Vitest target.
- For visual or interaction changes, inspect the affected route in the browser and check the relevant desktop/mobile states before declaring completion.
