<script setup lang="ts">
import { useUpdateDraftChatServiceConfig } from '@/hooks/use-chat-service'
import { useOptimizePrompt } from '@/hooks/use-ai'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Message } from '@arco-design/web-vue'
import MarkdownIt from 'markdown-it'
import { getPromptVersions } from '@/services/prompt'
import { usePrompts } from '@/hooks/use-prompt'
import type { PromptReference, PromptVersion } from '@/models/prompt'
import { LocalCacheNamespace, localCache } from '@/utils/local-cache'

// 1.定义自定义组件所需数据
const props = defineProps({
  chat_service_id: { type: String, required: true },
  preset_prompt: { type: String, default: '', required: true },
  prompt_reference: { type: Object, default: () => ({ enabled: false, prompt_id: '', version_id: '' }) },
  tools: { type: Array, default: () => [] },
  workflows: { type: Array, default: () => [] },
})
const emits = defineEmits(['update:preset_prompt', 'update:prompt_reference'])
const optimizeTriggerVisible = ref(false)
const referenceModalVisible = ref(false)
const editorMode = ref<'visual' | 'source'>('visual')
const visualEditor = ref<HTMLElement | null>(null)
const sourceEditor = ref<any>(null)
const resourcePickerVisible = ref(false)
const savedPromptSelection = ref<{ range?: Range; start?: number; end?: number } | null>(null)
const origin_prompt = ref('')
const selectedPromptId = ref('')
const selectedPromptVersions = ref<PromptVersion[]>([])
const undoStack = ref<PromptHistoryState[]>([])
const redoStack = ref<PromptHistoryState[]>([])
const { t } = useI18n()
const { handleUpdateDraftChatServiceConfig } = useUpdateDraftChatServiceConfig()
const { loading, optimize_prompt, handleOptimizePrompt } = useOptimizePrompt()
const { prompts, loadPrompts } = usePrompts()

type PromptHistoryState = {
  preset_prompt: string
  prompt_reference: PromptReference
}

type PromptHistoryCache = {
  undoStack: PromptHistoryState[]
  redoStack: PromptHistoryState[]
}

const HISTORY_LIMIT = 80
const historyCacheKey = computed(() => `chat-service:${props.chat_service_id}:preset-prompt-history`)
const markdownRenderer = new MarkdownIt({
  html: false,
  linkify: true,
  typographer: true,
  breaks: true,
})

type PromptResourceOption = {
  kind: 'tool' | 'workflow'
  marker: string
  aliases: string[]
  displayName: string
  label: string
  description: string
  icon: string
  group: string
}

const promptResourceOptions = computed<PromptResourceOption[]>(() => {
  const tools = (props.tools as any[]).map((item) => {
    const provider = item?.provider || {}
    const tool = item?.tool || {}
    const displayName = String(tool.name || tool.id || '')
    if (!displayName) return null
    const marker = `{{tool:${item.type || 'tool'}:${provider.id || ''}:${displayName}}}`
    return {
      kind: 'tool' as const,
      marker,
      aliases: [
        marker,
        `{{tool:${provider.id || ''}:${displayName}}}`,
        `{{tool:${displayName}}}`,
      ],
      displayName,
      label: String(tool.label || provider.label || displayName),
      description: String(tool.description || provider.description || ''),
      icon: String(provider.icon || ''),
      group: '工具',
    }
  }).filter(Boolean) as PromptResourceOption[]

  const workflows = (props.workflows as any[]).map((workflow) => {
    const toolCallName = String(
      workflow?.tool_call_name || workflow?.toolCallName || workflow?.runtime_name || workflow?.name || '',
    )
    if (!workflow?.id || !toolCallName) return null
    const marker = `{{workflow:wf_${toolCallName}|${workflow.id}}}`
    return {
      kind: 'workflow' as const,
      marker,
      aliases: [
        marker,
        `{{workflow:${toolCallName}|${workflow.id}}}`,
        `{{workflow:${workflow.id}}}`,
      ],
      displayName: `wf_${toolCallName}`,
      label: String(workflow.name || toolCallName),
      description: String(workflow.description || ''),
      icon: String(workflow.icon || ''),
      group: '工作流',
    }
  }).filter(Boolean) as PromptResourceOption[]

  return [...tools, ...workflows]
})

const getPromptResourceTitle = (option: PromptResourceOption) => option.label || option.displayName
const hasPromptResourceInternalName = (option: PromptResourceOption) =>
  getPromptResourceTitle(option) !== option.displayName

const escapeHtml = (value: string) => value
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')
  .replace(/'/g, '&#39;')

const escapeRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

const buildPromptResourceToken = (option: PromptResourceOption) => {
  const secondaryName = hasPromptResourceInternalName(option)
    ? ` <small>（${escapeHtml(option.displayName)}）</small>`
    : ''
  return `<span class="prompt-resource-token" contenteditable="false" data-prompt-reference="${escapeHtml(option.marker)}" title="${escapeHtml(option.description)}">${escapeHtml(getPromptResourceTitle(option))}${secondaryName}</span>`
}

const replacePromptResourceReferences = (content: string) => {
  let html = content
  for (const [index, option] of promptResourceOptions.value.entries()) {
    const tokenPlaceholder = `__PROMPT_RESOURCE_TOKEN_${index}__`
    for (const alias of option.aliases) {
      html = html.replaceAll(alias, tokenPlaceholder)
    }
    if (option.kind === 'workflow') {
      const workflowId = option.marker.split('|').pop()?.replace(/}}$/, '') || ''
      if (workflowId) {
        const workflowReferencePattern = new RegExp(
          `\\{\\{workflow:[^{}|]+\\|${escapeRegExp(workflowId)}\\}\\}`,
          'g',
        )
        html = html.replace(workflowReferencePattern, tokenPlaceholder)
      }
    }
    html = html.replaceAll(tokenPlaceholder, buildPromptResourceToken(option))
  }
  return html
}

