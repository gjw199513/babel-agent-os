import { describe, expect, it } from 'vitest'
import { getMermaidConfig } from './adapters'
import { requiredThemeTokens } from './contract'
import { themeRegistry } from './registry'

describe('application theme contract', () => {
  it('keeps the five registered personalities complete', () => {
    expect(themeRegistry.map((theme) => theme.id)).toEqual([
      'babel-professional',
      'agent-console',
      'local-lab',
      'workflow-grid',
      'quiet-analyst',
    ])

    themeRegistry.forEach((theme) => {
      requiredThemeTokens.forEach((token) => {
        expect(theme.variables[token], `${theme.id} is missing ${token}`).toBeTruthy()
      })
    })
  })

  it('does not introduce pure black or white hex literals in the theme source', () => {
    const serialized = JSON.stringify(themeRegistry)
    expect(serialized).not.toMatch(/#(?:000000|ffffff|000|fff)(?:["')]|$)/i)
    expect(serialized).not.toMatch(/oklch\(100%\s+0(?:[\s/)]|$)/i)
  })

  it('keeps Mermaid on the derived compatibility bridge', () => {
    themeRegistry.forEach((theme) => {
      const config = getMermaidConfig(theme.id)
      expect(config.theme).toBe('base')
      expect(JSON.stringify(config)).not.toMatch(/oklch/i)
      expect(config.themeVariables.fontFamily).not.toContain('Arial')
    })
  })
})
