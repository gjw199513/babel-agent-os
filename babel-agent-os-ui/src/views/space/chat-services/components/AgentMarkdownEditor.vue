<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import MarkdownIt from 'markdown-it'
import type { ChatServiceSkill } from '@/models/chat-service-skill'

type ResourceKind = 'tool' | 'workflow' | 'skill'
type ResourceOption = {
  kind: ResourceKind
  marker: string
  aliases?: string[]
  resourceId?: string
  label: string
  description: string
  icon?: string
}

const props = withDefaults(defineProps<{
  chatServiceId: string
  modelValue: string
  tools?: any[]
  workflows?: any[]
  skills?: ChatServiceSkill[]
  locked?: boolean
  disabled?: boolean
  placeholder?: string
}>(), {
  tools: () => [],
  workflows: () => [],
  skills: () => [],
  locked: false,
  disabled: false,
  placeholder: '',
})

const emits = defineEmits<{
  (event: 'update:modelValue', value: string): void
  (event: 'unlock'): void
  (event: 'lock'): void
  (event: 'reference-skill', skillId: string): void
}>()

const { t } = useI18n()
const editorMode = ref<'visual' | 'source'>('visual')
const visualEditor = ref<HTMLElement | null>(null)
const sourceEditor = ref<HTMLElement | null>(null)
const sourceSelection = ref<Range | null>(null)
const visualSelection = ref<Range | null>(null)
// 父组件异步加载文件时，contenteditable 可能已经获得焦点。记录本地输入值，
// 只跳过由本地输入触发的那一次回写，外部文件更新仍然必须同步到 HTML。
const lastVisualInputValue = ref<string | null>(null)
const lastSourceInputValue = ref<string | null>(null)
const referenceVisible = ref(false)
const markdown = new MarkdownIt({ html: false, linkify: false, breaks: true })

const resourceOptions = computed<ResourceOption[]>(() => {
  const tools = props.tools.map((item) => {
    const provider = item?.provider || {}
    const tool = item?.tool || {}
    const id = String(tool.name || tool.id || '')
    if (!id) return null
    const providerKey = String(provider.name || provider.label || provider.id || '')
    if (!providerKey) return null
    const marker = `{{tool:${item?.type || 'tool'}:${providerKey}:${id}}}`
    return {
      kind: 'tool' as const,
      marker,
      aliases: [
        `{{tool:${item?.type || 'tool'}:${provider.id || ''}:${id}}}`,
        `{{tool:${provider.id || ''}:${id}}}`,
        `{{tool:${id}}}`,
      ],
      label: String(tool.label || provider.label || id),
      description: String(tool.description || provider.description || ''),
      icon: String(provider.icon || ''),
    }
  }).filter(Boolean) as ResourceOption[]

  const workflows = props.workflows.map((item) => {
    const id = String(item?.id || '')
    const name = String(item?.tool_call_name || item?.runtime_name || item?.name || '')
    if (!id || !name) return null
    const marker = `{{workflow:wf_${name}}}`
    return {
      kind: 'workflow' as const,
      marker,
      aliases: [
        `{{workflow:wf_${name}|${id}}}`,
        `{{workflow:${name}|${id}}}`,
        `{{workflow:${id}}}`,
      ],
      label: String(item?.name || name),
      description: String(item?.description || ''),
      icon: String(item?.icon || ''),
    }
  }).filter(Boolean) as ResourceOption[]

  const skills = props.skills.map((item) => {
    if (!item?.id) return null
    const name = String(item.display_name || item.original_name || item.id)
    const marker = `{{skill:${name}}}`
    return {
      kind: 'skill' as const,
      marker,
      aliases: [`{{skill:${item.id}}}`],
      resourceId: String(item.id),
      label: name,
      description: String(item.description || ''),
    }
  }).filter(Boolean) as ResourceOption[]

  return [...tools, ...workflows, ...skills]
})

