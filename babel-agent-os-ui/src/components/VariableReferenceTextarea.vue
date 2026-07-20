<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

interface ReferenceOption {
  label?: string
  value?: string
  title?: string
  isGroup?: boolean
  options?: ReferenceOption[]
}

interface ReferenceVariable {
  label: string
  value: string
  groupLabel: string
}

const props = withDefaults(
  defineProps<{
    modelValue: string
    referenceOptions?: ReferenceOption[]
    placeholder?: string
    minRows?: number
  }>(),
  {
    referenceOptions: () => [],
    placeholder: '输入内容，键入 {{ 开始引用变量',
    minRows: 5,
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const editorRef = ref<HTMLDivElement>()
const isFocused = ref(false)
const isSuggestionVisible = ref(false)
const suggestionIndex = ref(0)
const suggestionQuery = ref('')
const referenceStart = ref(-1)
const caretPosition = ref(0)
const lastEmittedValue = ref(props.modelValue)
const editorMinHeight = computed(() => `${Math.max(3, props.minRows) * 28 + 24}px`)

const flattenReferenceOptions = (groups: ReferenceOption[]): ReferenceVariable[] => {
  return groups.flatMap((group) => {
    const variables = group.options || []
    const groupLabel = String(group.label || group.title || '可引用变量')
    return variables
      .filter((variable) => variable.value || variable.label)
      .map((variable) => ({
        label: String(variable.label || variable.value),
        value: String(variable.value || variable.label),
        groupLabel,
      }))
  })
}

const referenceVariables = computed(() => flattenReferenceOptions(props.referenceOptions))
const knownVariableNames = computed(
  () => new Set(referenceVariables.value.map((variable) => variable.label)),
)

const suggestions = computed(() => {
  const query = suggestionQuery.value.trim().toLowerCase()
  return referenceVariables.value.filter((variable) => {
    return !query || variable.label.toLowerCase().includes(query)
  })
})

const escapeHtml = (value: string) => {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;')
}

const buildEditorMarkup = (text: string) => {
  const tokenPattern = /\{\{[^{}]*\}\}/g
  let markup = ''
  let cursor = 0
  let match: RegExpExecArray | null

  while ((match = tokenPattern.exec(text))) {
    if (match.index > cursor) markup += escapeHtml(text.slice(cursor, match.index))
    const tokenText = match[0]
    const variableName = tokenText.slice(2, -2).trim()
    const tokenClass = knownVariableNames.value.has(variableName)
      ? 'variable-reference-editor__token'
      : 'variable-reference-editor__token is-unknown'
    markup += `<span class="${tokenClass}">${escapeHtml(tokenText)}</span>`
    cursor = match.index + tokenText.length
  }

  if (cursor < text.length) markup += escapeHtml(text.slice(cursor))
  return markup
}

const getEditorValue = () => editorRef.value?.textContent || ''

const getSelectionOffset = () => {
  const editor = editorRef.value
  const selection = window.getSelection()
  if (!editor || !selection || !selection.rangeCount || !selection.focusNode) {
    return editor?.textContent?.length || 0
  }
  if (!editor.contains(selection.focusNode)) return editor.textContent?.length || 0

  const range = document.createRange()
  range.selectNodeContents(editor)
  range.setEnd(selection.focusNode, selection.focusOffset)
  return range.toString().length
}

const setCaretOffset = (offset: number) => {
  const editor = editorRef.value
  if (!editor) return

  const selection = window.getSelection()
  if (!selection) return

  const range = document.createRange()
  const walker = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT)
  let remaining = Math.max(0, offset)
  let node = walker.nextNode() as Text | null

  while (node) {
    if (remaining <= node.data.length) {
      range.setStart(node, remaining)
      range.collapse(true)
      selection.removeAllRanges()
      selection.addRange(range)
      return
    }
    remaining -= node.data.length
    node = walker.nextNode() as Text | null
  }

  range.selectNodeContents(editor)
  range.collapse(false)
  selection.removeAllRanges()
  selection.addRange(range)
}

const renderEditorContent = (value: string, restoreCaretAt?: number) => {
  const editor = editorRef.value
  if (!editor) return
  editor.innerHTML = buildEditorMarkup(value)
  if (restoreCaretAt === undefined) return
  nextTick(() => setCaretOffset(Math.min(restoreCaretAt, value.length)))
}

const updateSuggestionState = () => {
  const position = getSelectionOffset()
  const value = getEditorValue()
  const beforeCaret = value.slice(0, position)
  const match = beforeCaret.match(/\{\{\s*([^{}]*)$/)
  caretPosition.value = position

  if (!match || !referenceVariables.value.length) {
    isSuggestionVisible.value = false
    referenceStart.value = -1
    return
  }

  referenceStart.value = position - match[0].length
  suggestionQuery.value = match[1]
  suggestionIndex.value = 0
  isSuggestionVisible.value = true
}

const handleInput = () => {
  const value = getEditorValue()
  lastEmittedValue.value = value
  emit('update:modelValue', value)
  updateSuggestionState()
}

const handleSelect = (variable: ReferenceVariable) => {
  const editor = editorRef.value
  if (!editor || referenceStart.value < 0) return

  const value = getEditorValue()
  const replacement = `{{ ${variable.label} }}`
  const nextValue =
    value.slice(0, referenceStart.value) + replacement + value.slice(caretPosition.value)
  const nextCaretPosition = referenceStart.value + replacement.length

  renderEditorContent(nextValue)
  lastEmittedValue.value = nextValue
  emit('update:modelValue', nextValue)
  isSuggestionVisible.value = false
  nextTick(() => {
    editor.focus()
    setCaretOffset(nextCaretPosition)
  })
}

const handleKeydown = (event: KeyboardEvent) => {
  if (!isSuggestionVisible.value || !suggestions.value.length) {
    if (event.key === 'Escape') isSuggestionVisible.value = false
    return
  }

  if (event.key === 'ArrowDown') {
    event.preventDefault()
    suggestionIndex.value = (suggestionIndex.value + 1) % suggestions.value.length
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    suggestionIndex.value =
      (suggestionIndex.value - 1 + suggestions.value.length) % suggestions.value.length
  } else if (event.key === 'Enter' || event.key === 'Tab') {
    event.preventDefault()
    handleSelect(suggestions.value[suggestionIndex.value])
  } else if (event.key === 'Escape') {
    event.preventDefault()
    isSuggestionVisible.value = false
  }
}

const handleKeyup = (event: KeyboardEvent) => {
  if (!['ArrowUp', 'ArrowDown', 'Enter', 'Tab', 'Escape'].includes(event.key)) {
    updateSuggestionState()
  }
}

const handleBlur = () => {
  isFocused.value = false
  window.setTimeout(() => {
    isSuggestionVisible.value = false
  }, 120)
}

const handleFocus = () => {
  isFocused.value = true
  updateSuggestionState()
}

const handleDocumentPointerdown = (event: PointerEvent) => {
  const target = event.target as Node
  if (!target || editorRef.value?.contains(target)) return
  isSuggestionVisible.value = false
}

const handleExternalValueChange = (value: string) => {
  if (value === lastEmittedValue.value) return
  const caret = isFocused.value ? getSelectionOffset() : undefined
  lastEmittedValue.value = value
  renderEditorContent(value, caret)
}

onMounted(() => {
  renderEditorContent(props.modelValue)
  document.addEventListener('pointerdown', handleDocumentPointerdown)
})

watch(
  () => props.modelValue,
  (value) => handleExternalValueChange(value),
)

watch(
  () => props.referenceOptions,
  () => {
    if (!isFocused.value) renderEditorContent(getEditorValue())
  },
  { deep: true },
)

onBeforeUnmount(() => document.removeEventListener('pointerdown', handleDocumentPointerdown))
</script>

<template>
  <div
    class="variable-reference-editor"
    :class="{ 'is-focused': isFocused }"
    :style="{ '--reference-editor-min-height': editorMinHeight }"
  >
    <div class="variable-reference-editor__surface">
      <div
        ref="editorRef"
        class="variable-reference-editor__input"
        contenteditable="true"
        role="textbox"
        aria-multiline="true"
        :data-placeholder="props.placeholder"
        spellcheck="false"
        @input="handleInput"
        @keydown="handleKeydown"
        @keyup="handleKeyup"
        @focus="handleFocus"
        @blur="handleBlur"
        @click="updateSuggestionState"
        @mouseup="updateSuggestionState"
      />
      <div v-if="isSuggestionVisible" class="variable-reference-editor__suggestions">
        <div class="variable-reference-editor__suggestions-heading">
          <span>引用变量</span>
          <span class="variable-reference-editor__suggestions-query">
            {{ suggestionQuery ? `筛选“${suggestionQuery}”` : '当前节点可用变量' }}
          </span>
        </div>
        <button
          v-for="(variable, index) in suggestions"
          :key="variable.value"
          type="button"
          class="variable-reference-editor__suggestion"
          :class="{ 'is-active': suggestionIndex === index }"
          @mousedown.prevent
          @click="handleSelect(variable)"
        >
          <span class="variable-reference-editor__suggestion-braces">&#123;&#123;</span>
          <span class="variable-reference-editor__suggestion-name">{{ variable.label }}</span>
          <span class="variable-reference-editor__suggestion-group">{{ variable.groupLabel }}</span>
        </button>
        <div v-if="!suggestions.length" class="variable-reference-editor__empty">
          没有匹配的可引用变量
        </div>
      </div>
    </div>
    <div class="variable-reference-editor__hint">
      <span class="variable-reference-editor__hint-mark">&#123;&#123;</span>
      <span>引用变量</span>
      <span v-if="isFocused" class="variable-reference-editor__hint-copy"
        >可直接编辑双括号内容 · ↑↓ 切换 · Enter 确认</span
      >
      <span v-else class="variable-reference-editor__hint-copy"
        >输入 &#123;&#123; 开始筛选 · ↑↓ 切换 · Enter 确认</span
      >
    </div>
  </div>
</template>

<style scoped>
:global(.variable-reference-form-item),
:global(.variable-reference-form-item .arco-form-item-wrapper-col),
:global(.variable-reference-form-item .arco-form-item-control-wrapper),
:global(.variable-reference-form-item .arco-form-item-control),
:global(.variable-reference-form-item .arco-form-item-content-wrapper),
:global(.variable-reference-form-item .arco-form-item-content),
:global(.variable-reference-form-item .arco-form-item-control-children) {
  width: 100%;
  min-width: 0;
}

.variable-reference-editor {
  --reference-accent: #3155ff;
  --reference-accent-soft: #edf1ff;
  position: relative;
  width: 100%;
  min-width: 0;
  overflow: visible;
}

.variable-reference-editor__surface {
  position: relative;
  overflow: visible;
  border: 1px solid #cdd4ff;
  border-radius: 12px;
  background: #fff;
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease;
}

.variable-reference-editor.is-focused .variable-reference-editor__surface {
  border-color: var(--reference-accent);
  box-shadow: 0 0 0 3px rgb(49 85 255 / 10%);
}

.variable-reference-editor__input {
  box-sizing: border-box;
  display: block;
  width: 100%;
  min-height: var(--reference-editor-min-height, 164px);
  padding: 14px 14px 10px;
  overflow: auto;
  resize: vertical;
  outline: 0;
  border: 0;
  color: #1d2129;
  caret-color: #1d2129;
  font: inherit;
  font-size: 14px;
  line-height: 1.75;
  letter-spacing: 0;
  white-space: pre-wrap;
  overflow-wrap: break-word;
  word-break: break-word;
}

.variable-reference-editor__input:empty::before {
  color: #9aa3b2;
  content: attr(data-placeholder);
  pointer-events: none;
}

:deep(.variable-reference-editor__token) {
  border-radius: 4px;
  background: var(--reference-accent-soft);
  color: var(--reference-accent);
  font-weight: 600;
}

:deep(.variable-reference-editor__token.is-unknown) {
  background: #fff7ed;
  color: #d97706;
}

.variable-reference-editor__hint {
  display: flex;
  align-items: center;
  gap: 5px;
  min-height: 18px;
  margin: 8px 2px 0;
  color: #8b95a7;
  font-size: 11px;
  pointer-events: none;
}

.variable-reference-editor__hint-mark,
.variable-reference-editor__suggestion-braces {
  color: var(--reference-accent);
  font-weight: 700;
}

.variable-reference-editor__hint-copy {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.variable-reference-editor__suggestions {
  position: absolute;
  right: 10px;
  bottom: calc(100% + 8px);
  left: 10px;
  z-index: 10;
  max-height: 240px;
  overflow: auto;
  padding: 6px;
  border: 1px solid #dbe1ff;
  border-radius: 12px;
  background: rgb(255 255 255 / 98%);
  box-shadow: 0 14px 32px rgb(25 36 78 / 16%);
}

.variable-reference-editor__suggestions-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 5px 8px 7px;
  color: #536079;
  font-size: 11px;
  font-weight: 700;
}

.variable-reference-editor__suggestions-query {
  color: #9aa3b2;
  font-weight: 400;
}

.variable-reference-editor__suggestion {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  width: 100%;
  gap: 7px;
  padding: 8px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #1d2129;
  text-align: left;
  cursor: pointer;
}

.variable-reference-editor__suggestion:hover,
.variable-reference-editor__suggestion.is-active {
  background: #f2f4ff;
}

.variable-reference-editor__suggestion-name {
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.variable-reference-editor__suggestion-group {
  overflow: hidden;
  max-width: 120px;
  color: #9aa3b2;
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.variable-reference-editor__empty {
  padding: 12px 8px;
  color: #9aa3b2;
  font-size: 12px;
  text-align: center;
}
</style>
