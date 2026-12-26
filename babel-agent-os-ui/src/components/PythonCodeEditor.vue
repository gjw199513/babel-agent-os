<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands'
import { python, pythonLanguage } from '@codemirror/lang-python'
import {
  bracketMatching,
  defaultHighlightStyle,
  foldGutter,
  foldKeymap,
  indentOnInput,
  indentUnit,
  syntaxHighlighting,
} from '@codemirror/language'
import { lintGutter, linter } from '@codemirror/lint'
import type { Diagnostic } from '@codemirror/lint'
import { EditorState } from '@codemirror/state'
import {
  drawSelection,
  EditorView,
  highlightActiveLine,
  highlightActiveLineGutter,
  highlightSpecialChars,
  keymap,
  lineNumbers,
  rectangularSelection,
  scrollPastEnd,
  ViewUpdate,
} from '@codemirror/view'
import { getStoredThemeId } from '@/stores/preference'
import { getCodeMirrorTheme } from '@/theme/adapters'

const props = withDefaults(
  defineProps<{
    visible: boolean
    code: string
  }>(),
  { code: '' },
)

const emit = defineEmits<{
  'update:visible': [visible: boolean]
  'update:code': [code: string]
}>()

const editorHost = ref<HTMLElement | null>(null)
const draftCode = ref('')
const diagnostics = ref<Diagnostic[]>([])
let editorView: EditorView | null = null
let previousBodyOverflow = ''

const collectPythonDiagnostics = (state: EditorState): Diagnostic[] => {
  const results: Diagnostic[] = []
  const tree = pythonLanguage.parser.parse(state.doc.toString())

  tree.iterate({
    enter: (node) => {
      if (!node.type.isError) return
      results.push({
        from: node.from,
        to: Math.max(node.to, node.from + 1),
        severity: 'error',
        message: 'Python 语法错误，请检查这一行的缩进或符号。',
      })
    },
  })

  return results
}

const runPythonDiagnostics = (view: EditorView) => {
  diagnostics.value = collectPythonDiagnostics(view.state)
  return diagnostics.value
}

const applyCode = () => {
  emit('update:code', draftCode.value)
  emit('update:visible', false)
}

const closeEditor = () => emit('update:visible', false)

const createEditor = () => {
  if (!editorHost.value) return
  editorView?.destroy()
  draftCode.value = String(props.code || '')

  const initialState = EditorState.create({
    doc: draftCode.value,
    extensions: [
      lineNumbers(),
      highlightActiveLineGutter(),
      highlightActiveLine(),
      highlightSpecialChars(),
      history(),
      drawSelection(),
      rectangularSelection(),
      bracketMatching(),
      foldGutter(),
      indentOnInput(),
      indentUnit.of('    '),
      python(),
      syntaxHighlighting(defaultHighlightStyle, { fallback: true }),
      getCodeMirrorTheme(getStoredThemeId()),
      scrollPastEnd(),
      linter(runPythonDiagnostics, { delay: 180 }),
      lintGutter(),
      keymap.of([
        ...defaultKeymap,
        ...historyKeymap,
        ...foldKeymap,
        indentWithTab,
        {
          key: 'Mod-s',
          run: () => {
            applyCode()
            return true
          },
        },
      ]),
      EditorView.lineWrapping,
      EditorView.updateListener.of((update: ViewUpdate) => {
        if (!update.docChanged) return
        draftCode.value = update.state.doc.toString()
        diagnostics.value = collectPythonDiagnostics(update.state)
      }),
      EditorView.theme({
        '&': { height: '100%' },
        '.cm-scroller': { overflow: 'auto' },
      }),
    ],
  })

  diagnostics.value = collectPythonDiagnostics(initialState)
  editorView = new EditorView({ state: initialState, parent: editorHost.value })
}

watch(
  () => props.code,
  (nextCode) => {
    if (!editorView || nextCode === draftCode.value) return
    draftCode.value = String(nextCode || '')
    editorView.dispatch({
      changes: { from: 0, to: editorView.state.doc.length, insert: draftCode.value },
    })
  },
)

onMounted(async () => {
  previousBodyOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  await nextTick()
  createEditor()
})

onBeforeUnmount(() => {
  document.body.style.overflow = previousBodyOverflow
  editorView?.destroy()
  editorView = null
})
</script>

<template>
  <div class="python-code-editor-backdrop" @click.self="closeEditor">
    <div
      class="python-code-editor-modal"
      role="dialog"
      aria-modal="true"
      aria-label="Python代码编辑器"
    >
      <header class="python-code-editor-modal__header">
        <div class="python-code-editor-modal__identity">
          <div class="python-code-editor-modal__window-mark" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
          <div class="python-code-editor-modal__file">
            <span class="python-code-editor-modal__python-mark">Py</span>
            <strong>main.py</strong>
            <span class="python-code-editor-modal__badge">Python</span>
          </div>
        </div>
        <div class="python-code-editor-modal__actions">
          <span
            class="python-code-editor-modal__diagnostics"
            :class="{ 'is-error': diagnostics.length }"
          >
            <span class="python-code-editor-modal__status-dot" />
            {{ diagnostics.length ? `${diagnostics.length} 个语法问题` : '语法校验通过' }}
          </span>
          <button type="button" class="python-code-editor-modal__close" @click="closeEditor">
            取消
          </button>
          <button type="button" class="python-code-editor-modal__apply" @click="applyCode">
            应用修改
          </button>
        </div>
      </header>
      <main class="python-code-editor-modal__workspace">
        <div ref="editorHost" class="python-code-editor-modal__editor" />
      </main>
      <footer class="python-code-editor-modal__footer">
        <span>Python · 4 空格缩进</span>
        <span>Tab 缩进 · 点击行号折叠代码 · ⌘/Ctrl + S 应用修改</span>
        <span v-if="diagnostics.length" class="is-error">请先检查代码中的语法问题</span>
      </footer>
    </div>
  </div>
