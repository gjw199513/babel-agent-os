<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import MarkdownIt from 'markdown-it'
import '@vue-office/docx/lib/index.css'
import '@vue-office/excel/lib/index.css'
import 'github-markdown-css/github-markdown-light.css'
import { Message } from '@arco-design/web-vue'
import { useCredentialStore } from '@/stores/credential'

export type PreviewFile = {
  name: string
  type?: string
  url?: string
}

type RendererType = 'docx' | 'excel' | 'pdf' | 'pptx' | 'markdown' | 'text' | 'image' | 'video' | 'unsupported'

const props = defineProps<{
  visible: boolean
  file: PreviewFile | null
}>()

const emits = defineEmits<{
  'update:visible': [value: boolean]
}>()

const credentialStore = useCredentialStore()
const VueOfficeDocx = defineAsyncComponent(() => import('@vue-office/docx'))
const VueOfficeExcel = defineAsyncComponent(() => import('@vue-office/excel'))
const VueOfficePdf = defineAsyncComponent(() => import('@vue-office/pdf'))
const VueOfficePptx = defineAsyncComponent(() => import('@vue-office/pptx'))
const textLoading = ref(false)
const textContent = ref('')
const md = new MarkdownIt({
  html: false,
  linkify: true,
  typographer: true,
  breaks: true,
})

const fileName = computed(() => props.file?.name || '文件预览')
const fileType = computed(() => props.file?.type || '')
const fileUrl = computed(() => props.file?.url || '')
const fileExtension = computed(() => {
  const name = fileName.value.toLowerCase()
  const extension = name.split('.').pop()
  return extension && extension !== name ? extension : ''
})

const rendererRegistry: Record<RendererType, string[]> = {
  docx: ['docx'],
  excel: ['xls', 'xlsx'],
  pdf: ['pdf'],
  pptx: ['pptx'],
  markdown: ['md', 'markdown'],
  text: ['txt', 'csv', 'html', 'htm', 'xml', 'json'],
  image: ['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg'],
  video: ['mp4', 'webm', 'ogg', 'mov', 'm4v'],
  unsupported: [],
}

const rendererType = computed<RendererType>(() => {
  const extension = fileExtension.value
  const mimeType = fileType.value.toLowerCase()

  if (rendererRegistry.docx.includes(extension) || mimeType.includes('wordprocessingml')) {
    return 'docx'
  }
  if (rendererRegistry.excel.includes(extension) || mimeType.includes('spreadsheet')) {
    return 'excel'
  }
  if (rendererRegistry.pdf.includes(extension) || mimeType.includes('pdf')) {
    return 'pdf'
  }
  if (rendererRegistry.pptx.includes(extension) || mimeType.includes('presentation')) {
    return 'pptx'
  }
  if (rendererRegistry.markdown.includes(extension) || mimeType.includes('markdown')) {
    return 'markdown'
  }
  if (rendererRegistry.text.includes(extension) || mimeType.includes('text/plain')) {
    return 'text'
  }
  if (rendererRegistry.image.includes(extension) || mimeType.startsWith('image/')) {
    return 'image'
  }
  if (rendererRegistry.video.includes(extension) || mimeType.startsWith('video/')) {
    return 'video'
  }
  return 'unsupported'
})

const officeRequestOptions = computed(() => {
  const headers: Record<string, string> = {}
  const accessToken = credentialStore.credential.access_token
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`
  }
  return {
    credentials: 'include',
    headers,
  }
})

const renderedMarkdown = computed(() => md.render(textContent.value || ''))
const isTextRenderer = computed(() => ['markdown', 'text'].includes(rendererType.value))

const loadTextContent = async () => {
  if (!props.visible || !fileUrl.value || !isTextRenderer.value) {
    textContent.value = ''
    return
  }

  try {
    textLoading.value = true
    const response = await fetch(fileUrl.value, officeRequestOptions.value as RequestInit)
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }
    textContent.value = await response.text()
  } catch (error) {
    console.error('文件文本预览失败:', error)
    textContent.value = ''
    Message.error('文件预览加载失败')
  } finally {
    textLoading.value = false
  }
}

const handleClose = () => {
  emits('update:visible', false)
}

watch(
  () => [props.visible, fileUrl.value, rendererType.value],
  async () => {
    await loadTextContent()
  },
  { immediate: true },
)
</script>

<template>
  <a-modal
    :visible="props.visible"
    :width="980"
    :footer="false"
    unmount-on-close
    :title="fileName"
    @cancel="handleClose"
  >
    <div class="file-preview-shell">
      <a-empty v-if="!fileUrl" description="暂无可预览地址" />

      <template v-else-if="rendererType === 'image'">
        <div class="file-preview-image">
          <a-image :src="fileUrl" fit="contain" class="max-h-full max-w-full" />
        </div>
      </template>

      <template v-else-if="rendererType === 'video'">
        <div class="file-preview-video">
          <video :src="fileUrl" controls playsinline class="file-preview-video-player" />
        </div>
      </template>

      <template v-else-if="rendererType === 'markdown'">
        <a-spin :loading="textLoading" class="block h-full">
          <article class="markdown-body file-preview-text" v-html="renderedMarkdown"></article>
        </a-spin>
      </template>

      <template v-else-if="rendererType === 'text'">
        <a-spin :loading="textLoading" class="block h-full">
          <pre class="file-preview-plain">{{ textContent }}</pre>
        </a-spin>
      </template>

      <vue-office-docx
        v-else-if="rendererType === 'docx'"
        :src="fileUrl"
        :request-options="officeRequestOptions"
        class="file-preview-office"
      />

      <vue-office-excel
        v-else-if="rendererType === 'excel'"
        :src="fileUrl"
        :request-options="officeRequestOptions"
        class="file-preview-office"
      />

      <vue-office-pdf
        v-else-if="rendererType === 'pdf'"
        :src="fileUrl"
        :request-options="officeRequestOptions"
        class="file-preview-office"
      />

      <vue-office-pptx
        v-else-if="rendererType === 'pptx'"
        :src="fileUrl"
        :request-options="officeRequestOptions"
        class="file-preview-office"
      />

      <a-empty v-else description="当前文件类型暂不支持预览" />
    </div>
  </a-modal>
</template>

<style scoped>
.file-preview-shell {
  height: min(72vh, 760px);
  overflow: auto;
  border: 1px solid var(--app-border);
  border-radius: 8px;
  background: var(--app-surface);
}

.file-preview-office,
.file-preview-text,
.file-preview-plain,
.file-preview-image,
.file-preview-video {
  min-height: min(72vh, 760px);
}

.file-preview-text {
  padding: 24px;
}

.file-preview-plain {
  margin: 0;
  padding: 20px;
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--app-text);
  background: var(--app-surface);
  font-size: 13px;
  line-height: 1.7;
}

.file-preview-image {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: var(--app-bg-muted);
}

.file-preview-video {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: #0f172a;
}

.file-preview-video-player {
  width: 100%;
  max-height: calc(min(72vh, 760px) - 32px);
  border-radius: 8px;
  background: #000;
}
</style>
