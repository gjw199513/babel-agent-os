import { EditorView } from '@codemirror/view'
import type { ThemeId, ThemeDefinition } from './registry'
import { defaultThemeId, themeMap } from './registry'

const resolve = (themeId: ThemeId = defaultThemeId): ThemeDefinition =>
  themeMap[themeId] ?? themeMap[defaultThemeId]

const mermaidVariables = (theme: ThemeDefinition) => ({
  background: theme.compatibility.mermaid.background,
  primaryColor: theme.compatibility.mermaid.surface,
  primaryTextColor: theme.compatibility.mermaid.text,
  primaryBorderColor: theme.compatibility.mermaid.border,
  lineColor: theme.compatibility.mermaid.border,
  secondaryColor: theme.compatibility.mermaid.soft,
  tertiaryColor: theme.compatibility.mermaid.background,
  nodeBorder: theme.compatibility.mermaid.border,
  clusterBkg: theme.compatibility.mermaid.soft,
  clusterBorder: theme.compatibility.mermaid.border,
  titleColor: theme.compatibility.mermaid.text,
  edgeLabelBackground: theme.compatibility.mermaid.surface,
  fontFamily:
    'ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans SC", sans-serif',
  fontSize: '14px',
})
export const getMermaidConfig = (themeId: ThemeId = defaultThemeId) => {
  const theme = resolve(themeId)
  return {
    startOnLoad: true,
    theme: 'base' as const,
    themeVariables: mermaidVariables(theme),
    securityLevel: 'loose' as const,
    flowchart: {
      htmlLabels: true,
      curve: 'linear' as const,
      useMaxWidth: false,
    },
  }
}

export const getCodeMirrorTheme = (themeId: ThemeId = defaultThemeId) => {
  const theme = resolve(themeId)
  return EditorView.theme({
    '&': {
      color: theme.variables['--app-code-text'],
      backgroundColor: theme.variables['--app-code-bg'],
    },
    '.cm-content': {
      caretColor: theme.variables['--app-primary'],
      fontFamily: theme.variables['--app-font-mono'],
    },
    '.cm-cursor, .cm-dropCursor': { borderLeftColor: theme.variables['--app-primary'] },
    '.cm-selectionBackground, ::selection': {
      backgroundColor: theme.variables['--app-graph-selection'],
    },
    '.cm-gutters': {
      color: theme.variables['--app-code-muted'],
      backgroundColor: theme.variables['--app-code-bg'],
      borderRightColor: theme.variables['--app-divider'],
    },
    '.cm-activeLine, .cm-activeLineGutter': {
      backgroundColor: theme.variables['--app-surface-muted'],
    },
    '.cm-tooltip': {
      color: theme.variables['--app-text'],
      backgroundColor: theme.variables['--app-overlay'],
      borderColor: theme.variables['--app-border'],
    },
  })
}

export const getVueFlowTheme = (themeId: ThemeId = defaultThemeId) => {
  const theme = resolve(themeId)
  return {
    '--vue-flow-background': theme.variables['--app-bg'],
    '--vue-flow-node': theme.variables['--app-graph-node'],
    '--vue-flow-node-selected': theme.variables['--app-graph-node-selected'],
    '--vue-flow-edge': theme.variables['--app-graph-edge'],
    '--vue-flow-edge-active': theme.variables['--app-graph-edge-active'],
    '--vue-flow-handle': theme.variables['--app-graph-handle'],
    '--vue-flow-minimap': theme.variables['--app-graph-minimap'],
    '--vue-flow-selection': theme.variables['--app-graph-selection'],
  }
}

export const getEchartsTheme = (themeId: ThemeId = defaultThemeId) => {
  const theme = resolve(themeId)
  return {
    backgroundColor: theme.variables['--app-bg'],
    textStyle: {
      color: theme.variables['--app-text'],
      fontFamily: theme.variables['--app-font-body'],
    },
    axisLine: { lineStyle: { color: theme.variables['--app-border'] } },
    axisLabel: { color: theme.variables['--app-text-secondary'] },
    splitLine: { lineStyle: { color: theme.variables['--app-divider'] } },
    color: [1, 2, 3, 4, 5, 6].map((index) => theme.variables[`--app-chart-${index}`]),
  }
}

export const getMarkdownTheme = (themeId: ThemeId = defaultThemeId) => {
  const theme = resolve(themeId)
  return {
    color: theme.variables['--app-text'],
    mutedColor: theme.variables['--app-text-secondary'],
    linkColor: theme.variables['--app-primary'],
    borderColor: theme.variables['--app-border'],
    codeBackground: theme.variables['--app-code-bg'],
    codeColor: theme.variables['--app-code-text'],
  }
}

export const getThemeAdapters = (themeId: ThemeId = defaultThemeId) => ({
  mermaid: getMermaidConfig(themeId),
  codeMirror: getCodeMirrorTheme(themeId),
  vueFlow: getVueFlowTheme(themeId),
  echarts: getEchartsTheme(themeId),
  markdown: getMarkdownTheme(themeId),
})
