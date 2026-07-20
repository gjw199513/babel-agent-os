<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    name?: string | null
    colorKey?: string | null
    image?: string | null
    size?: number
    square?: boolean
  }>(),
  {
    name: '资源',
    image: '',
    size: 48,
    square: true,
  },
)

type PaletteEntry = {
  from: string
  to: string
}

// Keep the visual system in one place. Names are hashed into this palette so
// the same asset keeps its identity while a large collection still gets a
// broad range of hues and light/dark treatments.
const palette: PaletteEntry[] = [
  { from: '#172554', to: '#1D4ED8' },
  { from: '#082F49', to: '#0369A1' },
  { from: '#083344', to: '#0E7490' },
  { from: '#0F3D3E', to: '#0F766E' },
  { from: '#052E16', to: '#166534' },
  { from: '#1E1B4B', to: '#4338CA' },
  { from: '#312E81', to: '#6D28D9' },
  { from: '#3B0764', to: '#7E22CE' },
  { from: '#4A044E', to: '#A21CAF' },
  { from: '#500724', to: '#BE185D' },
  { from: '#4C0519', to: '#BE123C' },
  { from: '#3F0D0D', to: '#991B1B' },
  { from: '#431407', to: '#9A3412' },
  { from: '#422006', to: '#854D0E' },
  { from: '#172554', to: '#1E40AF' },
  { from: '#1F2937', to: '#475569' },
  { from: '#DBEAFE', to: '#93C5FD' },
  { from: '#E0F2FE', to: '#7DD3FC' },
  { from: '#CCFBF1', to: '#99F6E4' },
  { from: '#DCFCE7', to: '#86EFAC' },
  { from: '#ECFCCB', to: '#BEF264' },
  { from: '#FEF3C7', to: '#FCD34D' },
  { from: '#FFEDD5', to: '#FDBA74' },
  { from: '#FCE7F3', to: '#F9A8D4' },
  { from: '#FFE4E6', to: '#FDA4AF' },
  { from: '#F3E8FF', to: '#D8B4FE' },
  { from: '#E2E8F0', to: '#94A3B8' },
  { from: '#F1F5F9', to: '#CBD5E1' },
]

const foregroundCandidates = ['#FFFFFF', '#111827'] as const

const imageFailed = ref(false)

const initials = computed(() => {
  const value = String(props.name || '').trim()
  if (!value) return '?'
  const compact = value.replace(/\s+/g, '')
  if ([...compact].some((character) => character.charCodeAt(0) > 127)) return compact.slice(0, 2)
  const words = value.split(/\s+/).filter(Boolean)
  return (words.length > 1 ? `${words[0][0]}${words[1][0]}` : compact.slice(0, 2)).toUpperCase()
})

const hexToRgb = (hex: string) => {
  const value = hex.replace('#', '')
  const normalized = value.length === 3
    ? value.split('').map((character) => `${character}${character}`).join('')
    : value

  return {
    red: Number.parseInt(normalized.slice(0, 2), 16) / 255,
    green: Number.parseInt(normalized.slice(2, 4), 16) / 255,
    blue: Number.parseInt(normalized.slice(4, 6), 16) / 255,
  }
}

const relativeLuminance = (hex: string) => {
  const rgb = hexToRgb(hex)
  const linearize = (channel: number) =>
    channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4

  return 0.2126 * linearize(rgb.red) + 0.7152 * linearize(rgb.green) + 0.0722 * linearize(rgb.blue)
}

const contrastRatio = (foreground: string, background: string) => {
  const foregroundLuminance = relativeLuminance(foreground)
  const backgroundLuminance = relativeLuminance(background)
  const lighter = Math.max(foregroundLuminance, backgroundLuminance)
  const darker = Math.min(foregroundLuminance, backgroundLuminance)
  return (lighter + 0.05) / (darker + 0.05)
}

const minimumContrast = (foreground: string, entry: PaletteEntry) =>
  Math.min(contrastRatio(foreground, entry.from), contrastRatio(foreground, entry.to))

const colors = computed(() => {
  let hash = 0
  const key = String(props.colorKey || props.name || '资源')
  for (const character of key) hash = (hash * 31 + character.charCodeAt(0)) >>> 0
  const entry = palette[hash % palette.length]
  const foreground = foregroundCandidates.reduce((best, candidate) =>
    minimumContrast(candidate, entry) > minimumContrast(best, entry) ? candidate : best,
  )

  return { ...entry, foreground }
})

const style = computed(() => ({
  '--asset-visual-from': colors.value.from,
  '--asset-visual-to': colors.value.to,
  '--asset-visual-foreground': colors.value.foreground,
}))

const imageSource = computed(() => {
  const value = props.image?.trim() || ''
  if (imageFailed.value) return ''
  // Builtin tools use the generated name-based visual identity. Ignore both
  // new and legacy provider icon URLs so old persisted configs cannot bring
  // the removed image assets back into the UI.
  if (/\/builtin-tools\/[^/]+\/icon(?:[/?#]|$)/.test(value)) return ''
  return /^(https?:\/\/|data:image\/|blob:|\/)/.test(value) ? value : ''
})

const handleImageError = () => {
  imageFailed.value = true
}

watch(
  () => props.image,
  () => {
    imageFailed.value = false
  },
)
</script>

<template>
  <a-avatar
    :size="size"
    :shape="square ? 'square' : 'circle'"
    :image-url="imageSource || undefined"
    class="workbench-asset-visual"
    :style="style"
    @error="handleImageError"
  >
    <span v-if="!imageSource" class="workbench-asset-visual__initials">{{ initials }}</span>
  </a-avatar>
</template>

<style scoped>
.workbench-asset-visual {
  flex: 0 0 auto;
  overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--asset-visual-foreground) 20%, transparent);
  background:
    radial-gradient(circle at 80% 15%, rgb(255 255 255 / 24%) 0 12%, transparent 13%),
    linear-gradient(135deg, var(--asset-visual-from), var(--asset-visual-to));
  color: var(--asset-visual-foreground);
  box-shadow: 0 6px 14px color-mix(in srgb, var(--asset-visual-from) 20%, transparent);
}

.workbench-asset-visual__initials {
  display: grid;
  width: 100%;
  height: 100%;
  place-items: center;
  color: var(--asset-visual-foreground);
  font-size: 14px;
  font-weight: 800;
  letter-spacing: 0.04em;
}
</style>
