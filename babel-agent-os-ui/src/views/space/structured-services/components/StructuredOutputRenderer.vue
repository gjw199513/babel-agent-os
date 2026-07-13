<script setup lang="ts">
import { computed } from 'vue'
import {
  CodeOutput,
  HtmlOutput,
  JsonOutput,
  MarkdownOutput,
  MermaidOutput,
  TextOutput,
} from '@/components/preview'
import PreviewAttachment from '@/components/preview/PreviewAttachment.vue'
import type { PreviewFile } from '@/components/preview/FilePreviewModal.vue'

type OutputField = {
  name: string
  type: string
  description?: string
}

type OutputConfig = {
  componentType?: string
  label?: string
  displayFormat?: string
  syntax_highlight?: boolean
  auto_copy?: boolean
  html_show_copy_button?: boolean
  html_show_download_button?: boolean
  html_show_export_image_button?: boolean
  dateFormat?: string
  datetimeFormat?: string
  code_language?: string
  mermaid_theme?: string
  mermaid_max_width?: number
  mermaid_show_copy_button?: boolean
  mermaid_show_download_button?: boolean
}

type NormalizedFile = PreviewFile & {
  originalValue?: any
}

const props = defineProps<{
  outputs?: OutputField[]
  outputData?: Record<string, any> | null
  outputConfigs?: Record<string, OutputConfig>
  compact?: boolean
}>()

const configuredOutputs = computed(() => props.outputs || [])

const hasStructuredOutputs = computed(() => configuredOutputs.value.length > 0)

const inferFormat = (field: OutputField, config?: OutputConfig): string => {
  if (config?.displayFormat) return config.displayFormat
  if (config?.componentType === 'file') return 'file'

  const type = (field.type || '').toLowerCase()
  const semanticName = `${field.name || ''} ${field.description || ''}`.toLowerCase()
  if (type.includes('video') || semanticName.includes('video') || semanticName.includes('视频')) return 'video'
  if (type.includes('image') || semanticName.includes('image') || semanticName.includes('图片')) return 'image'
  if (
    type.includes('file') ||
    type.includes('document') ||
    type.includes('pdf') ||
    semanticName.includes('file') ||
    semanticName.includes('document') ||
    semanticName.includes('文档')
  ) return 'file'
  if (type.includes('json') || type.includes('object') || type.includes('dict') || semanticName.includes('json')) return 'json'
  if (type.includes('markdown') || type.includes('md') || semanticName.includes('markdown')) return 'markdown'
  if (type.includes('html')) return 'html'
  if (type.includes('code')) return 'code'
  if (type.includes('date') || type.includes('time')) return 'datetime'
  return 'text'
}

const valueFor = (field: OutputField) => {
  if (!props.outputData) return undefined
  return unwrapOutputValue(props.outputData[field.name])
}

const unwrapOutputValue = (value: any): any => {
  if (Array.isArray(value)) return value.map(unwrapOutputValue)
  if (!value || typeof value !== 'object') return value
  if ('content' in value) return unwrapOutputValue(value.content)
  if ('value' in value) return unwrapOutputValue(value.value)
  if ('text' in value && Object.keys(value).length <= 2) return unwrapOutputValue(value.text)
  if ('result' in value && Object.keys(value).length <= 2) return unwrapOutputValue(value.result)
  if ('data' in value && Object.keys(value).length <= 2) return unwrapOutputValue(value.data)
  return value
}

const unwrapFilePayload = (value: any): any => {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return unwrapOutputValue(value)
  const keys = Object.keys(value)
  const hasFileIdentity = ['url', 'file_url', 'image_url', 'video_url', 'download_url', 'src', 'href', 'name', 'filename', 'file_name', 'type', 'mime_type', 'content_type'].some((key) => key in value)
  if (hasFileIdentity) return value
  if ('content' in value) return unwrapFilePayload(value.content)
  if ('value' in value) return unwrapFilePayload(value.value)
  if ('data' in value && keys.length <= 2) return unwrapFilePayload(value.data)
  return value
}