const renderedPresetPrompt = computed(() =>
  replacePromptResourceReferences(markdownRenderer.render(props.preset_prompt || '')),
)

const renderedSourcePrompt = computed(() =>
  replacePromptResourceReferences(escapeHtml(props.preset_prompt || '').replace(/\r?\n/g, '<br>')),
)

const availablePrompts = computed(() =>
  prompts.value.filter((prompt) => prompt.status !== 'archived' && prompt.default_version_id),
)

const selectedPrompt = computed(() =>
  availablePrompts.value.find((prompt) => prompt.id === selectedPromptId.value),
)

const selectedDefaultVersion = computed(() =>
  selectedPromptVersions.value.find((version) => version.is_default),
)

const currentReferenceName = computed(() => {
  if (!props.prompt_reference?.enabled) return ''
  return props.prompt_reference?.prompt_name || selectedPrompt.value?.name || t('prompt.selectedPrompt')
})

const currentHistoryState = (): PromptHistoryState => ({
  preset_prompt: props.preset_prompt,
  prompt_reference: { ...(props.prompt_reference || { enabled: false, prompt_id: '', version_id: '' }) } as PromptReference,
})

const isSameHistoryState = (a?: PromptHistoryState, b?: PromptHistoryState) => {
  if (!a || !b) return false
  return (
    a.preset_prompt === b.preset_prompt &&
    JSON.stringify(a.prompt_reference || {}) === JSON.stringify(b.prompt_reference || {})
  )
}

const persistPromptHistory = async () => {
  await localCache.set<PromptHistoryCache>(
    LocalCacheNamespace.uiState,
    historyCacheKey.value,
    {
      undoStack: undoStack.value,
      redoStack: redoStack.value,
    },
    {
      scope: `chat-service:${props.chat_service_id}`,
      schemaVersion: 1,
    },
  )
}

const restorePromptHistory = async () => {
  const cache = await localCache.get<PromptHistoryCache>(LocalCacheNamespace.uiState, historyCacheKey.value)
  undoStack.value = cache?.undoStack || []
  redoStack.value = cache?.redoStack || []
}

const pushPromptHistoryState = (state = currentHistoryState()) => {
  if (isSameHistoryState(undoStack.value[undoStack.value.length - 1], state)) return
  undoStack.value = [...undoStack.value, state].slice(-HISTORY_LIMIT)
  redoStack.value = []
  void persistPromptHistory()
}

const applyPromptHistoryState = async (state: PromptHistoryState) => {
  emits('update:preset_prompt', state.preset_prompt)
  emits('update:prompt_reference', state.prompt_reference)
  selectedPromptId.value = String(state.prompt_reference?.prompt_id || '')
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    preset_prompt: state.preset_prompt,
    prompt_reference: state.prompt_reference,
  })
}

const handleUndoPresetPrompt = async () => {
  const previous = undoStack.value[undoStack.value.length - 1]
  if (!previous) return

  const current = currentHistoryState()
  undoStack.value = undoStack.value.slice(0, -1)
  if (!isSameHistoryState(previous, current)) {
    redoStack.value = [...redoStack.value, current].slice(-HISTORY_LIMIT)
  }
  await applyPromptHistoryState(previous)
  await persistPromptHistory()
}

const handleRedoPresetPrompt = async () => {
  const next = redoStack.value[redoStack.value.length - 1]
  if (!next) return

  const current = currentHistoryState()
  redoStack.value = redoStack.value.slice(0, -1)
  if (!isSameHistoryState(next, current)) {
    undoStack.value = [...undoStack.value, current].slice(-HISTORY_LIMIT)
  }
  await applyPromptHistoryState(next)
  await persistPromptHistory()
}

const handlePresetPromptKeydown = async (event: KeyboardEvent) => {
  const isModifierPressed = event.metaKey || event.ctrlKey
  if (!isModifierPressed) return

  const key = event.key.toLowerCase()
  if (key === 'z' && event.shiftKey) {
    event.preventDefault()
    await handleRedoPresetPrompt()
    return
  }
  if (key === 'z') {
    event.preventDefault()
    await handleUndoPresetPrompt()
    return
  }
  if (key === 'y') {
    event.preventDefault()
    await handleRedoPresetPrompt()
  }
}

const openResourcePicker = () => {
  if (promptResourceOptions.value.length === 0) return
  capturePromptSelection()
  resourcePickerVisible.value = true
}

const getCharacterBeforePromptCaret = () => {
  const source = getSourceEditorElement()
  if (source instanceof HTMLTextAreaElement && document.activeElement === source) {
    return source.value.slice(0, source.selectionStart || 0).slice(-1)
  }

  const selection = window.getSelection()
  if (!selection || selection.rangeCount === 0) return ''
  const range = selection.getRangeAt(0)
  const editor = source instanceof HTMLElement && source.isContentEditable
    ? source
    : visualEditor.value
  if (!editor?.contains(range.commonAncestorContainer) || !range.collapsed) return ''
  if (range.startContainer.nodeType === Node.TEXT_NODE) {
    return (range.startContainer.textContent || '').slice(Math.max(0, range.startOffset - 1), range.startOffset)
  }
  const previousNode = range.startContainer.childNodes[range.startOffset - 1]
  return previousNode?.textContent?.slice(-1) || ''
}

const handlePromptEditorKeydown = async (event: KeyboardEvent) => {
  const key = event.key.toLowerCase()
  const isModifierPressed = event.metaKey || event.ctrlKey

  // @ 是资源引用入口；在普通文本中不抢占邮箱等 @ 字符。
  if (event.key === '@' && !isModifierPressed && !event.altKey) {
    const previousCharacter = getCharacterBeforePromptCaret()
    if (!previousCharacter || /\s/.test(previousCharacter)) {
      event.preventDefault()
      openResourcePicker()
      return
    }
  }

  // Cmd/Ctrl+K 与常见编辑器的“插入引用”习惯一致。
  if (isModifierPressed && !event.altKey && key === 'k') {
    event.preventDefault()
    openResourcePicker()
    return
  }

  await handlePresetPromptKeydown(event)
}

