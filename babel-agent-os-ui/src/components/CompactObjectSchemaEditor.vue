<template>
  <div ref="editorRoot" class="compact-object-editor" :style="{ '--depth': depth }">
    <div class="compact-object-toolbar">
      <span v-if="depth === 0" class="compact-object-title">属性</span>
      <WorkflowHoverHint content="添加属性">
        <a-button type="text" size="mini" html-type="button" @click.stop.prevent="addProperty">
          <template #icon><icon-plus /></template>
        </a-button>
      </WorkflowHoverHint>
    </div>

    <div v-for="field in fields" :key="field.key" class="compact-object-field">
      <div
        class="compact-object-row"
        :class="{ 'compact-object-row--object': isObjectType(field.value.type) }"
      >
        <a-input
          :model-value="nameDrafts[field.key] ?? field.name"
          size="mini"
          class="compact-object-name"
          placeholder="属性名"
          @update:model-value="draftPropertyName(field.key, String($event))"
          @blur="commitRenameProperty(field.key)"
          @keydown.enter.prevent="commitRenameProperty(field.key)"
        />
        <VariableTypePicker
          :model-value="field.value.type"
          class="compact-object-type"
          :options="typeOptions"
          @update:model-value="changeType(field.key, String($event))"
        />
        <WorkflowHoverHint content="必填">
          <a-checkbox
            :model-value="Boolean(field.value.required)"
            class="compact-object-required"
            @update:model-value="updateField(field.key, { required: $event })"
          />
        </WorkflowHoverHint>
        <WorkflowHoverHint
          v-if="isObjectType(field.value.type)"
          :content="isExpanded(field.key) ? '收起属性' : '展开属性'"
        >
          <a-button
            type="text"
            size="mini"
            class="compact-object-action"
            html-type="button"
            :aria-label="isExpanded(field.key) ? '收起属性' : '展开属性'"
            @click.stop.prevent="toggleExpanded(field.key)"
          >
            <template #icon><icon-branch /></template>
          </a-button>
        </WorkflowHoverHint>
        <WorkflowHoverHint :content="isDetailExpanded(field.key) ? '收起说明' : '编辑说明'">
          <a-button
            type="text"
            size="mini"
            class="compact-object-action"
            html-type="button"
            :aria-label="isDetailExpanded(field.key) ? '收起说明' : '编辑说明'"
            @click.stop.prevent="toggleDetails(field.key)"
          >
            <template #icon><icon-expand /></template>
          </a-button>
        </WorkflowHoverHint>
        <WorkflowHoverHint content="删除属性">
          <a-button
            type="text"
            size="mini"
            status="danger"
            class="compact-object-action"
            html-type="button"
            aria-label="删除属性"
            @click.stop.prevent="removeProperty(field.key)"
          >
            <template #icon><icon-minus-circle /></template>
          </a-button>
        </WorkflowHoverHint>
      </div>

      <div v-if="isDetailExpanded(field.key)" class="compact-object-details">
        <div class="compact-object-detail-label">描述</div>
        <a-input
          :model-value="field.value.description"
          size="mini"
          class="compact-object-description"
          placeholder="帮助大模型准确了解参数的作用"
          @update:model-value="updateField(field.key, { description: String($event) })"
        />
      </div>

      <div
        v-if="isExpanded(field.key) && isObjectType(field.value.type)"
        class="compact-object-nested"
      >
        <CompactObjectSchemaEditor
          :model-value="field.value.properties"
          :depth="depth + 1"
          @update:model-value="updateField(field.key, { properties: $event })"
        />
      </div>
    </div>

    <a-empty v-if="!fields.length" class="compact-object-empty" description="暂无属性" />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import WorkflowHoverHint from './WorkflowHoverHint.vue'
import VariableTypePicker from './VariableTypePicker.vue'

const props = withDefaults(
  defineProps<{
    modelValue: Record<string, any>
    depth?: number
  }>(),
  {
    depth: 0,
  },
)