const stringifyDisplayValue = (value: any): string => {
  const unwrapped = unwrapOutputValue(value)
  if (unwrapped === undefined || unwrapped === null) return ''
  if (Array.isArray(unwrapped)) return unwrapped.map(stringifyDisplayValue).filter(Boolean).join(', ')
  if (typeof unwrapped === 'string' || typeof unwrapped === 'number' || typeof unwrapped === 'boolean') return String(unwrapped)
  if (typeof unwrapped === 'object') {
    const label = unwrapped.name || unwrapped.filename || unwrapped.file_name || unwrapped.title || unwrapped.url || unwrapped.href
    if (label) return String(label)
    try {
      return JSON.stringify(unwrapped, null, 2)
    } catch {
      return String(unwrapped)
    }
  }
  return String(unwrapped)
}

const configFor = (field: OutputField): OutputConfig => {
  return props.outputConfigs?.[field.name] || {}
}

const labelFor = (field: OutputField) => {
  return configFor(field).label || field.description || field.name
}

const isEmptyValue = (value: any) => value === undefined || value === null || value === ''

const isUrl = (value: any) => typeof value === 'string' && /^https?:\/\/\S+$/i.test(value)

const extensionFromUrl = (url: string) => {
  const clean = url.split('?')[0].split('#')[0]
  return clean.includes('.') ? clean.split('.').pop()?.toLowerCase() || '' : ''
}

const mimeFromUrl = (url: string) => {
  const extension = extensionFromUrl(url)
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg'].includes(extension)) return `image/${extension === 'jpg' ? 'jpeg' : extension}`
  if (['mp4', 'webm', 'ogg', 'mov', 'm4v'].includes(extension)) return `video/${extension === 'mov' ? 'quicktime' : extension}`
  if (extension === 'pdf') return 'application/pdf'
  if (extension === 'docx') return 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
  if (extension === 'xlsx') return 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  if (extension === 'pptx') return 'application/vnd.openxmlformats-officedocument.presentationml.presentation'
  if (['md', 'markdown'].includes(extension)) return 'text/markdown'
  if (['txt', 'csv', 'json', 'xml', 'html'].includes(extension)) return 'text/plain'
  return ''
}

const isImageUrl = (url: string) => {
  const extension = extensionFromUrl(url)
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg'].includes(extension)) return true
  return /image|photo|picture|img|commons\.wikimedia\.org\/wiki\/Special:Redirect\/file/i.test(url)
}

const isVideoUrl = (url: string) => {
  const extension = extensionFromUrl(url)
  if (['mp4', 'webm', 'ogg', 'mov', 'm4v'].includes(extension)) return true
  return /video|mp4|webm|mov|m4v/i.test(url)
}

const isPreviewableDocumentUrl = (url: string) => {
  const extension = extensionFromUrl(url)
  return ['pdf', 'docx', 'xlsx', 'pptx', 'md', 'markdown', 'txt', 'csv', 'json', 'xml', 'html'].includes(extension)
}

const urlFromValue = (value: any): string => {
  const unwrapped = unwrapFilePayload(value)
  if (typeof unwrapped === 'string') return unwrapped
  if (!unwrapped || typeof unwrapped !== 'object') return ''
  return String(
    unwrapped.url ||
      unwrapped.file_url ||
      unwrapped.image_url ||
      unwrapped.video_url ||
      unwrapped.download_url ||
      unwrapped.src ||
      unwrapped.href ||
      '',
  )
}

const formatDateToken = (date: Date, format: string) => {
  const pad = (num: number) => String(num).padStart(2, '0')
  return format
    .replace(/YYYY/g, String(date.getFullYear()))
    .replace(/MM/g, pad(date.getMonth() + 1))
    .replace(/DD/g, pad(date.getDate()))
    .replace(/HH/g, pad(date.getHours()))
    .replace(/mm/g, pad(date.getMinutes()))
    .replace(/ss/g, pad(date.getSeconds()))
}