const escapeHtml = (value: string) => value
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')
  .replace(/'/g, '&#39;')

const replaceResourceTokens = (content: string) => {
  let html = content
  resourceOptions.value.forEach((option, index) => {
    const placeholder = `__AGENT_RESOURCE_${index}__`
    for (const alias of [option.marker, ...(option.aliases || [])]) {
      html = html.replaceAll(alias, placeholder)
    }
    html = html.replaceAll(placeholder, `<span class="agent-resource-token" contenteditable="false" data-agent-marker="${escapeHtml(option.marker)}" title="${escapeHtml(option.description)}">${escapeHtml(option.label)}</span>`)
  })
  return html
}

const renderedContent = computed(() => replaceResourceTokens(markdown.render(props.modelValue || '')))
const renderedSourceContent = computed(() => {
  const source = escapeHtml(props.modelValue || '').replace(/\r?\n/g, '<br>')
  return replaceResourceTokens(source)
})

const syncVisualEditor = async () => {
  await nextTick()
  if (!visualEditor.value || visualEditor.value.innerHTML === renderedContent.value) return
  // 输入时不要重建 contenteditable DOM，否则浏览器会丢失焦点和光标位置。
  // 但如果是父组件/接口加载了新的文件内容，即使当前聚焦也要同步渲染。
  if (document.activeElement === visualEditor.value && lastVisualInputValue.value === props.modelValue) return
  visualEditor.value.innerHTML = renderedContent.value
}

const syncSourceEditor = async () => {
  await nextTick()
  if (!sourceEditor.value || sourceEditor.value.innerHTML === renderedSourceContent.value) return
  if (document.activeElement === sourceEditor.value && lastSourceInputValue.value === props.modelValue) return
  sourceEditor.value.innerHTML = renderedSourceContent.value
}

const captureVisualSelection = () => {
  const selection = window.getSelection()
  if (!selection || selection.rangeCount === 0 || !visualEditor.value) return
  const range = selection.getRangeAt(0)
  if (visualEditor.value.contains(range.commonAncestorContainer)) {
    visualSelection.value = range.cloneRange()
  }
}

const captureSourceSelection = () => {
  const selection = window.getSelection()
  if (!selection || selection.rangeCount === 0 || !sourceEditor.value) return
  const range = selection.getRangeAt(0)
  if (sourceEditor.value.contains(range.commonAncestorContainer)) {
    sourceSelection.value = range.cloneRange()
  }
}

const captureEditorSelection = () => {
  if (editorMode.value === 'visual') captureVisualSelection()
  else captureSourceSelection()
}

const updateValue = (value: string) => {
  emits('update:modelValue', value)
}

const serializeInlineText = (value: string) => value.replace(/\u00a0/g, ' ').replace(/[ \t\n]+/g, ' ')

const serializeMarkdownNode = (node: Node, listDepth = 0): string => {
  if (node.nodeType === Node.TEXT_NODE) return serializeInlineText(node.textContent || '')
  if (node.nodeType !== Node.ELEMENT_NODE) return ''

  const element = node as HTMLElement
  if (element.classList.contains('agent-resource-token')) {
    return element.dataset.agentMarker || element.textContent || ''
  }
  const tag = element.tagName.toLowerCase()
  const children = () => Array.from(element.childNodes)
    .map((child) => serializeMarkdownNode(child, listDepth))
    .join('')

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
    const items = Array.from(element.children)
      .filter((child) => child.tagName.toLowerCase() === 'li')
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

const serializeSourceNode = (node: Node): string => {
  if (node.nodeType === Node.TEXT_NODE) return node.textContent || ''
  if (node.nodeType !== Node.ELEMENT_NODE) return ''

  const element = node as HTMLElement
  if (element.classList.contains('agent-resource-token')) {
    return element.dataset.agentMarker || ''
  }
  if (element.tagName.toLowerCase() === 'br') return '\n'

  const content = Array.from(element.childNodes).map(serializeSourceNode).join('')
  if (['div', 'p', 'section'].includes(element.tagName.toLowerCase())) return `${content}\n`
  return content
}

const htmlToSourceMarkdown = (html: string) => {
  const container = document.createElement('div')
  container.innerHTML = html
  return serializeSourceNode(container)
    .replace(/\u00a0/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .replace(/\n+$/, '')
}

const isResourceToken = (node: Node | null): node is HTMLElement =>
  node instanceof HTMLElement && node.classList.contains('agent-resource-token')

const lastDescendant = (node: Node): Node => {
  let current = node
  while (current.lastChild) current = current.lastChild
  return current
}

const firstDescendant = (node: Node): Node => {
  let current = node
  while (current.firstChild) current = current.firstChild
  return current
}

const previousNode = (node: Node, root: Node): Node | null => {
  if (node.previousSibling) return lastDescendant(node.previousSibling)
  if (node.parentNode && node.parentNode !== root) return previousNode(node.parentNode, root)
  return null
}

const nextNode = (node: Node, root: Node): Node | null => {
  if (node.nextSibling) return firstDescendant(node.nextSibling)
  if (node.parentNode && node.parentNode !== root) return nextNode(node.parentNode, root)
  return null
}

const previousNodeAtCaret = (container: Node, offset: number, root: Node): Node | null => {
  if (container.nodeType === Node.TEXT_NODE) {
    const text = container.textContent || ''
    // 只有当前缀全是空白时，才继续向前寻找引用令牌。
    if (offset > 0 && /\S/.test(text.slice(0, offset))) return null
    return previousNode(container, root)
  }
  const child = container.childNodes[offset - 1]
  return child ? lastDescendant(child) : previousNode(container, root)
}

const nextNodeAtCaret = (container: Node, offset: number, root: Node): Node | null => {
  if (container.nodeType === Node.TEXT_NODE) {
    const text = container.textContent || ''
    // 只有当前缀全是空白时，才继续向后寻找引用令牌。
    if (offset < text.length && /\S/.test(text.slice(offset))) return null
    return nextNode(container, root)
  }
  const child = container.childNodes[offset]
  return child ? firstDescendant(child) : nextNode(container, root)
}

const findAdjacentResourceToken = (root: HTMLElement, direction: 'before' | 'after') => {
  const selection = window.getSelection()
  if (!selection || selection.rangeCount === 0 || !selection.isCollapsed) return null
  const range = selection.getRangeAt(0)
  if (!root.contains(range.commonAncestorContainer)) return null

  let candidate = direction === 'before'
    ? previousNodeAtCaret(range.startContainer, range.startOffset, root)
    : nextNodeAtCaret(range.startContainer, range.startOffset, root)

  while (candidate) {
    if (isResourceToken(candidate)) return candidate
    if (candidate.nodeType === Node.TEXT_NODE && !/\S/.test(candidate.textContent || '')) {
      candidate = direction === 'before'
        ? previousNode(candidate, root)
        : nextNode(candidate, root)
      continue
    }
    return null
  }
  return null
}

const removeAdjacentResourceToken = (root: HTMLElement, direction: 'before' | 'after', onInput: () => void) => {
  const token = findAdjacentResourceToken(root, direction)
  if (!token || !token.parentNode) return false

  const parent = token.parentNode
  const tokenIndex = Array.from(parent.childNodes).indexOf(token)
  token.remove()

  const selection = window.getSelection()
  const range = document.createRange()
  range.setStart(parent, Math.max(0, tokenIndex))
  range.collapse(true)
  selection?.removeAllRanges()
  selection?.addRange(range)
  root.focus()
  if (root === visualEditor.value) visualSelection.value = range.cloneRange()
  else sourceSelection.value = range.cloneRange()
  onInput()
  return true
}

const handleVisualKeydown = (event: KeyboardEvent) => {
  if (props.disabled || props.locked) return
  if (event.key !== 'Backspace' && event.key !== 'Delete') return
  captureVisualSelection()
  const direction = event.key === 'Backspace' ? 'before' : 'after'
  if (visualEditor.value && removeAdjacentResourceToken(visualEditor.value, direction, handleVisualInput)) event.preventDefault()
}

const handleSourceKeydown = (event: KeyboardEvent) => {
  if (props.disabled || props.locked) return
  if (event.key !== 'Backspace' && event.key !== 'Delete') return
  captureSourceSelection()
  const direction = event.key === 'Backspace' ? 'before' : 'after'
  if (sourceEditor.value && removeAdjacentResourceToken(sourceEditor.value, direction, handleSourceInput)) event.preventDefault()
}

const handleSourceInput = (event?: Event) => {
  const source = event?.target instanceof HTMLElement ? event.target : sourceEditor.value
  if (!source) return
  const value = htmlToSourceMarkdown(source.innerHTML)
  lastSourceInputValue.value = value
  updateValue(value)
}

const handleVisualInput = () => {
  if (!visualEditor.value) return
  const value = htmlToMarkdown(visualEditor.value.innerHTML)
  lastVisualInputValue.value = value
  updateValue(value)
}

const handleVisualClick = (event: MouseEvent) => {
  // Markdown 链接在编辑器里只用于表达文本，不应把用户带离当前页面。
  const link = (event.target as HTMLElement | null)?.closest('a')
  if (link) event.preventDefault()
  captureVisualSelection()
}

const insertReference = (option: ResourceOption) => {
  referenceVisible.value = false
  if (option.kind === 'skill' && option.resourceId) emits('reference-skill', option.resourceId)

  if (editorMode.value === 'visual' && visualEditor.value) {
    visualEditor.value.focus()
    const selection = window.getSelection()
    const range = visualSelection.value?.cloneRange() || document.createRange()
    if (!visualEditor.value.contains(range.commonAncestorContainer)) {
      range.selectNodeContents(visualEditor.value)
      range.collapse(false)
    }
    selection?.removeAllRanges()
    selection?.addRange(range)

    const token = document.createElement('span')
    token.className = 'agent-resource-token'
    token.contentEditable = 'false'
    token.dataset.agentMarker = option.marker
    token.title = option.description
    token.textContent = option.label
    range.deleteContents()
    range.insertNode(token)

    const spacer = document.createTextNode(' ')
    token.after(spacer)
    const nextRange = document.createRange()
    nextRange.setStartAfter(spacer)
    nextRange.collapse(true)
    selection?.removeAllRanges()
    selection?.addRange(nextRange)
    visualSelection.value = nextRange.cloneRange()
    handleVisualInput()
    return
  }

  if (!sourceEditor.value) return
  sourceEditor.value.focus()
  const selection = window.getSelection()
  const range = sourceSelection.value?.cloneRange() || document.createRange()
  if (!sourceEditor.value.contains(range.commonAncestorContainer)) {
    range.selectNodeContents(sourceEditor.value)
    range.collapse(false)
  }
  selection?.removeAllRanges()
  selection?.addRange(range)

  const token = document.createElement('span')
  token.className = 'agent-resource-token'
  token.contentEditable = 'false'
  token.dataset.agentMarker = option.marker
  token.title = option.description
  token.textContent = option.label
  range.deleteContents()
  range.insertNode(token)

  const spacer = document.createTextNode(' ')
  token.after(spacer)
  const nextRange = document.createRange()
  nextRange.setStartAfter(spacer)
  nextRange.collapse(true)
  selection?.removeAllRanges()
  selection?.addRange(nextRange)
  sourceSelection.value = nextRange.cloneRange()
  handleSourceInput({ target: sourceEditor.value } as unknown as Event)
}

const switchMode = async (mode: 'visual' | 'source') => {
  editorMode.value = mode
  if (mode === 'visual') await syncVisualEditor()
  else await syncSourceEditor()
}

watch(() => props.modelValue, (value) => {
  if (value !== lastVisualInputValue.value) lastVisualInputValue.value = null
  if (value !== lastSourceInputValue.value) lastSourceInputValue.value = null
  if (editorMode.value === 'visual') void syncVisualEditor()
  else void syncSourceEditor()
})

watch(renderedContent, () => {
  if (editorMode.value === 'visual') void syncVisualEditor()
})

watch(renderedSourceContent, () => {
  if (editorMode.value === 'source') void syncSourceEditor()
})

watch(() => props.disabled, (disabled) => {
  if (disabled) referenceVisible.value = false
})

onMounted(() => {
  void syncVisualEditor()
  void syncSourceEditor()
})
</script>

<template>
  <div class="agent-markdown-editor">
    <div class="flex flex-wrap items-center justify-between gap-2 border-b border-gray-200 pb-2">
      <div class="flex items-center gap-1 rounded-lg bg-gray-100 p-1">
        <button
          type="button"
          class="rounded-md px-2 py-1 text-xs"
          :class="editorMode === 'visual' ? 'bg-white text-blue-700 shadow-sm' : 'text-gray-500'"
          :disabled="props.disabled"
          @click="switchMode('visual')"
        >
          {{ t('chatServiceFiles.renderedMode') }}
        </button>
        <button
          type="button"
          class="rounded-md px-2 py-1 text-xs"
          :class="editorMode === 'source' ? 'bg-white text-blue-700 shadow-sm' : 'text-gray-500'"
          :disabled="props.disabled"
          @click="switchMode('source')"
        >
          {{ t('chatServiceFiles.sourceMode') }}
        </button>
      </div>
      <a-trigger
        v-model:popup-visible="referenceVisible"
        :trigger="['click']"
        position="bl"
        :popup-translate="[0, 8]"
      >
        <a-button
          size="mini"
          type="text"
          class="!text-blue-700"
          :disabled="props.disabled || props.locked || resourceOptions.length === 0"
          @mousedown="captureEditorSelection"
        >
          <template #icon><icon-at /></template>
          {{ t('chatServiceFiles.reference') }}
        </a-button>
        <template #content>
          <div class="w-80 rounded-lg bg-white p-2 shadow-lg">
            <div class="px-2 pb-2 text-xs font-semibold text-gray-500">{{ t('chatServiceFiles.referenceTitle') }}</div>
            <button
              v-for="option in resourceOptions"
              :key="option.marker"
              type="button"
              class="flex w-full items-start gap-2 rounded-md px-2 py-2 text-left hover:bg-blue-50"
              @mousedown.prevent
              @click="insertReference(option)"
            >
              <img v-if="option.icon" :src="option.icon" alt="" class="mt-0.5 h-4 w-4 rounded" />
              <icon-code v-else-if="option.kind === 'tool'" class="mt-0.5" />
              <icon-branch v-else-if="option.kind === 'workflow'" class="mt-0.5" />
              <icon-star v-else class="mt-0.5" />
              <span class="min-w-0">
                <span class="block truncate text-xs font-medium text-gray-700">{{ option.label }}</span>
                <span v-if="option.description" class="block truncate text-[11px] text-gray-400">{{ option.description }}</span>
              </span>
            </button>
            <div v-if="resourceOptions.length === 0" class="px-2 py-3 text-xs text-gray-400">
              {{ t('chatServiceFiles.referenceEmpty') }}
            </div>
          </div>
        </template>
      </a-trigger>
    </div>

    <div
      v-if="editorMode === 'visual'"
      ref="visualEditor"
      class="agent-markdown-visual"
      :data-placeholder="props.placeholder"
      :contenteditable="!props.disabled && !props.locked"
      role="textbox"
      aria-multiline="true"
      spellcheck="false"
      @keydown="handleVisualKeydown"
      @keyup="captureVisualSelection"
      @mouseup="captureVisualSelection"
      @focus="captureVisualSelection"
      @click="handleVisualClick"
      @input="handleVisualInput"
    />
    <div
      v-else
      ref="sourceEditor"
      class="agent-markdown-source"
      :data-placeholder="props.placeholder"
      :contenteditable="!props.disabled && !props.locked"
      role="textbox"
      aria-multiline="true"
      spellcheck="false"
      @keydown="handleSourceKeydown"
      @select="captureSourceSelection"
      @keyup="captureSourceSelection"
      @click="captureSourceSelection"
      @focus="captureSourceSelection"
      @mouseup="captureSourceSelection"
      @input="handleSourceInput"
    />
  </div>
</template>

<style scoped>
.agent-markdown-editor { min-height: 0; display: flex; flex: 1; flex-direction: column; gap: 10px; }
.agent-markdown-visual, .agent-markdown-source { min-height: 0; flex: 1; overflow-x: auto; overflow-y: scroll; scrollbar-gutter: stable; border: 1px solid #e5e7eb; border-radius: 10px; background: #fff; padding: 12px; color: #374151; font-size: 13px; line-height: 1.7; outline: none; }
.agent-markdown-source { resize: none; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; white-space: pre-wrap; }
.agent-markdown-visual::-webkit-scrollbar, .agent-markdown-source::-webkit-scrollbar { width: 10px; height: 10px; }
.agent-markdown-visual::-webkit-scrollbar-track, .agent-markdown-source::-webkit-scrollbar-track { background: #f3f4f6; }
.agent-markdown-visual::-webkit-scrollbar-thumb, .agent-markdown-source::-webkit-scrollbar-thumb { border: 3px solid #f3f4f6; border-radius: 999px; background: #b8c0cc; }
.agent-markdown-visual::-webkit-scrollbar-thumb:hover, .agent-markdown-source::-webkit-scrollbar-thumb:hover { background: #8d99a8; }
.agent-markdown-visual:focus, .agent-markdown-source:focus { border-color: #a5b4fc; box-shadow: 0 0 0 2px rgb(99 102 241 / 12%); }
.agent-markdown-visual:empty::before, .agent-markdown-source:empty::before { content: attr(data-placeholder); color: #9ca3af; }
.agent-markdown-visual :deep(h1), .agent-markdown-visual :deep(h2), .agent-markdown-visual :deep(h3), .agent-markdown-visual :deep(h4), .agent-markdown-visual :deep(h5), .agent-markdown-visual :deep(h6) { margin: 1.1em 0 0.45em; color: #1f2937; font-weight: 700; line-height: 1.3; }
.agent-markdown-visual :deep(h1) { font-size: 1.65rem; }
.agent-markdown-visual :deep(h2) { font-size: 1.35rem; }
.agent-markdown-visual :deep(h3) { font-size: 1.12rem; }
.agent-markdown-visual :deep(p) { margin: 0.65em 0; }
.agent-markdown-visual :deep(ul), .agent-markdown-visual :deep(ol) { margin: 0.7em 0; padding-left: 1.65em; }
.agent-markdown-visual :deep(ul) { list-style: disc; }
.agent-markdown-visual :deep(ol) { list-style: decimal; }
.agent-markdown-visual :deep(li) { margin: 0.25em 0; }
.agent-markdown-visual :deep(blockquote) { margin: 1em 0; padding: 0.2em 0 0.2em 1em; border-left: 3px solid #a5b4fc; color: #6b7280; }
.agent-markdown-visual :deep(code) { padding: 0.12em 0.35em; border-radius: 4px; background: #f1f3f6; color: #4338ca; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.9em; }
.agent-markdown-visual :deep(pre) { overflow: auto; margin: 1em 0; padding: 12px 14px; border-radius: 8px; background: #20242c; color: #f4f7fb; font: 12px/1.65 ui-monospace, SFMono-Regular, Menlo, monospace; }
.agent-markdown-visual :deep(pre code) { padding: 0; background: transparent; color: inherit; }
.agent-markdown-visual :deep(a) { color: inherit; text-decoration: none; cursor: text; }
.agent-markdown-visual :deep(hr) { margin: 1.25em 0; border: 0; border-top: 1px solid #e5e7eb; }
.agent-markdown-visual :deep(table) { width: 100%; margin: 1em 0; border-collapse: collapse; font-size: 0.95em; }
.agent-markdown-visual :deep(th), .agent-markdown-visual :deep(td) { padding: 7px 10px; border: 1px solid #e5e7eb; text-align: left; }
.agent-markdown-visual :deep(th) { background: #f9fafb; color: #1f2937; font-weight: 600; }
:deep(.agent-resource-token) { display: inline-block; border-radius: 5px; background: #eef2ff; color: #4338ca; padding: 0 4px; font-size: 0.92em; }
</style>