const emit = defineEmits<{
  (event: 'update:modelValue', value: Record<string, any>): void
}>()

const typeOptions = [
  { label: 'String', value: 'string' },
  { label: 'Text', value: 'text' },
  { label: 'Int', value: 'int' },
  { label: 'Float', value: 'float' },
  { label: 'Bool', value: 'boolean' },
  { label: 'Date', value: 'date' },
  { label: 'DateTime', value: 'datetime' },
  { label: 'JSON', value: 'json' },
  { label: 'Map', value: 'map' },
  { label: 'Object', value: 'object' },
  { label: 'List String', value: 'list[string]' },
  { label: 'List Int', value: 'list[int]' },
  { label: 'List Float', value: 'list[float]' },
  { label: 'List Bool', value: 'list[boolean]' },
  { label: 'List File', value: 'list[file]' },
  { label: 'List Object', value: 'list[object]' },
  { label: 'File', value: 'file' },
]

const expandedKeys = ref<string[]>([])
const detailKeys = ref<string[]>([])
const nameDrafts = ref<Record<string, string>>({})
const editorRoot = ref<HTMLElement | null>(null)
const defaultValueByType = (type = 'string') => {
  if (type === 'boolean') return false
  if (['int', 'float'].includes(type)) return 0
  if (type === 'json' || type === 'map' || type === 'object' || type === 'file') return {}
  if (type.startsWith('list[')) return []
  return ''
}
const fields = computed(() =>
  Object.entries(props.modelValue || {}).map(([key, value]) => ({
    key,
    name: value?.name || key,
    value: {
      ...(value || {}),
      name: value?.name || key,
      type: value?.type || 'string',
      required: Boolean(value?.required),
      description: value?.description || '',
      properties: value?.properties || {},
      value: value?.value || { type: 'literal', content: defaultValueByType(value?.type) },
    },
  })),
)

const isObjectType = (type: string) => type === 'object' || type === 'list[object]'
const isExpanded = (key: string) => expandedKeys.value.includes(key)
const isDetailExpanded = (key: string) => detailKeys.value.includes(key)

type ScrollSnapshot = {
  element: HTMLElement
  top: number
  left: number
}

const captureScrollPositions = () => {
  const snapshots: ScrollSnapshot[] = []
  let element = editorRoot.value?.parentElement || null

  while (element) {
    if (element.scrollHeight > element.clientHeight || element.scrollWidth > element.clientWidth) {
      snapshots.push({ element, top: element.scrollTop, left: element.scrollLeft })
    }
    element = element.parentElement
  }

  return snapshots
}

const restoreScrollPositions = (snapshots: ScrollSnapshot[]) => {
  snapshots.forEach(({ element, top, left }) => {
    element.scrollTop = top
    element.scrollLeft = left
  })
}

const withStableScroll = async (mutate: () => void) => {
  const snapshots = captureScrollPositions()
  mutate()
  await nextTick()
  restoreScrollPositions(snapshots)
  requestAnimationFrame(() => restoreScrollPositions(snapshots))
}

const toggleExpanded = (key: string) =>
  withStableScroll(() => {
    expandedKeys.value = isExpanded(key)
      ? expandedKeys.value.filter((item) => item !== key)
      : [...expandedKeys.value, key]
  })

const toggleDetails = (key: string) =>
  withStableScroll(() => {
    detailKeys.value = isDetailExpanded(key)
      ? detailKeys.value.filter((item) => item !== key)
      : [...detailKeys.value, key]
  })

const draftPropertyName = (key: string, value: string) => {
  nameDrafts.value[key] = value
}

const moveKey = (keys: string[], oldKey: string, nextKey: string) =>
  keys.map((key) => (key === oldKey ? nextKey : key))