const handlePresetPromptInput = (value: string) => {
  if (value === props.preset_prompt) return
  pushPromptHistoryState()
  emits('update:preset_prompt', value)
}

const serializeInlineText = (value: string) => value.replace(/\u00a0/g, ' ').replace(/[ \t\n]+/g, ' ')

const serializeMarkdownNode = (node: Node, listDepth = 0): string => {
  if (node.nodeType === Node.TEXT_NODE) return serializeInlineText(node.textContent || '')
  if (node.nodeType !== Node.ELEMENT_NODE) return ''

  const element = node as HTMLElement
  if (element.classList.contains('prompt-resource-token')) {
    return element.dataset.promptReference || element.textContent || ''
  }
  const tag = element.tagName.toLowerCase()
  const children = () => Array.from(element.childNodes).map((child) => serializeMarkdownNode(child, listDepth)).join('')

  if (tag === 'br') return '\n'
  if (tag === 'pre') return `\n\`\`\`\n${element.textContent || ''}\n\`\`\`\n\n`
  if (tag === 'code') return `\`${element.textContent || ''}\``
  if (tag === 'strong' || tag === 'b') return `**${children().trim()}**`
  if (tag === 'em' || tag === 'i') return `*${children().trim()}*`
  if (tag === 'del' || tag === 's') return `~~${children().trim()}~~`
  if (tag === 'a') {
    const href = element.getAttribute('href') || ''
    return href ? `[${children().trim()}](${href})` : children()
  }
  if (/^h[1-6]$/.test(tag)) {
    const level = Number(tag.slice(1))
    return `${'#'.repeat(level)} ${children().trim()}\n\n`
  }
  if (tag === 'blockquote') {
    const content = children().trim().split('\n').map((line) => `> ${line}`).join('\n')
    return `${content}\n\n`
  }
  if (tag === 'ul' || tag === 'ol') {
    const ordered = tag === 'ol'
    const items = Array.from(element.children).filter((child) => child.tagName.toLowerCase() === 'li')
    return items.map((item, index) => {
      const prefix = `${'  '.repeat(listDepth)}${ordered ? `${index + 1}.` : '-'} `
      const content = serializeMarkdownNode(item, listDepth + 1).trim()
      return `${prefix}${content.replace(/\n/g, `\n${'  '.repeat(listDepth + 1)}`)}`
    }).join('\n') + '\n\n'
  }
  if (tag === 'li') return children()
  if (tag === 'hr') return '\n---\n\n'
  if (tag === 'p' || tag === 'div' || tag === 'section') return `${children().trim()}\n\n`
  return children()
}

const htmlToMarkdown = (html: string) => {
  const container = document.createElement('div')
  container.innerHTML = html
  return serializeMarkdownNode(container)
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}

const syncVisualEditor = async () => {
  await nextTick()
  if (!visualEditor.value) return
  if (visualEditor.value.innerHTML !== renderedPresetPrompt.value) {
    visualEditor.value.innerHTML = renderedPresetPrompt.value
  }
}

const syncSourceEditor = async () => {
  await nextTick()
  const source = getSourceEditorElement()
  if (!(source instanceof HTMLElement) || !source.isContentEditable) return
  if (source.innerHTML !== renderedSourcePrompt.value) {
    source.innerHTML = renderedSourcePrompt.value
  }
}

const handleVisualPromptInput = () => {
  if (!visualEditor.value) return
  handlePresetPromptInput(htmlToMarkdown(visualEditor.value.innerHTML))
}

const handleSourcePromptInput = () => {
  const source = getSourceEditorElement()
  if (!(source instanceof HTMLElement) || !source.isContentEditable) return
  handlePresetPromptInput(htmlToMarkdown(source.innerHTML))
}

const getSourceEditorElement = (): HTMLTextAreaElement | HTMLElement | null => {
  const component = sourceEditor.value
  if (!component) return null
  if (component instanceof HTMLTextAreaElement) return component
  if (component instanceof HTMLElement) return component
  return component.$el?.querySelector?.('textarea') || null
}

const capturePromptSelection = () => {
  const source = getSourceEditorElement()
  if (source instanceof HTMLTextAreaElement && document.activeElement === source) {
    savedPromptSelection.value = {
      start: source.selectionStart || 0,
      end: source.selectionEnd || source.selectionStart || 0,
    }
    return
  }

  const selection = window.getSelection()
  if (!selection || selection.rangeCount === 0) return
  const range = selection.getRangeAt(0)
  if (source instanceof HTMLElement && source.isContentEditable && document.activeElement === source) {
    if (source.contains(range.commonAncestorContainer)) {
      savedPromptSelection.value = { range: range.cloneRange() }
    }
    return
  }
  if (visualEditor.value?.contains(range.commonAncestorContainer)) {
    savedPromptSelection.value = { range: range.cloneRange() }
  }
}

