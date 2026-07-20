<script setup lang="ts">
import { computed, ref } from 'vue'
import { Message } from '@arco-design/web-vue'
import FilePreviewModal, { type PreviewFile } from '@/components/preview/FilePreviewModal.vue'
import { useCredentialStore } from '@/stores/credential'

defineOptions({ name: 'WorkflowOutputValue' })

const props = withDefaults(
  defineProps<{
    value: any
    type?: string
    compact?: boolean
  }>(),
  {
    type: '',
    compact: false,
  },
)

const previewVisible = ref(false)
const previewFile = ref<PreviewFile | null>(null)
const credentialStore = useCredentialStore()

const normalizedType = computed(() =>
  String(props.type || '')
    .trim()
    .toLowerCase(),
)

const unwrapValue = (value: any): any => {
  if (!value || typeof value !== 'object') return value
  if (
    Object.prototype.hasOwnProperty.call(value, 'content') &&
    (['literal', 'ref'].includes(String(value.type || '').toLowerCase()) ||
      (value.type && !value.file_url && !value.url && !value.download_url))
  ) {
    return unwrapValue(value.content)
  }
  if (Object.prototype.hasOwnProperty.call(value, 'value') && Object.keys(value).length <= 3) {
    return unwrapValue(value.value)
  }
  return value
}

const actualValue = computed(() => unwrapValue(props.value))
const isListType = computed(() => normalizedType.value.startsWith('list['))
const isObjectType = computed(() => ['object', 'map'].includes(normalizedType.value))
const isTextType = computed(() => ['string', 'text', 'textarea'].includes(normalizedType.value))

const fileUrlOf = (value: any) => {
  if (typeof value === 'string') {
    return value.startsWith('data:') ||
      value.startsWith('blob:') ||
      value.startsWith('/') ||
      /^https?:\/\//.test(value)
      ? value
      : ''
  }
  if (!value || typeof value !== 'object') return ''
  if (value.content_base64) {
    const mime = value.mime_type || value.type || 'application/octet-stream'
    return String(value.content_base64).startsWith('data:')
      ? String(value.content_base64)
      : `data:${mime};base64,${value.content_base64}`
  }
  return String(value.file_url || value.download_url || value.url || value.preview_url || '')
}

