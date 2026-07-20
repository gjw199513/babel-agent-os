<script setup lang="ts">
import { computed, ref } from 'vue'
import { Message } from '@arco-design/web-vue'
import WorkflowOutputValue from './WorkflowOutputValue.vue'

const props = withDefaults(
  defineProps<{
    outputs?: Record<string, any> | null
    fields?: Record<string, any>[]
    compact?: boolean
  }>(),
  {
    outputs: null,
    fields: () => [],
    compact: false,
  },
)

const viewMode = ref<'content' | 'json'>('content')

const outputRecord = computed<Record<string, any>>(() => {
  if (Array.isArray(props.outputs)) {
    const namedEntries = props.outputs.filter(
      (item) => item && typeof item === 'object' && item.name,
    )
    if (namedEntries.length === props.outputs.length) {
      return Object.fromEntries(namedEntries.map((item) => [String(item.name), item.value ?? item.content]))
    }
    return { value: props.outputs }
  }
  if (props.outputs && typeof props.outputs === 'object') return props.outputs
  return {}
})

const fieldsByName = computed(
  () => new Map(props.fields.map((field) => [String(field.name), field])),
)
const outputEntries = computed(() => {
  const names = Array.from(
    new Set([
      ...props.fields.map((field) => String(field.name)),
      ...Object.keys(outputRecord.value),
    ]),
  )
  return names.map((name) => {
    const field = fieldsByName.value.get(name)
    const type =
      field?.type === 'ref'
        ? field.original_type || 'string'
        : field?.type || inferType(outputRecord.value[name])
    return {
      name,
      description: field?.description || field?.meta?.description || '',
      required: Boolean(field?.required),
      type: String(type || '').toLowerCase(),
      value: outputRecord.value[name],
    }
  })
})

const inferType = (value: any) => {
  if (Array.isArray(value)) return 'list'
  if (value === null || value === undefined) return 'string'
  if (typeof value === 'boolean') return 'boolean'
  if (typeof value === 'number') return 'number'
  if (typeof value === 'object') {
    const type = String(value.mime_type || value.content_type || value.type || '').toLowerCase()
    if (type.startsWith('image/')) return 'image'
    if (value.file_url || value.download_url || value.url || value.content_base64) return 'file'
    return 'object'
  }
  return 'string'
}

const formattedJson = computed(() => {
  try {
    return JSON.stringify(outputRecord.value, null, 2)
  } catch {
    return String(outputRecord.value)
  }
})

const copyJson = async () => {
  try {
    await navigator.clipboard.writeText(formattedJson.value)
    Message.success('已复制输出 JSON')
  } catch (error) {
    console.error('输出 JSON 复制失败:', error)
    Message.error('复制失败')
  }
}
</script>

<template>
  <section
    class="workflow-output-renderer"
    :class="{ 'workflow-output-renderer--compact': compact }"
  >
    <div class="workflow-output-toolbar">
      <div>
        <div class="workflow-output-heading">输出内容</div>
        <div class="workflow-output-subheading">按字段查看结束节点的实际输出</div>
      </div>
      <div class="workflow-output-view-switch" role="tablist" aria-label="输出展示方式">
        <button
          type="button"
          :class="{ 'is-active': viewMode === 'content' }"
          @click="viewMode = 'content'"
        >
          内容
        </button>
        <button
          type="button"
          :class="{ 'is-active': viewMode === 'json' }"
          @click="viewMode = 'json'"
        >
          JSON
        </button>
      </div>
    </div>

    <div v-if="viewMode === 'content'" class="workflow-output-fields">
      <article v-for="entry in outputEntries" :key="entry.name" class="workflow-output-field">
        <div class="workflow-output-field-header">
          <div class="workflow-output-field-title">
            <span class="workflow-output-field-name">{{ entry.name }}</span>
            <span v-if="entry.required" class="workflow-output-required">*</span>
            <span class="workflow-output-type">{{ entry.type || 'value' }}</span>
          </div>
          <span v-if="entry.description" class="workflow-output-field-description">
            {{ entry.description }}
          </span>
        </div>
        <WorkflowOutputValue :value="entry.value" :type="entry.type" :compact="compact" />
      </article>
      <div v-if="outputEntries.length === 0" class="workflow-output-empty">暂无输出字段</div>
    </div>

    <div v-else class="workflow-output-json-panel">
      <a-button size="mini" type="text" class="workflow-output-copy" @click="copyJson">
        <template #icon><icon-copy /></template>
        复制 JSON
      </a-button>
      <pre>{{ formattedJson }}</pre>
    </div>
  </section>
</template>

<style scoped>
.workflow-output-renderer {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.workflow-output-toolbar,
.workflow-output-field-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.workflow-output-heading {
  color: var(--app-text, #1f2937);
  font-size: 15px;
  font-weight: 700;
}

.workflow-output-subheading,
.workflow-output-field-description {
  color: var(--app-text-muted, #6b7280);
  font-size: 11px;
  line-height: 1.5;
}

.workflow-output-view-switch {
  display: inline-flex;
  padding: 3px;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 8px;
  background: var(--app-bg-muted, #f8fafc);
}

.workflow-output-view-switch button {
  min-width: 48px;
  padding: 5px 9px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--app-text-muted, #6b7280);
  cursor: pointer;
  font: inherit;
  font-size: 12px;
}

.workflow-output-view-switch button.is-active {
  background: var(--app-surface, #fff);
  color: rgb(var(--primary-6, 22 93 255));
  box-shadow: 0 1px 3px rgb(15 23 42 / 10%);
  font-weight: 600;
}

.workflow-output-fields {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.workflow-output-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
  padding: 11px;
  border: 1px solid var(--app-border, #e5e7eb);
  border-radius: 10px;
  background: var(--app-bg-muted, #f8fafc);
}

.workflow-output-field-header {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.workflow-output-field-title {
  justify-content: flex-start;
}

.workflow-output-field-name {
  min-width: 0;
  overflow: hidden;
  color: var(--app-text, #1f2937);
  font-size: 13px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.workflow-output-required {
  color: #ef4444;
}

.workflow-output-type {
  padding: 2px 6px;
  border-radius: 5px;
  background: rgb(var(--primary-1, 232 243 255));
  color: rgb(var(--primary-6, 22 93 255));
  font-size: 10px;
  line-height: 1.4;
}

.workflow-output-json-panel {
  position: relative;
  overflow: auto;
  border: 1px solid #263246;
  border-radius: 10px;
  background: #111827;
}

.workflow-output-json-panel pre {
  margin: 0;
  padding: 16px;
  color: #e5edf8;
  font:
    12px/1.7 ui-monospace,
    SFMono-Regular,
    Menlo,
    Consolas,
    monospace;
  white-space: pre-wrap;
  word-break: break-word;
}

.workflow-output-copy {
  position: absolute;
  top: 7px;
  right: 7px;
  color: #dbeafe;
}

.workflow-output-renderer--compact .workflow-output-toolbar {
  gap: 6px;
}

.workflow-output-renderer--compact .workflow-output-subheading {
  display: none;
}

@media (max-width: 420px) {
  .workflow-output-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