const commitRenameProperty = (oldKey: string) => {
  const draft = nameDrafts.value[oldKey]
  if (draft === undefined) return
  delete nameDrafts.value[oldKey]

  const baseName = draft.trim().replace(/\s+/g, '_') || oldKey
  const next = { ...(props.modelValue || {}) }
  const current = next[oldKey]
  if (!current) return

  let safeName = baseName
  let index = 1
  while (safeName !== oldKey && next[safeName]) safeName = `${baseName}_${index++}`
  if (safeName === oldKey) return

  delete next[oldKey]
  next[safeName] = { ...current, name: safeName }
  expandedKeys.value = moveKey(expandedKeys.value, oldKey, safeName)
  detailKeys.value = moveKey(detailKeys.value, oldKey, safeName)
  emit('update:modelValue', next)
}

const updateField = (key: string, patch: Record<string, any>) => {
  const next = { ...(props.modelValue || {}) }
  next[key] = { ...(next[key] || {}), ...patch, name: patch.name || next[key]?.name || key }
  emit('update:modelValue', next)
}

const addProperty = () => {
  const next = { ...(props.modelValue || {}) }
  let index = Object.keys(next).length + 1
  let key = `field_${index}`
  while (next[key]) key = `field_${++index}`
  next[key] = {
    name: key,
    type: 'string',
    description: '',
    required: false,
    value: { type: 'literal', content: '' },
    properties: {},
  }
  emit('update:modelValue', next)
}

const removeProperty = (key: string) => {
  const next = { ...(props.modelValue || {}) }
  delete next[key]
  emit('update:modelValue', next)
}

const changeType = (key: string, type: string) => {
  const defaultValue = defaultValueByType(type)
  updateField(key, {
    type,
    properties: isObjectType(type) ? props.modelValue?.[key]?.properties || {} : {},
    value: { type: 'literal', content: defaultValue },
  })
}
</script>

<style scoped>
.compact-object-editor {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  overflow: visible;
  overflow-anchor: none;
}

.compact-object-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 24px;
  color: var(--color-text-3);
  font-size: 11px;
}

.compact-object-field {
  min-width: 0;
}

.compact-object-row {
  display: grid;
  grid-template-columns: minmax(112px, 1fr) minmax(104px, 124px) 22px repeat(2, 24px);
  gap: 4px;
  align-items: center;
  min-height: 32px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
}

.compact-object-row--object {
  grid-template-columns: minmax(112px, 1fr) minmax(104px, 124px) 22px repeat(3, 24px);
}

.compact-object-row > .workflow-hover-hint {
  width: 100%;
  min-width: 0;
  justify-content: center;
}

.compact-object-name,
.compact-object-type {
  width: 100%;
  min-width: 0;
}

.compact-object-name :deep(.arco-input-wrapper) {
  width: 100%;
  min-width: 0;
}

.compact-object-required {
  flex: 0 0 22px;
  margin: 0;
}

.compact-object-action {
  flex: 0 0 24px;
  padding: 0;
}

.compact-object-details {
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr);
  gap: 4px 6px;
  align-items: center;
  margin: 2px 0 3px 14px;
  padding: 3px 0 3px 8px;
  border-left: 1px solid var(--color-border-2);
  min-width: 0;
  overflow: visible;
}

.compact-object-detail-label {
  color: var(--color-text-3);
  font-size: 11px;
  line-height: 24px;
}

.compact-object-description {
  min-width: 0;
}

.compact-object-description {
  flex: 1 1 0;
}

.compact-object-nested {
  width: calc(100% - 14px);
  max-width: calc(100% - 14px);
  min-width: 0;
  margin: 3px 0 2px 14px;
  padding-left: 8px;
  border-left: 1px solid var(--color-border-2);
  overflow: visible;
}

@media (max-width: 420px) {
  .compact-object-row {
    grid-template-columns: minmax(96px, 1fr) minmax(92px, 112px) 22px repeat(2, 22px);
  }

  .compact-object-row--object {
    grid-template-columns: minmax(96px, 1fr) minmax(92px, 112px) 22px repeat(3, 22px);
  }

  .compact-object-details {
    grid-template-columns: 36px minmax(0, 1fr);
  }
}

.compact-object-empty {
  padding: 5px 0;
}
</style>
