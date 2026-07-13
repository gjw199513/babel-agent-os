<script setup lang="ts">
import { computed } from 'vue'
import MarkdownIt from 'markdown-it'

const props = defineProps<{
  value?: unknown
  emptyText: string
  compact?: boolean
}>()

const md = new MarkdownIt({
  html: false,
  breaks: true,
  linkify: true,
  typographer: true,
})

md.renderer.rules.link_open = (tokens, index, options, _env, self) => {
  const token = tokens[index]
  token.attrSet('target', '_blank')
  token.attrSet('rel', 'noopener noreferrer')
  return self.renderToken(tokens, index, options)
}

const outputToMarkdown = (value: unknown): string => {
  if (value === undefined || value === null || value === '') return props.emptyText
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) return value.map((item) => outputToMarkdown(item)).join('\n\n')

  if (typeof value === 'object') {
    const record = value as Record<string, unknown>
    for (const key of ['summary', 'answer', 'content', 'output', 'result', 'message', 'error']) {
      const candidate = record[key]
      if (typeof candidate === 'string' && candidate.trim()) return candidate
    }
    return `\`\`\`json\n${JSON.stringify(record, null, 2)}\n\`\`\``
  }

  return String(value)
}

const normalizedMarkdown = computed(() => {
  const content = outputToMarkdown(props.value).trim()
  const wrappedMarkdown = content.match(/^```(?:markdown|md)\s*\n([\s\S]*?)\n?```$/i)
  return wrappedMarkdown ? wrappedMarkdown[1] : content
})

const renderedMarkdown = computed(() => md.render(normalizedMarkdown.value))
</script>

<template>
  <div
    class="multi-agent-markdown"
    :class="{ 'multi-agent-markdown--compact': compact }"
    v-html="renderedMarkdown"
  />
</template>

<style scoped>
.multi-agent-markdown {
  overflow-wrap: anywhere;
  color: var(--color-text-2);
  font-size: 12px;
  line-height: 1.7;
}

.multi-agent-markdown--compact {
  font-size: 11px;
  line-height: 1.55;
}

.multi-agent-markdown :deep(> :first-child) {
  margin-top: 0;
}

.multi-agent-markdown :deep(> :last-child) {
  margin-bottom: 0;
}

.multi-agent-markdown :deep(h1),
.multi-agent-markdown :deep(h2),
.multi-agent-markdown :deep(h3),
.multi-agent-markdown :deep(h4) {
  margin: 16px 0 8px;
  color: var(--color-text-1);
  font-weight: 700;
  line-height: 1.35;
}

.multi-agent-markdown :deep(h1) { font-size: 18px; }
.multi-agent-markdown :deep(h2) { font-size: 16px; }
.multi-agent-markdown :deep(h3) { font-size: 14px; }
.multi-agent-markdown :deep(h4) { font-size: 13px; }

.multi-agent-markdown--compact :deep(h1) { font-size: 14px; }
.multi-agent-markdown--compact :deep(h2) { font-size: 13px; }
.multi-agent-markdown--compact :deep(h3),
.multi-agent-markdown--compact :deep(h4) { font-size: 12px; }

.multi-agent-markdown :deep(p),
.multi-agent-markdown :deep(ul),
.multi-agent-markdown :deep(ol),
.multi-agent-markdown :deep(blockquote),
.multi-agent-markdown :deep(pre),
.multi-agent-markdown :deep(table) {
  margin: 0 0 10px;
}

.multi-agent-markdown :deep(ul),
.multi-agent-markdown :deep(ol) {
  padding-left: 20px;
}

.multi-agent-markdown :deep(li + li) {
  margin-top: 3px;
}

.multi-agent-markdown :deep(a) {
  color: rgb(var(--primary-6));
  text-decoration: underline;
  text-underline-offset: 2px;
}

.multi-agent-markdown :deep(code) {
  padding: 1px 4px;
  border-radius: 4px;
  background: var(--color-fill-2);
  color: var(--color-text-1);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.9em;
}

.multi-agent-markdown :deep(pre) {
  overflow: auto;
  max-height: 260px;
  padding: 10px;
  border: 1px solid var(--color-border-1);
  border-radius: 8px;
  background: var(--color-fill-1);
}

.multi-agent-markdown :deep(pre code) {
  padding: 0;
  background: transparent;
  color: var(--color-text-2);
  white-space: pre;
}

.multi-agent-markdown :deep(blockquote) {
  padding: 6px 10px;
  border-left: 3px solid rgb(var(--primary-5));
  border-radius: 0 6px 6px 0;
  background: rgba(var(--primary-6), 0.06);
  color: var(--color-text-2);
}

.multi-agent-markdown :deep(table) {
  display: block;
  overflow-x: auto;
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  border: 1px solid var(--color-border-1);
  border-radius: 8px;
}

.multi-agent-markdown :deep(th),
.multi-agent-markdown :deep(td) {
  min-width: 88px;
  padding: 6px 8px;
  border-right: 1px solid var(--color-border-1);
  border-bottom: 1px solid var(--color-border-1);
  text-align: left;
}

.multi-agent-markdown :deep(th) {
  background: var(--color-fill-1);
  color: var(--color-text-1);
  font-weight: 650;
}

.multi-agent-markdown :deep(th:last-child),
.multi-agent-markdown :deep(td:last-child) { border-right: 0; }
.multi-agent-markdown :deep(tr:last-child td) { border-bottom: 0; }
</style>