</template>

<style scoped>
.python-code-editor-backdrop {
  position: fixed;
  inset: 0;
  z-index: 3000;
  background: color-mix(in oklch, var(--app-text) 48%, transparent);
}

.python-code-editor-modal {
  position: fixed;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  width: min(94vw, 1400px);
  background: var(--app-code-bg);
  color: var(--app-code-text);
  box-shadow: var(--app-shadow-raised);
  animation: python-code-editor-slide-in var(--app-duration-short) var(--app-ease-out);
}

@keyframes python-code-editor-slide-in {
  from {
    transform: translateX(-24px);
    opacity: 0;
  }

  to {
    transform: translateX(0);
    opacity: 1;
  }
}

.python-code-editor-modal__header {
  display: flex;
  min-height: 64px;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 0 24px;
  border-bottom: var(--app-rule-width) solid var(--app-divider);
  background: var(--app-surface);
}

.python-code-editor-modal__identity,
.python-code-editor-modal__actions,
.python-code-editor-modal__file {
  display: flex;
  align-items: center;
}

.python-code-editor-modal__identity,
.python-code-editor-modal__actions {
  gap: 16px;
}

.python-code-editor-modal__window-mark {
  display: flex;
  gap: 6px;
}

.python-code-editor-modal__window-mark span {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--app-info);
}

.python-code-editor-modal__window-mark span:first-child {
  background: var(--app-danger);
}

.python-code-editor-modal__window-mark span:nth-child(2) {
  background: var(--app-warning);
}

.python-code-editor-modal__window-mark span:last-child {
  background: var(--app-success);
}

.python-code-editor-modal__file {
  gap: 10px;
  font-size: 14px;
}

.python-code-editor-modal__python-mark {
  display: grid;
  width: 25px;
  height: 25px;
  place-items: center;
  border-radius: 6px;
  background: var(--app-info);
  color: var(--app-info-foreground);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 10px;
  font-weight: 800;
}

.python-code-editor-modal__badge {
  padding: 3px 7px;
  border: var(--app-rule-width) solid var(--app-border-strong);
  border-radius: 5px;
  color: var(--app-info);
  font-size: 11px;
}

.python-code-editor-modal__diagnostics {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--app-success);
  font-size: 12px;
}

.python-code-editor-modal__diagnostics.is-error,
.python-code-editor-modal__footer .is-error {
  color: var(--app-danger);
}

.python-code-editor-modal__status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--app-success);
  box-shadow: 0 0 0 3px color-mix(in oklch, var(--app-success) 12%, transparent);
}

.python-code-editor-modal__diagnostics.is-error .python-code-editor-modal__status-dot {
  background: var(--app-danger);
  box-shadow: 0 0 0 3px color-mix(in oklch, var(--app-danger) 12%, transparent);
}

.python-code-editor-modal__close,
.python-code-editor-modal__apply {
  min-height: 34px;
  padding: 0 14px;
  border-radius: 7px;
  font-size: 13px;
  cursor: pointer;
}

.python-code-editor-modal__close {
  border: var(--app-rule-width) solid var(--app-border);
  background: transparent;
  color: var(--app-text-secondary);
}

.python-code-editor-modal__close:hover {
  border-color: var(--app-border-strong);
  color: var(--app-text);
}

.python-code-editor-modal__apply {
  border: var(--app-rule-width) solid var(--app-primary);
  background: var(--app-primary);
  color: var(--app-primary-foreground);
  font-weight: 700;
}

.python-code-editor-modal__apply:hover {
  background: var(--app-primary-hover);
}

.python-code-editor-modal__workspace {
  min-height: 0;
  flex: 1;
  padding: 22px 24px;
  background: var(--app-bg);
}

.python-code-editor-modal__editor {
  height: 100%;
  overflow: hidden;
  border: var(--app-rule-width) solid var(--app-divider);
  border-radius: 10px;
  background: var(--app-code-bg);
  box-shadow: var(--app-shadow-raised);
}

.python-code-editor-modal__editor :deep(.cm-editor) {
  height: 100%;
  font-size: 14px;
}

.python-code-editor-modal__editor :deep(.cm-scroller) {
  padding: 12px 0;
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  line-height: 1.65;
}

.python-code-editor-modal__editor :deep(.cm-gutters) {
  border-right: var(--app-rule-width) solid var(--app-divider);
  background: var(--app-surface-muted);
}

.python-code-editor-modal__footer {
  display: flex;
  min-height: 32px;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 0 24px;
  color: var(--app-code-muted);
  font-size: 11px;
}

@media (max-width: 700px) {
  .python-code-editor-modal__header {
    padding: 0 14px;
  }

  .python-code-editor-modal__workspace {
    padding: 12px;
  }

  .python-code-editor-modal__diagnostics {
    display: none;
  }

  .python-code-editor-modal__actions {
    gap: 8px;
  }

  .python-code-editor-modal__footer {
    padding: 0 14px;
  }

  .python-code-editor-modal__footer span:nth-child(2) {
    display: none;
  }
}
</style>