const formatDateValue = (value: any, field: OutputField, config?: OutputConfig) => {
  if (!value) return value
  const raw = stringifyDisplayValue(value)
  const normalized = raw.includes('T') ? raw : raw.replace(' ', 'T')
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return raw
  const type = (field.type || '').toLowerCase()
  const format = config?.datetimeFormat || config?.dateFormat || (type === 'date' ? 'YYYY-MM-DD' : 'YYYY-MM-DD HH:mm:ss')
  return formatDateToken(date, format)
}

const normalizeFile = (value: any, fallbackName: string): NormalizedFile | null => {
  if (!value) return null
  const unwrapped = unwrapFilePayload(value)
  if (typeof unwrapped === 'string') {
    const urlName = decodeURIComponent(unwrapped.split('?')[0].split('/').pop() || '')
    return {
      name: urlName || fallbackName,
      url: unwrapped,
      type: mimeFromUrl(unwrapped),
      originalValue: value,
    }
  }
  if (typeof unwrapped === 'object') {
    const url = urlFromValue(unwrapped)
    const urlName = url ? decodeURIComponent(String(url).split('?')[0].split('/').pop() || '') : ''
    const explicitName = unwrapped.name || unwrapped.filename || unwrapped.file_name || unwrapped.title
    if (!url && !explicitName) return null
    return {
      name: explicitName || urlName || fallbackName,
      url: url || undefined,
      type: unwrapped.type || unwrapped.mime_type || unwrapped.content_type || (url ? mimeFromUrl(url) : ''),
      originalValue: value,
    }
  }
  return null
}

const normalizeFiles = (value: any, fallbackName: string): NormalizedFile[] => {
  const unwrapped = unwrapFilePayload(value)
  const values = Array.isArray(unwrapped) ? unwrapped : [unwrapped]
  return values
    .map((item, index) => normalizeFile(item, index === 0 ? fallbackName : `${fallbackName}-${index + 1}`))
    .filter((item): item is NormalizedFile => Boolean(item))
}

const imageUrls = (value: any) => normalizeFiles(value, 'image').map((file) => file.url || '')

const videoFiles = (value: any, fallbackName: string) => {
  return normalizeFiles(value, fallbackName).filter((file) => {
    const type = (file.type || '').toLowerCase()
    return type.startsWith('video/') || Boolean(file.url && isVideoUrl(file.url))
  })
}

const displayValueFor = (field: OutputField) => {
  const value = valueFor(field)
  const type = (field.type || '').toLowerCase()
  if (type === 'date' || type === 'datetime') return formatDateValue(value, field, configFor(field))
  if (type.includes('list')) return Array.isArray(value) ? value.map(stringifyDisplayValue).join(', ') : stringifyDisplayValue(value)
  return value
}

const shouldRenderAsImage = (field: OutputField) => {
  const value = valueFor(field)
  const url = urlFromValue(value)
  return inferFormat(field, configFor(field)) === 'image' || (isUrl(url) && isImageUrl(url))
}

const shouldRenderAsVideo = (field: OutputField) => {
  const value = valueFor(field)
  const url = urlFromValue(value)
  return inferFormat(field, configFor(field)) === 'video' || (isUrl(url) && isVideoUrl(url))
}

const shouldRenderAsFile = (field: OutputField) => {
  const value = valueFor(field)
  const format = inferFormat(field, configFor(field))
  const url = urlFromValue(value)
  return ['file', 'document'].includes(format) || (isUrl(url) && isPreviewableDocumentUrl(url))
}

const fallbackJson = computed(() => props.outputData || {})
</script>