const insertPromptResource = async (option: PromptResourceOption) => {
  resourcePickerVisible.value = false
  if (editorMode.value === 'source') {
    const source = getSourceEditorElement()
    if (!source) return
    if (source instanceof HTMLTextAreaElement) {
      const start = savedPromptSelection.value?.start ?? source.selectionStart ?? source.value.length
      const end = savedPromptSelection.value?.end ?? source.selectionEnd ?? start
      const nextValue = `${source.value.slice(0, start)}${option.marker} ${source.value.slice(end)}`
      handlePresetPromptInput(nextValue)
      await nextTick()
      source.focus()
      const caret = start + option.marker.length + 1
      source.setSelectionRange(caret, caret)
      return
    }
    if (source instanceof HTMLElement && source.isContentEditable) {
      source.focus()
      const selection = window.getSelection()
      const range = savedPromptSelection.value?.range?.cloneRange() || document.createRange()
      if (!savedPromptSelection.value?.range) {
        range.selectNodeContents(source)
        range.collapse(false)
      }
      selection?.removeAllRanges()
      selection?.addRange(range)
      const token = document.createElement('span')
      token.className = 'prompt-resource-token'
      token.contentEditable = 'false'
      token.dataset.promptReference = option.marker
      token.title = option.description
      token.innerHTML = `${escapeHtml(getPromptResourceTitle(option))}${hasPromptResourceInternalName(option) ? ` <small>（${escapeHtml(option.displayName)}）</small>` : ''}`
      range.deleteContents()
      range.insertNode(token)
      const spacer = document.createTextNode(' ')
      token.after(spacer)
      const nextRange = document.createRange()
      nextRange.setStartAfter(spacer)
      nextRange.collapse(true)
      selection?.removeAllRanges()
      selection?.addRange(nextRange)
      savedPromptSelection.value = { range: nextRange.cloneRange() }
      handleSourcePromptInput()
    }
    return
  }

  if (!visualEditor.value) return
  visualEditor.value.focus()
  const selection = window.getSelection()
  const range = savedPromptSelection.value?.range?.cloneRange() || document.createRange()
  if (!savedPromptSelection.value?.range) {
    range.selectNodeContents(visualEditor.value)
    range.collapse(false)
  }
  selection?.removeAllRanges()
  selection?.addRange(range)

  const token = document.createElement('span')
  token.className = 'prompt-resource-token'
  token.contentEditable = 'false'
  token.dataset.promptReference = option.marker
  token.title = option.description
  token.innerHTML = `${escapeHtml(getPromptResourceTitle(option))}${hasPromptResourceInternalName(option) ? ` <small>（${escapeHtml(option.displayName)}）</small>` : ''}`
  range.deleteContents()
  range.insertNode(token)
  const spacer = document.createTextNode(' ')
  token.after(spacer)
  const nextRange = document.createRange()
  nextRange.setStartAfter(spacer)
  nextRange.collapse(true)
  selection?.removeAllRanges()
  selection?.addRange(nextRange)
  savedPromptSelection.value = { range: nextRange.cloneRange() }
  handleVisualPromptInput()
}

const handleVisualPromptBlur = async () => {
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    preset_prompt: props.preset_prompt,
  })
}

const handleVisualEditorClick = (event: MouseEvent) => {
  const link = (event.target as HTMLElement | null)?.closest('a')
  if (link && !event.metaKey && !event.ctrlKey) event.preventDefault()
}

const switchEditorMode = async (mode: 'visual' | 'source') => {
  editorMode.value = mode
  if (mode === 'visual') await syncVisualEditor()
  else await syncSourceEditor()
}

watch(
  () => props.preset_prompt,
  async () => {
    if (editorMode.value === 'visual' && document.activeElement !== visualEditor.value) {
      await syncVisualEditor()
    } else if (editorMode.value === 'source' && document.activeElement !== sourceEditor.value) {
      await syncSourceEditor()
    }
  },
)

const loadSelectedPromptVersions = async () => {
  selectedPromptVersions.value = []
  if (!selectedPromptId.value) return
  const versionResp = await getPromptVersions(selectedPromptId.value)
  selectedPromptVersions.value = versionResp.data
}

const openPromptReferenceModal = async () => {
  if (prompts.value.length === 0) {
    await loadPrompts({ status: 'published' })
  }
  selectedPromptId.value = String(props.prompt_reference?.prompt_id || selectedPromptId.value || availablePrompts.value[0]?.id || '')
  await loadSelectedPromptVersions()
  referenceModalVisible.value = true
}

const handleSelectPrompt = async (promptId: string) => {
  selectedPromptId.value = promptId
  await loadSelectedPromptVersions()
}

const handleUsePromptReference = async () => {
  if (!selectedPromptId.value) {
    Message.warning(t('prompt.selectPromptWarning'))
    return
  }
  const defaultVersion = selectedDefaultVersion.value
  if (!defaultVersion) {
    Message.warning(t('prompt.defaultVersionRequired'))
    return
  }
  pushPromptHistoryState()
  const promptReference = {
    enabled: true,
    prompt_id: selectedPromptId.value,
    version_id: defaultVersion.id,
    prompt_name: selectedPrompt.value?.name || '',
    version_number: defaultVersion.version_number,
  }
  emits('update:prompt_reference', promptReference)
  emits('update:preset_prompt', defaultVersion.content)
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    prompt_reference: promptReference,
    preset_prompt: defaultVersion.content,
  })
  referenceModalVisible.value = false
  Message.success(t('prompt.referenceApplied'))
}

// 2.定义替换预设prompt处理器
const handleReplacePresetPrompt = () => {
  // 2.1 检测优化prompt是否为空
  if (optimize_prompt.value.trim() === '') {
    Message.warning(t('prompt.emptyOptimizedPrompt'))
    return
  }

  pushPromptHistoryState()

  // 2.2 触发时间替换preset_prompt
  emits('update:preset_prompt', optimize_prompt.value)

  // 2.3 触发更新草稿配置函数
  handleUpdateDraftChatServiceConfig(props.chat_service_id, { preset_prompt: optimize_prompt.value })

  // 2.4 隐藏触发器
  optimizeTriggerVisible.value = false
}

// 3.提交优化prompt处理器
const handleSubmit = async () => {
  // 3.1 检测原始prompt是否为空
  if (origin_prompt.value.trim() === '') {
    Message.warning(t('prompt.emptyOriginPrompt'))
    return
  }

  // 3.2 发起请求获取数据
  await handleOptimizePrompt(origin_prompt.value)
}

