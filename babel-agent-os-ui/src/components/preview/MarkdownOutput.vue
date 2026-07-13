<template>
  <div :class="[$style.outputMarkdown, textEffectClass]" class="p-3 rounded">
    <div class="markdown-preview">
      <div v-html="renderedMarkdown"></div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import markdownit from 'markdown-it'

// 初始化Markdown渲染器
const md = markdownit({
  html: true,
  linkify: true,
  typographer: true,
  breaks: true
})

interface Props {
  // 输出值
  value: any
  // 输出类型
  type: string
  // 额外样式class名
  textEffectClass?: string
}

const props = defineProps<Props>()

// 格式化输出值
const formattedText = computed(() => {
  if (props.value === undefined || props.value === null) {
    return '无数据'
  }

  // 默认直接转为字符串
  return String(props.value)
})

// 渲染Markdown
const renderedMarkdown = computed(() => {
  // 移除可能的语言标识符
  let text = formattedText.value

  // 删除开头的```markdown 或 ```md
  if (text.startsWith('```markdown') || text.startsWith('```md')) {
    const endMarkIndex = text.indexOf('\n')
    if (endMarkIndex !== -1) {
      text = text.substring(endMarkIndex + 1)
    }

    // 删除末尾的 ```
    if (text.endsWith('```')) {
      text = text.substring(0, text.length - 3)
    }
  }

  return md.render(text)
})
</script>

<style module>
.outputMarkdown {
  background-color: var(--app-surface);
  border: 1px solid var(--app-border);
  color: var(--app-text);
}

.outputMarkdown :deep(h1),
.outputMarkdown :deep(h2),
.outputMarkdown :deep(h3),
.outputMarkdown :deep(h4),
.outputMarkdown :deep(h5),
.outputMarkdown :deep(h6) {
  margin-top: 1em;
  margin-bottom: 0.5em;
  font-weight: bold;
}

.outputMarkdown :deep(h1) {
  font-size: 1.5em;
}

.outputMarkdown :deep(h2) {
  font-size: 1.3em;
}

.outputMarkdown :deep(h3) {
  font-size: 1.1em;
}

.outputMarkdown :deep(p) {
  margin-bottom: 1em;
}

.outputMarkdown :deep(ul),
.outputMarkdown :deep(ol) {
  padding-left: 2em;
  margin-bottom: 1em;
}

.outputMarkdown :deep(li) {
  margin-bottom: 0.5em;
}

.outputMarkdown :deep(code) {
  background-color: var(--app-surface-muted);
  padding: 0.2em 0.4em;
  border-radius: 3px;
  font-family: monospace;
}

.outputMarkdown :deep(pre) {
  background-color: var(--app-surface-muted);
  padding: 1em;
  border-radius: 5px;
  overflow-x: auto;
  margin-bottom: 1em;
}

.outputMarkdown :deep(blockquote) {
  border-left: 4px solid var(--app-border-strong);
  padding-left: 1em;
  margin-left: 0;
  margin-bottom: 1em;
  color: var(--app-text-muted);
}

.outputMarkdown :deep(table) {
  border-collapse: collapse;
  width: 100%;
  margin-bottom: 1em;
}

.outputMarkdown :deep(th),
.outputMarkdown :deep(td) {
  border: 1px solid var(--app-border);
  padding: 0.5em;
}

.outputMarkdown :deep(th) {
  background-color: var(--app-surface-muted);
}
</style>
