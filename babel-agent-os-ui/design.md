<!-- Hallmark · locked system · Babel Agent OS UI · 2026-08-01 -->

# Babel Agent OS UI Design System

This is the locked visual system for the Vue application. It is an application
workbench redesign, not a marketing-page template: the route tree, information
architecture, business copy, data contracts, and component ownership remain
unchanged.

## Intent

- **Audience:** professional builders, operators, and analysts who configure,
  debug, inspect, and run agents and workflows.
- **Tone:** technical, austere, and deliberate. Information density is carried
  by hierarchy, rules, and whitespace rather than decorative gradients.
- **Primary action:** make the next configuration or run decision obvious.
- **Genre:** modern-minimal with a workbench-first structure.

## Shared DNA

- Body/UI uses the local system stack declared by `--font-body`; code and
  identifiers use `--font-mono`. No remote font dependency is permitted.
- Colors originate in the five `ThemeDefinition` palettes in
  `src/theme/registry.ts`, expressed as OKLCH semantic tokens. Components use
  `var(--app-*)`; Tailwind, Arco, Mermaid, CodeMirror, Vue Flow, and ECharts
  consume compatibility adapters derived from that source.
- Spacing follows the 4pt rhythm: 2 / 4 / 8 / 12 / 16 / 24 / 40 / 64px.
- Controls share stable heights, border widths, focus rings, and state meaning
  across themes. Theme personality comes from surface temperature, rule weight,
  text hierarchy, grid texture, and motion cadence—not changed geometry.
- Motion uses named easing and duration tokens. Only transform and opacity are
  animated for spatial UI; reduced motion collapses to an opacity crossfade.
- App chrome must never use pure `#000` or `#fff`, decorative gradients, or
  unscoped default `ease` transitions. User-authored content previews may retain
  their own isolated rendering semantics.

## Five Theme Personalities

| ID                   | Personality              | Paper / surface                 | Accent          | Material cue                  |
| -------------------- | ------------------------ | ------------------------------- | --------------- | ----------------------------- |
| `babel-professional` | trusted daily workbench  | warm paper / cool surface       | cobalt          | restrained hairline rules     |
| `agent-console`      | live engineering console | near-black / raised charcoal    | electric green  | compact rows, no glow         |
| `local-lab`          | precise local experiment | neutral paper / white surface   | cobalt-black    | faint cross-grid              |
| `workflow-grid`      | spatial graph desk       | warm mid-paper / cream surface  | signal yellow   | dense graph grid, firm rules  |
| `quiet-analyst`      | low-glare reading desk   | charcoal / quiet raised surface | lavender indigo | calm contrast, minimal shadow |

Every theme retains its ID, mode, name, description, saved preference, and
primary hue. None is a disposable color skin and no sixth theme is introduced.

## Semantic Token Contract

The required contract is enumerated in `src/theme/contract.ts`. It covers:

- canvas, surface, text, accent, rule, focus, and status triads;
- chart and graph tokens for data-heavy screens;
- code tokens for editors and Markdown output;
- type, geometry, motion, and elevation tokens.

Legacy `--app-text-muted` and `--app-text-subtle` remain aliases during
migration. New code must use `--app-text-secondary` and
`--app-text-tertiary` directly. Tailwind/shadcn variables are bridges only.

## Renderer Adapters

`src/theme/adapters.ts` is the single handoff for Mermaid, CodeMirror, Vue Flow,
ECharts, Markdown, and future renderers. User-content themes are not silently
overwritten; adapters style the surrounding chrome and provide readable syntax,
graph, chart, and focus colors from the active application theme.

## Component Voice

- Cards and panels are boundary-led. Avoid card-in-card nesting when a divider
  or section rhythm can carry the hierarchy.
- Primary actions use the theme accent sparingly. Secondary actions use text and
  a hairline rule; soft accent fills are reserved for selected/active states.
- Tables use paper-toned headers and rule hierarchy rather than large colored
  blocks. Side-rail active state uses a locator and text weight.
- Inputs, dialogs, dropdowns, tables, graph nodes, code panels, and empty states
  must expose default, hover, focus-visible, active, disabled, loading, error,
  and success states where applicable.

## Responsive Milestones

1. **Desktop theme closure:** all five themes, adapters, state rules, and core
   routes are visually coherent at the current desktop workbench width.
2. **Hallmark responsive closure:** remove the legacy 1200px floor and verify
   320 / 375 / 414 / 768px with no horizontal scroll, wrapping headers, and
   one-column section heads. Until that browser matrix is run, the project must
   not claim full responsive completion.

## Verification Contract

- `npm run type-check`
- `npm run build-only`
- `npm run test:unit -- --run`
- `npm run audit:theme`
- contract checks: all required tokens present; no unknown `--app-*` usage; no
  pure black/white in app chrome; dark class, `color-scheme`, persistence, and
  renderer adapters update together.