onMounted(async () => {
  document.addEventListener('selectionchange', capturePromptSelection)
  selectedPromptId.value = String(props.prompt_reference?.prompt_id || '')
  await loadPrompts({ status: 'published' })
  if (selectedPromptId.value) {
    await loadSelectedPromptVersions()
  }
  await restorePromptHistory()
  await syncVisualEditor()
})

onBeforeUnmount(() => {
  document.removeEventListener('selectionchange', capturePromptSelection)
})
</script>

<template>
  <div class="flex flex-col h-[calc(100vh-173px)]">
    <!-- 提示标题 -->
    <div class="prompt-preset-toolbar px-4">
      <div class="prompt-preset-toolbar__top">
        <div class="prompt-preset-toolbar__heading">
          <div class="app-text prompt-preset-toolbar__title">{{ t('prompt.personaTitle') }}</div>
        </div>
        <div class="prompt-preset-toolbar__actions prompt-preset-toolbar__actions--markdown">
        <div class="prompt-toolbar-cluster prompt-toolbar-cluster--mode">
          <div class="prompt-editor-mode" role="tablist" :aria-label="t('prompt.editorModeAriaLabel')">
            <button
              type="button"
              role="tab"
              :aria-selected="editorMode === 'visual'"
              class="prompt-editor-mode__button"
              :class="{ 'is-active': editorMode === 'visual' }"
              @click="switchEditorMode('visual')"
            >
              <icon-edit :size="14" />
              <span>{{ t('prompt.visualMode') }}</span>
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="editorMode === 'source'"
              class="prompt-editor-mode__button"
              :class="{ 'is-active': editorMode === 'source' }"
              @click="switchEditorMode('source')"
            >
              <icon-code :size="14" />
              <span>{{ t('prompt.sourceMode') }}</span>
            </button>
          </div>
        </div>
        <div class="prompt-toolbar-cluster prompt-toolbar-cluster--edit">
          <a-tooltip :content="t('prompt.undoShortcut')">
            <a-button
              type="text"
              size="mini"
              shape="circle"
              class="prompt-icon-button"
              :disabled="undoStack.length === 0"
              @click="handleUndoPresetPrompt"
            >
              <template #icon><icon-undo /></template>
            </a-button>
          </a-tooltip>
          <a-tooltip :content="t('prompt.redoShortcut')">
            <a-button
              type="text"
              size="mini"
              shape="circle"
              class="prompt-icon-button"
              :disabled="redoStack.length === 0"
              @click="handleRedoPresetPrompt"
            >
              <template #icon><icon-redo /></template>
            </a-button>
          </a-tooltip>
        </div>
        </div>
      </div>
      <div class="prompt-preset-toolbar__bottom">
        <div class="prompt-preset-toolbar__actions prompt-preset-toolbar__actions--content">
        <div class="prompt-toolbar-cluster prompt-toolbar-cluster--resources">
          <a-trigger
            v-model:popup-visible="resourcePickerVisible"
            :trigger="['click']"
            position="bl"
            :popup-translate="[0, 8]"
          >
            <a-tooltip :content="t('prompt.resourceReferenceShortcut')">
              <a-button
                type="text"
                size="mini"
                class="prompt-resource-button"
                :disabled="promptResourceOptions.length === 0"
                @mousedown="capturePromptSelection"
              >
                <template #icon><icon-at /></template>
                {{ t('prompt.resourceReference') }}
              </a-button>
            </a-tooltip>
            <template #content>
              <div class="prompt-resource-picker">
                <div class="prompt-resource-picker__heading">{{ t('prompt.resourcePickerTitle') }}</div>
                <div v-if="promptResourceOptions.length" class="prompt-resource-picker__list">
                  <button
                    v-for="option in promptResourceOptions"
                    :key="option.marker"
                    type="button"
                    class="prompt-resource-option"
                    @mousedown.prevent
                    @click="insertPromptResource(option)"
                  >
                    <span class="prompt-resource-option__icon">
                      <img v-if="option.icon" :src="option.icon" alt="" />
                      <icon-code v-else-if="option.kind === 'tool'" />
                      <icon-branch v-else />
                    </span>
                    <span class="prompt-resource-option__body">
                      <span class="prompt-resource-option__name">
                        {{ getPromptResourceTitle(option) }}
                        <small v-if="hasPromptResourceInternalName(option)">（{{ option.displayName }}）</small>
                      </span>
                      <span v-if="option.description" class="prompt-resource-option__description">
                        {{ option.description }}
                      </span>
                    </span>
                  </button>
                </div>
                <div v-else class="prompt-resource-picker__empty">{{ t('prompt.resourcePickerEmpty') }}</div>
              </div>
            </template>
          </a-trigger>
        </div>
        <div class="prompt-toolbar-cluster prompt-toolbar-cluster--assist">
          <a-button
            type="text"
            size="mini"
            class="prompt-reference-button"
            @click="openPromptReferenceModal"
          >
            <template #icon><icon-link /></template>
            {{ t('prompt.referenceAsset') }}
          </a-button>
          <a-trigger
            v-model:popup-visible="optimizeTriggerVisible"
            :trigger="['click']"
            position="bl"
            :popup-translate="[0, 8]"
          >
            <a-tooltip :content="t('prompt.optimize')">
              <a-button type="text" size="mini" shape="circle" class="prompt-icon-button">
                <template #icon><icon-sync /></template>
              </a-button>
            </a-tooltip>
          <template #content>
            <a-card class="rounded-lg w-[422px]">
              <div class="flex flex-col">
                <!-- 优化prompt -->
                <div v-if="optimize_prompt" class="mb-4 flex flex-col">
                  <div
                    class="max-h-[321px] overflow-scroll scrollbar-w-none mb-2 text-gray-700 whitespace-pre-line"
                  >
                    {{ optimize_prompt }}
                  </div>
                  <a-space v-if="!loading">
                    <a-button
                      size="small"
                      type="primary"
                      class="rounded-lg"
                      @click="handleReplacePresetPrompt"
                    >
                      {{ t('prompt.replace') }}
                    </a-button>
                    <a-button size="small" class="rounded-lg" @click="optimizeTriggerVisible = false">
                      {{ t('prompt.exit') }}
                    </a-button>
                  </a-space>
                </div>
                <!-- 底部输入框 -->
                <div class="">
                  <div
                    class="app-chat-composer h-[50px] flex items-center gap-2 px-4 flex-1 rounded-full"
                  >
                    <a-input
                      v-model="origin_prompt"
                      class="flex-1 app-chat-composer-input"
                      :placeholder="t('prompt.optimizePlaceholder')"
                      @press-enter="handleSubmit"
                    />
                    <a-button :loading="loading" type="text" shape="circle" @click="handleSubmit">
                      <template #icon>
                        <icon-send :size="16" class="!text-blue-700" />
                      </template>
                    </a-button>
                  </div>
                </div>
              </div>
            </a-card>
          </template>
        </a-trigger>
      </div>
    </div>
    </div>
    </div>
    <button
      v-if="props.prompt_reference?.enabled"
      type="button"
      class="prompt-reference-status mx-4 mt-2 mb-3"
      @click="openPromptReferenceModal"
    >
      <icon-link :size="14" />
      <span class="prompt-reference-status__label">{{ t('prompt.currentReference') }}</span>
      <span class="prompt-reference-status__name">{{ currentReferenceName }}</span>
    </button>
    <div v-else class="mb-3"></div>
    <!-- 输入框容器：默认所见即所得，仍可切换到 Markdown 源码模式 -->
    <div class="prompt-editor-shell flex-1">
      <div
        v-if="editorMode === 'visual'"
        ref="visualEditor"
        class="prompt-visual-editor"
        contenteditable="true"
        role="textbox"
        aria-multiline="true"
        :data-placeholder="t('prompt.presetPlaceholder')"
        :aria-label="t('prompt.personaTitle')"
        spellcheck="false"
        @keydown="handlePromptEditorKeydown"
        @keyup="capturePromptSelection"
        @mouseup="capturePromptSelection"
        @input="handleVisualPromptInput"
        @blur="handleVisualPromptBlur"
        @click="handleVisualEditorClick"
      />
      <div
        v-else
        ref="sourceEditor"
        class="prompt-markdown-source-editor"
        contenteditable="true"
        role="textbox"
        aria-multiline="true"
        :data-placeholder="t('prompt.presetPlaceholder')"
        :aria-label="t('prompt.sourceMode')"
        spellcheck="false"
        @keydown="handlePromptEditorKeydown"
        @keyup="capturePromptSelection"
        @mouseup="capturePromptSelection"
        @input="handleSourcePromptInput"
        @blur="handleVisualPromptBlur"
      />
    </div>

    <a-modal
      v-model:visible="referenceModalVisible"
      :title="t('prompt.referenceAsset')"
      :width="860"
      :footer="false"
      modal-class="rounded-xl"
    >
      <div class="prompt-reference-picker">
        <aside class="prompt-reference-picker__list">
          <button
            v-for="prompt in availablePrompts"
            :key="prompt.id"
            type="button"
            class="prompt-reference-card"
            :class="{ 'is-active': prompt.id === selectedPromptId }"
            @click="handleSelectPrompt(prompt.id)"
          >
            <span class="prompt-reference-card__name">{{ prompt.name }}</span>
            <span class="prompt-reference-card__desc">
              {{ prompt.description || t('promptManager.noDescription') }}
            </span>
            <span class="prompt-reference-card__meta">
              {{ t('promptManager.versionCount', { count: prompt.version_count }) }}
            </span>
          </button>
          <a-empty
            v-if="availablePrompts.length === 0"
            :description="t('prompt.noPromptAssets')"
            class="py-10"
          />
        </aside>
        <section class="prompt-reference-picker__preview">
          <div class="mb-3 flex items-start justify-between gap-3">
            <div class="min-w-0">
              <div class="truncate text-base font-semibold text-gray-900">
                {{ selectedPrompt?.name || t('prompt.selectPromptAsset') }}
              </div>
              <div v-if="selectedDefaultVersion" class="mt-1 text-xs text-gray-500">
                {{ t('prompt.defaultVersion') }} v{{ selectedDefaultVersion.version_number }}
              </div>
            </div>
            <a-tag v-if="selectedDefaultVersion" color="green" size="small">
              {{ t('promptManager.defaultVersion') }}
            </a-tag>
          </div>
          <div v-if="selectedDefaultVersion" class="prompt-reference-preview-content">
            {{ selectedDefaultVersion.content }}
          </div>
          <a-empty
            v-else
            :description="t('prompt.defaultVersionRequired')"
            class="h-[360px] justify-center"
          />
        </section>
      </div>
      <div class="mt-5 flex justify-end gap-3">
        <a-button class="rounded-lg" @click="referenceModalVisible = false">
          {{ t('common.cancel') }}
        </a-button>
        <a-button
          type="primary"
          class="rounded-lg"
          :disabled="!selectedDefaultVersion"
          @click="handleUsePromptReference"
        >
          {{ t('prompt.applyReference') }}
        </a-button>
      </div>
    </a-modal>
  </div>
