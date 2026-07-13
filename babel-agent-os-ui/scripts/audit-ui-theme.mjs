import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'

const root = process.cwd()
const sourceRoots = ['src/views', 'src/components']

const patterns = {
  nativeControl: /<(button|input|select|textarea|option)\b/g,
  arcoControl:
    /<a-(button|input|input-password|input-search|select|textarea|checkbox|radio|switch|slider|input-number|input-tag|date-picker|modal|drawer|dropdown|menu|card|table|form|form-item|tabs|collapse|tag|alert|empty|avatar|upload)\b/g,
  hardcodedNeutralClass:
    /\b(?:bg|text|border)-(?:white|black|gray|slate|zinc|neutral)(?:-\d{2,3})?\b/g,
  hardcodedColor: /#[0-9a-fA-F]{3,8}|rgba?\(/g,
}

const ignoredColorFiles = new Set(['src/components/icons/IconEmpty.vue'])

const allowedNativeControlFiles = new Set([
  'src/components/preview/HtmlOutput.vue',
])

const allowedNativeControlTags = new Set(['canvas', 'iframe'])

const walkVueFiles = (dir) => {
  const abs = join(root, dir)
  const entries = readdirSync(abs)
  return entries.flatMap((entry) => {
    const path = join(abs, entry)
    const stat = statSync(path)
    if (stat.isDirectory()) return walkVueFiles(relative(root, path))
    if (path.endsWith('.vue')) return [path]
    return []
  })
}

const countMatches = (content, pattern) => {
  const matches = content.match(pattern)
  return matches ? matches.length : 0
}

const isAllowedNativeControl = (content, match, rel) => {
  const tag = match[1]
  if (allowedNativeControlTags.has(tag)) return true
  if (allowedNativeControlFiles.has(rel)) return true

  const start = match.index
  const end = content.indexOf('>', start)
  const source = content.slice(start, end === -1 ? start + 240 : end + 1)

  if (tag === 'input') {
    const isFileInput = /\btype=(["'])file\1/.test(source)
    const isHidden = /\bclass=(["'])[^"']*\bhidden\b[^"']*\1/.test(source) || /\bhidden\b/.test(source)
    if (isFileInput && isHidden) return true
  }

  return false
}

const countActionableNativeControls = (content, rel) => {
  let count = 0
  for (const match of content.matchAll(patterns.nativeControl)) {
    if (!isAllowedNativeControl(content, match, rel)) count += 1
  }
  return count
}

const summarize = (key, files, options = {}) => {
  const rows = []
  for (const file of files) {
    const rel = relative(root, file)
    if (options.ignore?.has(rel)) continue

    const content = readFileSync(file, 'utf8')
    const count = key === 'nativeControl'
      ? countActionableNativeControls(content, rel)
      : countMatches(content, patterns[key])
    if (count > 0) rows.push({ file: rel, count })
  }
  rows.sort((a, b) => b.count - a.count || a.file.localeCompare(b.file))
  return rows
}

const files = sourceRoots.flatMap(walkVueFiles)
const nativeRows = summarize('nativeControl', files)
const arcoRows = summarize('arcoControl', files)
const neutralRows = summarize('hardcodedNeutralClass', files)
const colorRows = summarize('hardcodedColor', files, { ignore: ignoredColorFiles })

const printTop = (title, rows, limit = 20) => {
  console.log(`\n${title}`)
  if (rows.length === 0) {
    console.log('  none')
    return
  }
  for (const row of rows.slice(0, limit)) {
    console.log(`${String(row.count).padStart(4, ' ')}  ${row.file}`)
  }
  if (rows.length > limit) {
    console.log(`  ... ${rows.length - limit} more files`)
  }
}

console.log('Babel Agent OS UI theme compatibility audit')
console.log(`Vue files scanned: ${files.length}`)
console.log(`Files using Arco components: ${arcoRows.length}`)
console.log(`Files using native controls: ${nativeRows.length}`)
console.log(`Files with neutral Tailwind hardcoding: ${neutralRows.length}`)
console.log(`Files with literal colors: ${colorRows.length}`)

printTop('Native controls to review', nativeRows)
printTop('Arco usage density', arcoRows)
printTop('Hardcoded neutral Tailwind classes', neutralRows)
printTop('Literal colors outside token registry', colorRows)

console.log('\nPolicy')
console.log('- Prefer Arco components for buttons, inputs, selectors, modals, drawers, tabs, tables, cards, tags, alerts, and empty states.')
console.log('- Hidden native file inputs, canvas/WebGL effects, iframe preview output, Mermaid, code highlight, and third-party graph editors may stay custom when Arco cannot express the interaction.')
console.log('- Hardcoded colors should move to theme tokens or tightly scoped preview/visualization modules.')
