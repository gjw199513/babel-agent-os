/**
 * The application theme contract is intentionally semantic. Components should
 * consume these tokens instead of reaching into a theme's palette or using a
 * literal colour. Third-party compatibility values live beside the contract,
 * but are never the design source of truth.
 */

export const requiredThemeTokens = [
  '--app-bg',
  '--app-bg-muted',
  '--app-canvas-grid',
  '--app-surface',
  '--app-surface-muted',
  '--app-surface-elevated',
  '--app-overlay',
  '--app-text',
  '--app-text-secondary',
  '--app-text-tertiary',
  '--app-text-disabled',
  '--app-text-inverse',
  '--app-primary',
  '--app-primary-hover',
  '--app-primary-pressed',
  '--app-primary-soft',
  '--app-primary-foreground',
  '--app-border',
  '--app-border-strong',
  '--app-divider',
  '--app-focus',
  '--app-focus-gap',
  '--app-focus-on-accent',
  '--app-success',
  '--app-success-soft',
  '--app-success-foreground',
  '--app-warning',
  '--app-warning-soft',
  '--app-warning-foreground',
  '--app-danger',
  '--app-danger-soft',
  '--app-danger-foreground',
  '--app-info',
  '--app-info-soft',
  '--app-info-foreground',
  '--app-chart-1',
  '--app-chart-2',
  '--app-chart-3',
  '--app-chart-4',
  '--app-chart-5',
  '--app-chart-6',
  '--app-graph-node',
  '--app-graph-node-selected',
  '--app-graph-edge',
  '--app-graph-edge-active',
  '--app-graph-handle',
  '--app-graph-minimap',
  '--app-graph-selection',
  '--app-code-bg',
  '--app-code-text',
  '--app-code-muted',
  '--app-code-keyword',
  '--app-code-string',
  '--app-code-number',
  '--app-code-comment',
  '--app-code-error',
  '--app-font-body',
  '--app-font-mono',
  '--app-weight-body',
  '--app-weight-heading',
  '--app-tracking-label',
  '--app-line-height-body',
  '--app-radius-xs',
  '--app-radius-sm',
  '--app-radius-md',
  '--app-radius-lg',
  '--app-control-height',
  '--app-row-height',
  '--app-rule-width',
  '--app-ease-out',
  '--app-ease-in',
  '--app-ease-in-out',
  '--app-duration-micro',
  '--app-duration-short',
  '--app-duration-long',
  '--app-motion-scale',
  '--app-shadow-whisper',
  '--app-shadow-raised',
] as const

export type ThemeSemanticToken = (typeof requiredThemeTokens)[number]

export type ThemeVariables = Record<string, string> & Record<ThemeSemanticToken, string>

export type ThemeCompatibility = {
  /** CSS variables kept for Tailwind/shadcn consumers during migration. */
  css: Record<string, string>
  /** Arco expects RGB tuples rather than CSS colour functions. */
  arcoRgb: Record<string, string>
  /** Mermaid's bundled parser does not accept OKLCH; this is a derived bridge. */
  mermaid: Record<string, string>
}

export type ThemeTraits = {
  material: 'paper' | 'console' | 'lab' | 'grid' | 'quiet'
  density: 'airy' | 'compact' | 'precise' | 'dense' | 'calm'
  canvasPattern: 'none' | 'micro-grid' | 'cross-grid' | 'dot-grid'
}

export type ThemeDefinition = {
  id: ThemeId
  nameKey: string
  descriptionKey: string
  mode: ThemeMode
  swatches: string[]
  variables: ThemeVariables
  compatibility: ThemeCompatibility
  traits: ThemeTraits
}

export type ThemeId =
  'babel-professional' | 'agent-console' | 'local-lab' | 'workflow-grid' | 'quiet-analyst'

export type ThemeMode = 'light' | 'dark'

export const isThemeSemanticToken = (value: string): value is ThemeSemanticToken =>
  (requiredThemeTokens as readonly string[]).includes(value)
