import { defaultThemeId, themeMap, type ThemeId } from './registry'

const toRgb = (value: string) => {
  const hex = value.trim().replace('#', '')
  const normalized =
    hex.length === 3
      ? hex
          .split('')
          .map((char) => `${char}${char}`)
          .join('')
      : hex

  if (!/^[0-9a-fA-F]{6}$/.test(normalized)) return ''

  const red = parseInt(normalized.slice(0, 2), 16)
  const green = parseInt(normalized.slice(2, 4), 16)
  const blue = parseInt(normalized.slice(4, 6), 16)
  return `${red}, ${green}, ${blue}`
}

export const applyTheme = (themeId: ThemeId) => {
  const theme = themeMap[themeId] ?? themeMap[defaultThemeId]
  const root = document.documentElement

  root.dataset.theme = theme.id
  root.dataset.themeMode = theme.mode

  Object.entries(theme.variables).forEach(([key, value]) => {
    root.style.setProperty(key, value)
  })

  const rgbTokens = {
    '--app-primary-rgb': theme.variables['--app-primary'],
    '--app-primary-hover-rgb': theme.variables['--app-primary-hover'],
    '--app-success-rgb': theme.variables['--app-success'],
    '--app-warning-rgb': theme.variables['--app-warning'],
    '--app-danger-rgb': theme.variables['--app-danger'],
  }

  Object.entries(rgbTokens).forEach(([key, value]) => {
    const rgb = value ? toRgb(value) : ''
    if (rgb) root.style.setProperty(key, rgb)
  })
}