<template>
  <div class="structured-output-renderer">
    <template v-if="hasStructuredOutputs">
      <div
        v-for="field in configuredOutputs"
        :key="field.name"
        class="structured-output-field"
        :class="{ compact }"
      >
        <div class="structured-output-heading">
          <span>{{ labelFor(field) }}</span>
          <a-tag size="small">{{ field.type }}</a-tag>
        </div>

        <a-empty v-if="isEmptyValue(valueFor(field))" description="暂无结果" />

        <template v-else>
          <HtmlOutput
            v-if="inferFormat(field, configFor(field)) === 'html'"
            :value="valueFor(field)"
            :type="field.type"
            :showCopyButton="configFor(field).html_show_copy_button !== false"
            :showDownloadButton="configFor(field).html_show_download_button !== false"
            :showExportImageButton="configFor(field).html_show_export_image_button !== false"
            renderInIframe
          />
          <JsonOutput
            v-else-if="inferFormat(field, configFor(field)) === 'json'"
            :value="valueFor(field)"
            :type="field.type"
          />
          <MarkdownOutput
            v-else-if="inferFormat(field, configFor(field)) === 'markdown'"
            :value="valueFor(field)"
            :type="field.type"
          />
          <CodeOutput
            v-else-if="inferFormat(field, configFor(field)) === 'code'"
            :value="valueFor(field)"
            :type="field.type"
            :autoCopy="configFor(field).auto_copy !== false"
          />
          <MermaidOutput
            v-else-if="inferFormat(field, configFor(field)) === 'mermaid'"
            :id="field.name"
            :value="valueFor(field)"
            :type="field.type"
            :theme="configFor(field).mermaid_theme || 'default'"
            :max-width="configFor(field).mermaid_max_width || 900"
            :show-copy-button="configFor(field).mermaid_show_copy_button !== false"
            :show-download-button="configFor(field).mermaid_show_download_button !== false"
          />
          <div
            v-else-if="shouldRenderAsVideo(field)"
            class="structured-output-videos"
          >
            <video
              v-for="file in videoFiles(valueFor(field), labelFor(field))"
              :key="`${file.name}-${file.url}`"
              :src="file.url"
              controls
              playsinline
              class="structured-output-video"
            />
          </div>
          <div
            v-else-if="shouldRenderAsImage(field)"
            class="structured-output-images"
          >
            <a-image
              v-for="url in imageUrls(valueFor(field))"
              :key="url"
              :src="url"
              fit="contain"
              class="structured-output-image"
            />
          </div>
          <div
            v-else-if="shouldRenderAsFile(field)"
            class="structured-output-files"
          >
            <PreviewAttachment
              v-for="file in normalizeFiles(valueFor(field), labelFor(field))"
              :key="`${file.name}-${file.url}`"
              :file="file"
            />
          </div>
          <a-link v-else-if="isUrl(urlFromValue(valueFor(field)))" :href="urlFromValue(valueFor(field))" target="_blank">
            {{ urlFromValue(valueFor(field)) }}
          </a-link>
          <TextOutput v-else :value="displayValueFor(field)" :type="field.type" />
        </template>
      </div>
    </template>

    <JsonOutput v-else :value="fallbackJson" type="object" />
  </div>
</template>

<style scoped>
.structured-output-renderer {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.structured-output-field {
  padding: 14px;
  border: 1px solid var(--app-border, #e5e6eb);
  border-radius: 8px;
  background: var(--app-surface, #fff);
}

.structured-output-field.compact {
  padding: 10px;
}

.structured-output-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
  color: var(--app-text, #1d2129);
  font-size: 13px;
  font-weight: 600;
}

.structured-output-images {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 10px;
}

.structured-output-image {
  width: 100%;
  max-height: 320px;
  border: 1px solid var(--app-border, #e5e6eb);
  border-radius: 6px;
  background: var(--app-bg-muted, #f7f8fa);
}

.structured-output-videos {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 10px;
}

.structured-output-video {
  width: 100%;
  max-height: 360px;
  border: 1px solid var(--app-border, #e5e6eb);
  border-radius: 8px;
  background: #000;
}

.structured-output-files {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
</style>