</template>

<style scoped>
.prompt-preset-toolbar {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 8px;
  min-width: 0;
  padding-top: 9px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--app-border, #e5e7eb);
}

.prompt-preset-toolbar__top,
.prompt-preset-toolbar__bottom {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 12px;
}

.prompt-preset-toolbar__top {
  justify-content: space-between;
}

.prompt-preset-toolbar__bottom {
  width: 100%;
  padding-top: 7px;
  border-top: 1px solid color-mix(in srgb, var(--app-border, #e5e7eb) 72%, transparent);
}

.prompt-preset-toolbar__heading {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
}

.prompt-preset-toolbar__title {
  min-width: 0;
  padding: 0;
  white-space: nowrap;
  font-weight: 700;
  line-height: 1.35;
}

.prompt-preset-toolbar__actions {
  display: flex;
  min-width: 0;
  align-items: center;
  justify-content: flex-start;
  flex-wrap: wrap;
  gap: 8px;
}

.prompt-preset-toolbar__actions--markdown {
  flex: 0 0 auto;
}

.prompt-preset-toolbar__actions--content {
  width: 100%;
}

.prompt-toolbar-cluster {
  display: inline-flex;
  min-height: 34px;
  align-items: center;
  gap: 4px;
  padding: 0;
}

.prompt-toolbar-cluster--edit {
  padding-left: 8px;
  border-left: 1px solid var(--app-border, #e5e7eb);
}

.prompt-toolbar-cluster--resources {
  padding: 2px 7px;
  border: 1px solid rgba(var(--primary-5), 0.34);
  border-radius: 9px;
  background: rgba(var(--primary-1), 0.34);
}

.prompt-toolbar-cluster--assist {
  margin-left: auto;
}

.prompt-editor-mode {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 9px;
  background: var(--app-surface-muted, #f6f7f9);
}

.prompt-editor-mode__button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 26px;
  padding: 0 9px;
  border: 0;
  border-radius: 6px;
  appearance: none;
  background: transparent;
  color: var(--app-text-secondary, #6b7280);
  cursor: pointer;
  font: inherit;
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
  transition: background-color 0.16s ease, color 0.16s ease, box-shadow 0.16s ease;
}

.prompt-editor-mode__button:hover {
  color: var(--app-text, #111827);
}

.prompt-editor-mode__button.is-active {
  background: var(--app-surface, #fff);
  box-shadow: 0 2px 7px rgba(36, 44, 61, 0.1);
  color: rgb(var(--primary-6));
}

.prompt-resource-button {
  flex: 0 0 auto;
  height: 30px;
  padding: 0 8px;
  border-radius: 8px;
  color: var(--app-text, #111827);
  font-size: 12px;
  font-weight: 600;
}

.prompt-resource-button:hover {
  background: var(--app-surface-muted, #f3f4f6);
}

.prompt-reference-status {
  display: inline-flex;
  width: calc(100% - 32px);
  align-items: center;
  gap: 5px;
  padding: 6px 9px;
  border: 0;
  border-radius: 8px;
  appearance: none;
  background: rgba(var(--primary-1), 0.5);
  color: var(--app-text-secondary, #6b7280);
  cursor: pointer;
  font: inherit;
  font-size: 12px;
  line-height: 1.4;
  text-align: left;
  transition:
    background-color 0.16s ease,
    color 0.16s ease;
}

.prompt-reference-status:hover {
  background: rgba(var(--primary-1), 0.82);
  color: var(--app-text, #111827);
}

.prompt-reference-status__label {
  flex: 0 0 auto;
}

.prompt-reference-status__name {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  color: rgb(var(--primary-6));
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-icon-button {
  flex: 0 0 auto;
  width: 30px;
  height: 30px;
  padding: 0;
  color: var(--app-text-secondary, #6b7280);
}

.prompt-icon-button:hover {
  background: var(--app-surface-muted, #f3f4f6);
  color: var(--app-text, #111827);
}

.prompt-reference-button {
  flex: 0 0 auto;
  height: 30px;
  padding: 0 9px;
  border-radius: 8px;
  color: var(--app-text, #111827);
  font-weight: 500;
}

.prompt-reference-button:hover {
  background: var(--app-surface-muted, #f3f4f6);
}

@media (max-width: 980px) {
  .prompt-preset-toolbar__top {
    align-items: flex-start;
    flex-direction: column;
  }

  .prompt-preset-toolbar__actions--markdown {
    width: 100%;
  }

  .prompt-preset-toolbar__actions {
    justify-content: flex-start;
  }

  .prompt-toolbar-cluster--assist {
    margin-left: 0;
  }
}

.preset-prompt-textarea {
  textarea {
    scrollbar-width: none;
  }
}

.prompt-editor-shell {
  min-height: 0;
  overflow: hidden;
}

.prompt-visual-editor {
  height: 100%;
  min-height: 320px;
  overflow: auto;
  padding: 7px 16px 24px;
  outline: none;
  color: var(--app-text, #111827);
  font-size: 15px;
  line-height: 1.75;
  caret-color: rgb(var(--primary-6));
  word-break: break-word;
}

.prompt-visual-editor:empty::before {
  color: var(--app-text-tertiary, #9ca3af);
  content: attr(data-placeholder);
  pointer-events: none;
}

.prompt-markdown-source-editor {
  height: 100%;
  min-height: 320px;
  overflow: auto;
  padding: 7px 16px 24px;
  outline: none;
  color: var(--app-text, #111827);
  font: 14px/1.75 ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  caret-color: rgb(var(--primary-6));
  white-space: pre-wrap;
  word-break: break-word;
}

.prompt-markdown-source-editor:empty::before {
  color: var(--app-text-tertiary, #9ca3af);
  content: attr(data-placeholder);
  pointer-events: none;
}

.prompt-visual-editor :deep(h1),
.prompt-visual-editor :deep(h2),
.prompt-visual-editor :deep(h3),
.prompt-visual-editor :deep(h4),
.prompt-visual-editor :deep(h5),
.prompt-visual-editor :deep(h6) {
  margin: 1.1em 0 0.45em;
  color: var(--app-text, #111827);
  font-weight: 700;
  line-height: 1.3;
}

.prompt-visual-editor :deep(h1) { font-size: 1.65rem; }
.prompt-visual-editor :deep(h2) { font-size: 1.35rem; }
.prompt-visual-editor :deep(h3) { font-size: 1.12rem; }

.prompt-visual-editor :deep(p) {
  margin: 0.65em 0;
}

.prompt-visual-editor :deep(ul),
.prompt-visual-editor :deep(ol) {
  margin: 0.7em 0;
  padding-left: 1.65em;
}

.prompt-visual-editor :deep(li) {
  margin: 0.25em 0;
}

.prompt-visual-editor :deep(blockquote) {
  margin: 1em 0;
  padding: 0.2em 0 0.2em 1em;
  border-left: 3px solid rgb(var(--primary-4));
  color: var(--app-text-secondary, #6b7280);
}

.prompt-visual-editor :deep(code) {
  padding: 0.12em 0.35em;
  border-radius: 4px;
  background: var(--app-surface-muted, #f1f3f6);
  color: rgb(var(--primary-7));
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.9em;
}

.prompt-visual-editor :deep(pre) {
  overflow: auto;
  margin: 1em 0;
  padding: 12px 14px;
  border-radius: 8px;
  background: #20242c;
  color: #f4f7fb;
  font: 12px/1.65 ui-monospace, SFMono-Regular, Menlo, monospace;
}

.prompt-visual-editor :deep(pre code) {
  padding: 0;
  background: transparent;
  color: inherit;
}

.prompt-visual-editor :deep(a) {
  color: rgb(var(--primary-6));
  text-decoration: underline;
  text-underline-offset: 2px;
}

.prompt-visual-editor :deep(.prompt-resource-token),
.prompt-markdown-source-editor :deep(.prompt-resource-token) {
  display: inline-flex;
  align-items: baseline;
  gap: 3px;
  margin: 0 2px;
  padding: 1px 7px 2px;
  border: 1px solid rgba(var(--primary-5), 0.34);
  border-radius: 6px;
  background: rgba(var(--primary-1), 0.72);
  color: rgb(var(--primary-7));
  cursor: default;
  font-size: 0.92em;
  font-weight: 650;
  vertical-align: baseline;
}

.prompt-visual-editor :deep(.prompt-resource-token small),
.prompt-markdown-source-editor :deep(.prompt-resource-token small) {
  color: var(--app-text-secondary, #6b7280);
  font-size: 0.86em;
  font-weight: 500;
}

.prompt-resource-picker {
  width: 340px;
  max-width: min(340px, calc(100vw - 32px));
  padding: 10px;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 12px;
  background: var(--app-surface, #fff);
  box-shadow: 0 14px 35px rgba(26, 34, 50, 0.15);
}

.prompt-resource-picker__heading {
  padding: 3px 6px 9px;
  color: var(--app-text, #111827);
  font-size: 12px;
  font-weight: 700;
}

.prompt-resource-picker__list {
  display: grid;
  max-height: 280px;
  gap: 3px;
  overflow: auto;
}

.prompt-resource-option {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  width: 100%;
  padding: 8px;
  border: 0;
  border-radius: 8px;
  appearance: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  text-align: left;
  transition: background-color 0.14s ease;
}

.prompt-resource-option:hover {
  background: var(--app-surface-muted, #f5f7fa);
}

.prompt-resource-option__icon {
  display: inline-flex;
  width: 24px;
  height: 24px;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  border-radius: 6px;
  background: rgba(var(--primary-1), 0.65);
  color: rgb(var(--primary-6));
}

.prompt-resource-option__icon img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.prompt-resource-option__body {
  display: grid;
  min-width: 0;
  gap: 2px;
}

.prompt-resource-option__name {
  overflow: hidden;
  color: var(--app-text, #111827);
  font-size: 12px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-resource-option__name small {
  color: var(--app-text-secondary, #6b7280);
  font-size: 11px;
  font-weight: 500;
}

.prompt-resource-option__description {
  overflow: hidden;
  color: var(--app-text-secondary, #6b7280);
  font-size: 11px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-resource-picker__empty {
  padding: 18px 6px 12px;
  color: var(--app-text-secondary, #6b7280);
  font-size: 12px;
  text-align: center;
}

.prompt-reference-picker {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  min-height: 440px;
  overflow: hidden;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 10px;
  background: var(--app-surface, #fff);
}

.prompt-reference-picker__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  overflow: auto;
  border-right: 1px solid var(--app-border, #e5e7eb);
  background: var(--app-surface-muted, #f8fafc);
}

.prompt-reference-card {
  display: flex;
  flex-direction: column;
  gap: 5px;
  width: 100%;
  padding: 12px;
  border: 1px solid transparent;
  border-radius: 8px;
  appearance: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  text-align: left;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    box-shadow 0.16s ease;
}

.prompt-reference-card:hover,
.prompt-reference-card.is-active {
  border-color: rgb(var(--primary-5));
  background: var(--app-surface, #fff);
  box-shadow: 0 6px 16px rgba(46, 75, 180, 0.08);
}

.prompt-reference-card__name {
  overflow: hidden;
  color: var(--app-text, #111827);
  font-size: 14px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-reference-card__desc,
.prompt-reference-card__meta {
  overflow: hidden;
  color: var(--app-text-secondary, #6b7280);
  font-size: 12px;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-reference-picker__preview {
  min-width: 0;
  padding: 18px;
  background: var(--app-surface, #fff);
}

.prompt-reference-preview-content {
  height: 364px;
  overflow: auto;
  padding: 14px;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 8px;
  background: var(--app-surface-muted, #f8fafc);
  color: var(--app-text, #111827);
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
}
</style>
