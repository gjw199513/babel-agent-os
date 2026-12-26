import { defaultThemeId, themeMap, type ThemeId, type ThemeDefinition } from './registry'

let appliedStyleKeys = new Set<string>()

const setMetaThemeColor = (value: string) => {
  let meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
  if (!meta) {
    meta = document.createElement('meta')
    meta.name = 'theme-color'
    document.head.appendChild(meta)
  }
  meta.content = value
}

const setStyleVariables = (theme: ThemeDefinition) => {
  const root = document.documentElement
  const nextVariables = {
    ...theme.variables,
    ...theme.compatibility.css,
    '--app-primary-rgb': theme.compatibility.arcoRgb.primary,
    '--app-primary-hover-rgb': theme.compatibility.arcoRgb.primaryHover,
    '--app-success-rgb': theme.compatibility.arcoRgb.success,
    '--app-warning-rgb': theme.compatibility.arcoRgb.warning,
    '--app-danger-rgb': theme.compatibility.arcoRgb.danger,
    '--primary-6': 'var(--app-primary-rgb)',
    '--primary-5': 'var(--app-primary-hover-rgb)',
    '--link-6': 'var(--app-primary-rgb)',
    '--success-6': 'var(--app-success-rgb)',
    '--warning-6': 'var(--app-warning-rgb)',
    '--danger-6': 'var(--app-danger-rgb)',
  }

  appliedStyleKeys.forEach((key) => {
    if (!(key in nextVariables)) root.style.removeProperty(key)
  })

  Object.entries(nextVariables).forEach(([key, value]) => root.style.setProperty(key, value))
  appliedStyleKeys = new Set(Object.keys(nextVariables))
}

export const resolveTheme = (themeId: ThemeId): ThemeDefinition =>
  themeMap[themeId] ?? themeMap[defaultThemeId]

export const applyTheme = (themeId: ThemeId): ThemeDefinition => {
  const theme = resolveTheme(themeId)

  if (typeof document === 'undefined') return theme

  const root = document.documentElement
  root.dataset.theme = theme.id
  root.dataset.themeMode = theme.mode
  root.classList.toggle('dark', theme.mode === 'dark')
  root.style.colorScheme = theme.mode
  root.style.setProperty('--app-theme-ready', '1')
  setStyleVariables(theme)
  setMetaThemeColor(theme.variables['--app-bg'])

  window.dispatchEvent(
    new CustomEvent('babel-theme-change', {
      detail: { themeId: theme.id, mode: theme.mode },
    }),
  )

  return theme
}