const fileNameOf = (value: any) => {
  if (typeof value === 'string') {
    const lastSegment = value.split(/[/?#]/).filter(Boolean).pop()
    return lastSegment || '输出文件'
  }
  if (!value || typeof value !== 'object') return '输出文件'
  return String(
    value.name ||
      value.filename ||
      value.file_name ||
      value.original_name ||
      (value.file_url || value.download_url || value.url || '')
        .split(/[/?#]/)
        .filter(Boolean)
        .pop() ||
      '输出文件',
  )
}

const fileTypeOf = (value: any) => {
  if (!value || typeof value !== 'object') return ''
  return String(value.mime_type || value.content_type || value.type || '')
}

const fileUrl = computed(() => fileUrlOf(actualValue.value))
const fileName = computed(() => fileNameOf(actualValue.value))
const fileType = computed(() => fileTypeOf(actualValue.value))
const isImage = computed(() => {
  const type = `${normalizedType.value} ${fileType.value}`.toLowerCase()
  const name = fileName.value.toLowerCase()
  return type.includes('image') || /\.(png|jpe?g|gif|webp|bmp|svg)$/.test(name)
})
const isFile = computed(() => {
  if (isListType.value) return normalizedType.value === 'list[file]'
  return !isImage.value && (normalizedType.value === 'file' || Boolean(fileUrl.value))
})
const fileItems = computed(() => {
  if (!Array.isArray(actualValue.value)) return [actualValue.value]
  return actualValue.value
})
const objectEntries = computed(() => {
  if (
    !actualValue.value ||
    typeof actualValue.value !== 'object' ||
    Array.isArray(actualValue.value)
  )
    return []
  return Object.entries(actualValue.value)
})

const displayText = (value: any = actualValue.value) => {
  if (value === undefined || value === null || value === '') return '暂无输出'
  if (typeof value === 'boolean') return value ? 'true' : 'false'
  if (typeof value === 'string' || typeof value === 'number') return String(value)
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

const openPreview = (value: any) => {
  const url = fileUrlOf(value)
  if (!url) {
    Message.info('当前文件没有可预览地址')
    return
  }
  previewFile.value = {
    name: fileNameOf(value),
    type: fileTypeOf(value),
    url,
  }
  previewVisible.value = true
}

const downloadValue = async (value: any) => {
  const url = fileUrlOf(value)
  if (!url) {
    Message.info('当前文件没有可下载内容')
    return
  }

  try {
    if (url.startsWith('data:')) {
      const response = await fetch(url)
      const blobUrl = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = blobUrl
      link.download = fileNameOf(value)
      link.click()
      URL.revokeObjectURL(blobUrl)
      return
    }

    const headers: Record<string, string> = {}
    const accessToken = credentialStore.credential.access_token
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`
    const response = await fetch(url, { credentials: 'include', headers })
    if (response.ok) {
      const blobUrl = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = blobUrl
      link.download = fileNameOf(value)
      link.click()
      URL.revokeObjectURL(blobUrl)
      return
    }

    const link = document.createElement('a')
    link.href = url
    link.download = fileNameOf(value)
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
    link.click()
  } catch (error) {
    console.error('输出文件下载失败:', error)
    const link = document.createElement('a')
    link.href = url
    link.download = fileNameOf(value)
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
    link.click()
  }
}
</script>

<template>
  <template v-if="isFile && (isListType || fileItems.length > 1)">
    <div class="workflow-output-file-list">
      <div v-for="(item, index) in fileItems" :key="index" class="workflow-output-file-card">
        <div class="workflow-output-file-meta">
          <icon-file class="workflow-output-file-icon" />
          <span :title="fileNameOf(item)">{{ fileNameOf(item) }}</span>
        </div>
        <div class="workflow-output-file-actions">
          <a-button size="mini" type="text" :disabled="!fileUrlOf(item)" @click="openPreview(item)">
            <template #icon><icon-eye /></template>
            预览
          </a-button>
          <a-button
            size="mini"
            type="text"
            :disabled="!fileUrlOf(item)"
            @click="downloadValue(item)"
          >
            <template #icon><icon-download /></template>
            下载
          </a-button>
        </div>
      </div>
    </div>
  </template>

  <template v-else-if="isFile">
    <div class="workflow-output-file-card">
      <div class="workflow-output-file-meta">
        <a-image
          v-if="isImage && fileUrl"
          :src="fileUrl"
          class="workflow-output-image-thumb"
          fit="cover"
        />
        <icon-file v-else class="workflow-output-file-icon" />
        <span :title="fileName">{{ fileName }}</span>
      </div>
      <div class="workflow-output-file-actions">
        <a-button size="mini" type="text" :disabled="!fileUrl" @click="openPreview(actualValue)">
          <template #icon><icon-eye /></template>
          预览
        </a-button>
        <a-button size="mini" type="text" :disabled="!fileUrl" @click="downloadValue(actualValue)">
          <template #icon><icon-download /></template>
          下载
        </a-button>
      </div>
    </div>
  </template>

  <template v-else-if="isImage && fileUrl">
    <div class="workflow-output-image-wrap">
      <a-image :src="fileUrl" fit="contain" class="workflow-output-image" />
    </div>
  </template>

  <template v-else-if="Array.isArray(actualValue)">
    <div class="workflow-output-list">
      <div v-for="(item, index) in actualValue" :key="index" class="workflow-output-list-item">
        <span class="workflow-output-list-index">{{ index + 1 }}</span>
        <WorkflowOutputValue
          :value="item"
          :type="isListType ? normalizedType.slice(5, -1) : ''"
          :compact="compact"
        />
      </div>
      <div v-if="actualValue.length === 0" class="workflow-output-empty">空列表</div>
    </div>
  </template>

  <template v-else-if="isObjectType || (actualValue && typeof actualValue === 'object')">
    <div class="workflow-output-object">
      <div v-for="[key, value] in objectEntries" :key="key" class="workflow-output-object-row">
        <div class="workflow-output-object-key">{{ key }}</div>
        <WorkflowOutputValue :value="value" :compact="compact" />
      </div>
      <div v-if="objectEntries.length === 0" class="workflow-output-empty">空对象</div>
    </div>
  </template>

  <textarea
    v-else-if="isTextType"
    class="workflow-output-textarea"
    :value="displayText()"
    readonly
    :rows="compact ? 2 : 4"
  />

  <div v-else class="workflow-output-scalar">{{ displayText() }}</div>

  <FilePreviewModal v-model:visible="previewVisible" :file="previewFile" />
</template>

<style scoped>
.workflow-output-textarea {
  box-sizing: border-box;
  width: 100%;
  min-height: 42px;
  padding: 9px 11px;
  resize: vertical;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 8px;
  outline: 0;
  background: var(--app-surface, #fff);
  color: var(--app-text, #1f2937);
  font: inherit;
  line-height: 1.6;
}

.workflow-output-scalar {
  padding: 9px 11px;
  border-radius: 8px;
  background: var(--app-surface, #fff);
  color: var(--app-text, #1f2937);
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

.workflow-output-image-wrap {
  display: flex;
  justify-content: center;
  min-height: 120px;
  padding: 10px;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 10px;
  background: var(--app-bg-muted, #f8fafc);
}

.workflow-output-image {
  max-width: 100%;
  max-height: 320px;
}

.workflow-output-file-list,
.workflow-output-list,
.workflow-output-object {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.workflow-output-file-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
  padding: 9px 10px;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 9px;
  background: var(--app-surface, #fff);
}

.workflow-output-file-meta,
.workflow-output-file-actions {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: 7px;
}

.workflow-output-file-meta > span {
  min-width: 0;
  overflow: hidden;
  color: var(--app-text, #1f2937);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.workflow-output-file-icon {
  flex: 0 0 auto;
  color: rgb(var(--primary-6, 22 93 255));
}

.workflow-output-image-thumb {
  width: 34px;
  height: 34px;
  overflow: hidden;
  border-radius: 6px;
}

.workflow-output-file-actions {
  flex: 0 0 auto;
}

.workflow-output-list-item,
.workflow-output-object-row {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: start;
  gap: 8px;
  min-width: 0;
  padding: 7px 8px;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 8px;
  background: var(--app-surface, #fff);
}

.workflow-output-list-index {
  min-width: 20px;
  padding: 2px 5px;
  border-radius: 5px;
  background: rgb(var(--primary-1, 232 243 255));
  color: rgb(var(--primary-6, 22 93 255));
  font-size: 11px;
  text-align: center;
}

.workflow-output-object-key {
  min-width: 90px;
  padding-top: 8px;
  color: var(--app-text-muted, #6b7280);
  font-size: 12px;
  font-weight: 600;
  word-break: break-word;
}

.workflow-output-empty {
  padding: 12px;
  color: var(--app-text-muted, #9ca3af);
  text-align: center;
}

@media (max-width: 460px) {
  .workflow-output-file-card {
    align-items: flex-start;
    flex-direction: column;
  }

  .workflow-output-file-actions {
    align-self: flex-end;
  }
}
</style>
