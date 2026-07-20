# Babel Agent OS project conventions

## Backend cross-platform and dependency compatibility

All backend code and dependencies must remain compatible with Windows, macOS, and Linux. This is a release requirement, not an optional follow-up task.

- Before adding or upgrading a backend library, verify that it supports all three platforms, the project's supported Python version, and the architectures we publish. Check its official package metadata, supported wheels/native dependencies, and any OS-specific prerequisites.
- After adding a dependency, run the lockfile/resolution and environment installation flow (`uv lock` and `uv sync` or the project's equivalent), then verify that the package can be imported and the API startup path still works. Do not rely only on a successful installation on the development machine.
- Do not import Unix-only modules such as `fcntl`, or assume POSIX shell commands, paths, signals, permissions, process behavior, or filesystem semantics in shared backend code. Use a cross-platform library or an explicit, tested platform adapter when the operating systems differ.
- For platform-sensitive behavior (file locks, subprocesses, paths, networking, native extensions, and model/runtime backends), add a focused regression test and document the Windows/macOS/Linux verification status. If a platform cannot be run locally, record the limitation and perform the strongest available static, package-metadata, and import-level checks before merging.
- A dependency is not considered accepted until its compatibility check and the affected backend tests are complete; document any unavoidable platform restriction and provide a supported fallback or a clear startup error.

## Frontend list-page default

Unless the user explicitly requests another visual direction, every new or modified frontend list page uses the project workbench list system in `babel-agent-os-ui/src/assets/styles/workbench-list.css`.

- Use a full-width list surface with the warm project canvas, blue signal accent, generous spacing, and responsive 4/3/2-column card grids.
- List-page roots must inherit the shared application background from their layout/container. Do not add a page-specific gradient, texture, image, `bg-gray-*`, or other custom background in a list view; cards and controls may use only the shared surface tokens and list component styles.
- Prefer the reusable `WorkbenchListPage.vue` wrapper and `WorkbenchAssetCard.vue` component for new collection pages. Use the shared `workbench-list-page`, `workbench-list-header`, `workbench-list-toolbar`, `workbench-list-grid`, `workbench-list-card`, and `workbench-list-empty` classes for composed layouts or pages that need custom slots.
- Every list page must use `WorkbenchListHeader.vue` (directly or through `WorkbenchListPage.vue`) for the title block. Keep the shared order and hierarchy: optional eyebrow/group, title, description, and top-right actions. Do not recreate page headers with local `px-*`, `text-lg`, `bg-white`, or ad hoc flex layouts.
- Pages with a parent layout, such as Space or OpenAPI, must use `workbench-list-layout` and `workbench-list-layout__header/content`; child list views must not add a second page header or a second page-level padding layer.
- Use `WorkbenchListToolbar.vue` for the collection filter row: category chips stay on the left and the search box stays on the same row at the right. Do not rebuild category/search rows separately in individual pages; use its category slot only when a page has a special category source.
- The shared category row contains only the category chips and the add-category action; do not prepend an asset-type label such as “工具” or “多 Agent”. The page header already identifies the collection.
- Any list toolbar that has page actions instead of category chips must keep those actions on the left and the shared search control on the right, including table/list subpages.
- When `WorkbenchListToolbar` is placed inside `WorkbenchListPage`'s toolbar slot, its outer filter wrapper must grow to the available width so the search control remains right-aligned. Do not let the search box shrink to content width beside the category chips.
- Category chips from any source, including store/builtin categories, must use the shared rounded chip treatment. Do not replace them with plain text buttons or page-specific tab/button styles.
- Category creation always opens the shared modal: first enter the category name, then select the initial contents in the same modal; a category cannot be created without initial contents. Do not expose a separate “管理分类” entry in list-page category bars.
- When a category is selected, append the shared `WorkbenchAddCard.vue` to the end of that page's card grid. Its title may describe the page asset type, but its action must enter the shared category-content assignment flow; this card is also the only content shown when the selected category is empty.
- Every asset card must show a visual identity, name, short type/status metadata, a clamped description, and a compact footer. Do not create a dense two-pane master-detail list as the default collection surface.
- `WorkbenchAssetCard` owns the fixed compact card height (currently 176px), non-shrinking visual, min-width-safe title copy, one-line title ellipsis, and two-line description clamp. Do not reimplement those rules locally or allow long names/descriptions to change card height.
- `WorkbenchAssetCard` opening behavior is configurable through `open-mode`: use `new-tab` for a real detail route, `current` for same-page routing, `drawer` when the list already has a side drawer, and `manual` only when the parent owns a bespoke click flow. A card backed by a drawer must not open a duplicate blank/detail tab.
- Complex asset details such as 模板与方案 must use a dedicated detail route/page (`/space/assets/:asset_id`) instead of a full-content drawer. Keep drawers for focused previews and short operations only.
- Card footer copy must be width-safe: the left metadata area truncates with ellipsis, while action buttons keep a stable non-shrinking width. Never let long labels move or squeeze the card identity/icon.
- A card click is the single entry point when it already opens the same detail route. Do not add a duplicate 查看详情 link for the same action. Use `WorkbenchAssetCard`'s optional `footer-action` slot only for a semantically different action, such as opening a related workflow or creating an orchestration.
- Visible navigation actions inside cards, such as 打开工作流, must use the shared blue text-link treatment through the optional footer action slot so users can recognize them as clickable. Keep destructive or utility controls (delete, pin, more) semantically distinct.
- Responsive list defaults are 4 columns on large screens, 3 on compact desktop/laptop widths, 2 on tablet, and 1 on phones; title, metadata, footer copy, and detail grids must all allow truncation or wrapping without horizontal overflow.
- All card collections must use `workbench-list-grid` with the shared 4/3/2-column breakpoints and 18px gap. Legacy Arco `a-row/a-col` wrappers must add `workbench-list-grid` so their column sizing cannot drift from the shared grid.
- Detail pages opened from list cards must not render a 返回/回退 navigation control; each detail tab is self-contained so users can keep multiple records open. Keep only explicit 取消/退出编辑 actions for in-page editors or multi-step creation flows, and do not treat those workflow exits as detail-page back navigation.
- The primary detail of a list item belongs on its own route/page. Clicking a list item or its detail link opens that route in a new browser tab with `openRouteInNewTab` or an equivalent real `<a target="_blank" rel="noopener noreferrer">`. Do not open primary item details in a drawer or modal.
- Modals and drawers remain valid for short operations such as create, edit, delete confirmation, diff, or a focused preview; they are not the default container for an asset's full detail/editor page.
- Keep Prompt, Skill, Workflow, Multi-Agent, Data Asset, Dataset, Tool, Chat Service, Structured Service, and other asset lists visually consistent even when their detail capabilities differ.
- New list pages must be checked at wide and narrow desktop widths, keep the existing API/data semantics, and pass the UI type-check and production build.

Only an explicit user request for a different style overrides this default.
