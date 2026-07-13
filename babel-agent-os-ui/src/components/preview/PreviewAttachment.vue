<script setup lang="ts">
import { computed, ref } from 'vue'
import FilePreviewModal, { type PreviewFile } from './FilePreviewModal.vue'

type ExtensionPalette = {
  bg: string
  fg: string
  stroke: string
}

const props = withDefaults(
  defineProps<{
    file: PreviewFile
    removable?: boolean
  }>(),
  {
    removable: false,
  },
)

const emits = defineEmits<{
  remove: []
}>()

const previewVisible = ref(false)

const extensionFromName = computed(() => {
  const name = props.file.name || ''
  const extension = name.split('.').pop()?.toLowerCase()
  return extension && extension !== name.toLowerCase() && extension.length <= 5 ? extension : ''
})

const extension = computed(() => {
  if (extensionFromName.value) return extensionFromName.value

  const type = (props.file.type || '').toLowerCase()
  if (type.includes('pdf')) return 'pdf'
  if (type.includes('word') || type.includes('document')) return 'doc'
  if (type.includes('excel') || type.includes('spreadsheet')) return 'xls'
  if (type.includes('powerpoint') || type.includes('presentation')) return 'ppt'
  if (type.includes('markdown')) return 'md'
  if (type.includes('text')) return 'txt'
  if (type.startsWith('image/')) return type.replace('image/', '') || 'img'
  return 'file'
})

const extensionLabel = computed(() => extension.value.toUpperCase().slice(0, 5))

const palette = computed<ExtensionPalette>(() => {
  switch (extension.value) {
    case 'pdf':
      return { bg: '#FADBD8', fg: '#7F1D1D', stroke: '#F0B7AF' }
    case 'doc':
    case 'docx':
      return { bg: '#D4E6F1', fg: '#1E3A8A', stroke: '#9EC5E0' }
    case 'xls':
    case 'xlsx':
      return { bg: '#D5F5E3', fg: '#14532D', stroke: '#A4D9BA' }
    case 'ppt':
    case 'pptx':
      return { bg: '#FAE5D3', fg: '#7C2D12', stroke: '#E9BE99' }
    case 'md':
    case 'markdown':
      return { bg: '#E8DAEF', fg: '#4C1D95', stroke: '#C8B0DA' }
    case 'txt':
    case 'csv':
      return { bg: '#EAF2F8', fg: '#164E63', stroke: '#B8D2E4' }
    case 'html':
    case 'xml':
      return { bg: '#FCF3CF', fg: '#713F12', stroke: '#E7D58E' }
    case 'json':
    case 'js':
    case 'py':
      return { bg: '#E5E8E8', fg: '#374151', stroke: '#CBD0D0' }
    default:
      return { bg: '#F2F3F5', fg: '#374151', stroke: '#D8DCE0' }
  }
})

const openPreview = () => {
  if (!props.file.url) return
  previewVisible.value = true
}
</script>

<template>
  <button
    type="button"
    class="preview-attachment"
    :class="{ 'is-removable': props.removable }"
    :title="props.file.name"
    @click="openPreview"
  >
    <svg class="preview-attachment-icon" viewBox="0 0 44 38" aria-hidden="true">
      <rect
        x="3"
        y="3"
        width="38"
        height="32"
        rx="8"
        :fill="palette.bg"
        :stroke="palette.stroke"
      />
      <path d="M31 3v9h10" fill="none" :stroke="palette.stroke" stroke-width="1.5" />
      <text
        x="22"
        y="24"
        text-anchor="middle"
        dominant-baseline="middle"
        :fill="palette.fg"
        font-size="10"
        font-weight="700"
      >
        {{ extensionLabel }}
      </text>
    </svg>
    <span class="preview-attachment-name">{{ props.file.name }}</span>
    <icon-close
      v-if="props.removable"
      class="preview-attachment-remove"
      @click.stop="emits('remove')"
    />
  </button>
  <file-preview-modal v-model:visible="previewVisible" :file="props.file" />
</template>

<style scoped>
.preview-attachment {
  box-sizing: border-box;
  display: inline-flex;
  align-items: center;
  width: min(286px, 100%);
  height: 44px;
  padding: 5px 10px 5px 5px;
  gap: 9px;
  border: 1px solid var(--app-border, #c7d2fe);
  border-radius: 10px;
  appearance: none;
  background: var(--app-surface, #ffffff);
  color: var(--app-text, #111827);
  cursor: pointer;
  font: inherit;
  text-align: left;
  vertical-align: top;
  white-space: nowrap;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease,
    transform 0.16s ease;
}

.preview-attachment:hover {
  border-color: rgb(var(--primary-5, 99 102 241));
  box-shadow: 0 6px 18px rgba(46, 75, 180, 0.12);
  transform: translateY(-1px);
}

.preview-attachment-icon {
  flex: 0 0 42px;
  width: 42px;
  height: 36px;
}

.preview-attachment-name {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  color: var(--app-text, #111827);
  font-size: 13px;
  line-height: 1.2;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview-attachment-remove {
  flex: 0 0 auto;
  color: var(--app-text-secondary, #6b7280);
  opacity: 0;
  transition:
    color 0.16s ease,
    opacity 0.16s ease;
}

.preview-attachment.is-removable:hover .preview-attachment-remove {
  opacity: 1;
}

.preview-attachment-remove:hover {
  color: var(--app-text, #111827);
}
</style>
