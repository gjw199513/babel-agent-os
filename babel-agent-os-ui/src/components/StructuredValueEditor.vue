<template>
  <div class="structured-value-editor">
    <template v-if="isStructuredObjectType">
      <div class="structured-record" :class="{ 'structured-record--nested': nested }">
        <div v-if="!nested || showHeader" class="structured-record__toolbar">
          <span v-if="showHeader" class="structured-record__title">
            {{ field.label || field.name || (isListObjectType ? '对象列表' : '对象') }}
            <span v-if="field.required" class="structured-required">*</span>
          </span>
          <span v-else></span>
          <div class="structured-record__actions">
            <WorkflowHoverHint v-if="isObjectType && !hasProperties" content="添加字段">
              <a-button
                v-if="!jsonMode"
                size="mini"
                type="text"
                class="structured-icon-button"
                aria-label="添加字段"
                @click="addGenericObjectField"
              >
                <template #icon><icon-plus /></template>
                添加字段
              </a-button>
            </WorkflowHoverHint>
            <a-button
              size="mini"
              type="text"
              class="structured-mode-button"
              @click="toggleJsonMode"
            >
              {{ jsonMode ? '字段' : 'JSON' }}
            </a-button>
          </div>
        </div>

        <div v-if="isJsonMode" class="structured-json-input">
          <a-textarea
            v-model="jsonDraft"
            size="small"
            :auto-size="{ minRows: 2, maxRows: 6 }"
            placeholder="输入合法 JSON"
            @blur="commitJson"
          />
        </div>

        <template v-else-if="isObjectType && hasProperties">
          <div class="structured-flat-fields">
            <div v-for="(property, name) in properties" :key="name" class="structured-flat-field">
              <div class="structured-flat-field__head" :title="String(name)">
                <span class="structured-flat-field__name">{{ name }}</span>
                <span v-if="property.required" class="structured-required">*</span>
                <span class="structured-type-tag">{{ property.type }}</span>
              </div>
              <div v-if="property.description" class="structured-flat-field__description">
                {{ property.description }}
              </div>
              <StructuredValueEditor
                :field="{ ...property, name }"
                :model-value="objectValue[name]"
                :nested="true"
                class="structured-flat-field__control"
                @update:model-value="updateObjectProperty(name, $event)"
              />
            </div>
          </div>
        </template>

        <template v-else-if="isObjectType">
          <div class="structured-generic-fields">
            <div v-if="genericObjectFields.length === 0" class="structured-empty">
              <div class="structured-empty__title">还没有添加字段</div>
              <a-button
                size="small"
                type="outline"
                class="structured-empty__action"
                @click="addGenericObjectField"
              >
                <template #icon><icon-plus /></template>
                添加字段
              </a-button>
              <div class="structured-empty__hint">先添加字段，再填写字段值</div>
            </div>
            <div v-for="name in genericObjectFields" :key="name" class="structured-generic-field">
              <a-input
                :model-value="name"
                size="small"
                class="structured-generic-field__name"
                placeholder="字段名"
                @update:model-value="renameGenericObjectField(name, String($event))"
              />
              <a-input
                :model-value="String(objectValue[name] ?? '')"
                size="small"
                class="structured-generic-field__value"
                placeholder="输入字段值"
                @update:model-value="updateGenericObjectField(name, $event)"
              />
              <WorkflowHoverHint content="删除字段">
                <a-button
                  size="mini"
                  type="text"
                  status="danger"
                  class="structured-icon-button"
                  :aria-label="`删除字段 ${name}`"
                  @click="removeGenericObjectField(name)"
                >
                  <template #icon><icon-minus-circle /></template>
                </a-button>
              </WorkflowHoverHint>
            </div>
            <a-button
              v-if="nested"
              size="mini"
              type="text"
              class="structured-generic-fields__add"
              @click="addGenericObjectField"
            >
              <template #icon><icon-plus /></template>
              添加字段
            </a-button>
          </div>
        </template>

        <template v-else>
          <div v-if="items.length === 0" class="structured-empty structured-empty--list">
            <div class="structured-empty__title">还没有添加对象</div>
            <a-button
              size="small"
              type="outline"
              class="structured-empty__action"
              @click="addObjectItem"
            >
              <template #icon><icon-plus /></template>
              添加第一个对象
            </a-button>
            <div class="structured-empty__hint">每个对象会显示同一组字段</div>
          </div>
          <div v-else class="structured-list-items">
            <div v-for="(item, index) in items" :key="index" class="structured-list-item">
              <div class="structured-list-item__header">
                <span>对象 {{ index + 1 }}</span>
                <WorkflowHoverHint content="删除对象">
                  <a-button
                    size="mini"
                    type="text"
                    status="danger"
                    class="structured-icon-button"
                    aria-label="删除对象"
                    @click="removeObjectItem(index)"
                  >
                    <template #icon><icon-minus-circle /></template>
                  </a-button>
                </WorkflowHoverHint>
              </div>
              <StructuredValueEditor
                :field="{
                  name: `${field.name || 'item'}_${index}`,
                  type: 'object',
                  properties,
                }"
                :model-value="item"
                :nested="true"
                @update:model-value="updateObjectItem(index, $event)"
              />
            </div>
            <a-button
              size="small"
              type="outline"
              class="structured-list-add"
              @click="addObjectItem"
            >
              <template #icon><icon-plus /></template>
              添加新对象
            </a-button>
          </div>
        </template>
      </div>
    </template>

    <template v-else-if="isBooleanType">
      <BooleanValueSelect
        class="w-full"
        size="small"
        :model-value="modelValue"
        @update:model-value="emitValue"
      />
    </template>

    <template v-else-if="isNumberType">
      <a-input-number
        class="w-full"
        size="small"
        :model-value="modelValue"
        :precision="field.type === 'int' ? 0 : undefined"
        @update:model-value="emitValue"
      />
    </template>

    <template v-else-if="isJsonType">
      <a-textarea
        v-model="jsonDraft"
        class="w-full"
        size="small"
        :auto-size="{ minRows: 3, maxRows: 8 }"
        placeholder="可填写任意合法 JSON：对象、数组、字符串、数字、布尔值或 null"
        @blur="commitJson"
      />
      <div class="mt-1 text-[11px] text-gray-500">JSON 不绑定预设属性，提交时按 JSON 解析。</div>
    </template>

    <template v-else-if="isListType">
      <a-input-tag
        class="w-full"
        size="small"
        :model-value="Array.isArray(modelValue) ? modelValue : []"
        @update:model-value="emitValue"
      />
    </template>

    <template v-else-if="isTextType">
      <a-textarea
        class="w-full"
        size="small"
        :model-value="modelValue"
        :auto-size="{ minRows: 3, maxRows: 6 }"
        @update:model-value="emitValue"
      />
    </template>

    <template v-else-if="isDateType">
      <DateValuePicker
        class="w-full"
        size="small"
        :model-value="modelValue"
        :type="dateType"
        @update:model-value="emitValue"
      />
    </template>

    <a-input
      v-else
      class="w-full"
      size="small"
      :model-value="modelValue ?? ''"
      @update:model-value="emitValue"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import WorkflowHoverHint from './WorkflowHoverHint.vue'
import BooleanValueSelect from './BooleanValueSelect.vue'
import DateValuePicker from './DateValuePicker.vue'

const props = withDefaults(
  defineProps<{
    field: Record<string, any>
    modelValue: any
    showHeader?: boolean
    nested?: boolean
    jsonOnly?: boolean
  }>(),
  {
    showHeader: false,
    nested: false,
    jsonOnly: false,
  },
)

const emit = defineEmits<{
  (event: 'update:modelValue', value: any): void
}>()

const normalizedType = computed(() =>
  String(props.field?.type || '')
    .trim()
    .toLowerCase(),
)
const isObjectType = computed(() => normalizedType.value === 'object')
const isListObjectType = computed(() => normalizedType.value === 'list[object]')
const isStructuredObjectType = computed(() => isObjectType.value || isListObjectType.value)
const isBooleanType = computed(() => normalizedType.value === 'boolean')
const isTextType = computed(() => ['text', 'textarea'].includes(normalizedType.value))
const isDateType = computed(() => ['date', 'datetime'].includes(normalizedType.value))
const dateType = computed<'date' | 'datetime'>(() =>
  normalizedType.value === 'datetime' ? 'datetime' : 'date',
)
const isNumberType = computed(() =>
  ['int', 'float', 'number', 'integer'].includes(normalizedType.value),
)
const isJsonType = computed(() => normalizedType.value === 'json' || normalizedType.value === 'map')
const isListType = computed(
  () => normalizedType.value.startsWith('list[') && !isListObjectType.value,
)
const properties = computed<Record<string, any>>(() => props.field?.properties || {})
const hasProperties = computed(() => Object.keys(properties.value).length > 0)
const objectValue = computed<Record<string, any>>(() => {
  return props.modelValue &&
    typeof props.modelValue === 'object' &&
    !Array.isArray(props.modelValue)
    ? props.modelValue
    : {}
})
const items = computed<any[]>(() => (Array.isArray(props.modelValue) ? props.modelValue : []))
const jsonDraft = ref('')
const jsonMode = ref(false)
const isJsonMode = computed(() => props.jsonOnly || jsonMode.value)
const genericObjectFields = computed(() => Object.keys(objectValue.value))

const stringifyJson = (value: any) => {
  if (value === undefined || value === null || value === '') return ''
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

watch(
  () => props.modelValue,
  (value) => {
    if (isJsonType.value || isJsonMode.value) jsonDraft.value = stringifyJson(value)
  },
  { immediate: true, deep: true },
)

const emitValue = (value: any) => emit('update:modelValue', value)

const updateObjectProperty = (name: string, value: any) => {
  emitValue({ ...objectValue.value, [name]: value })
}

const nextGenericFieldName = (value: Record<string, any>) => {
  let index = Object.keys(value).length + 1
  let name = `field_${index}`
  while (Object.prototype.hasOwnProperty.call(value, name)) name = `field_${++index}`
  return name
}

const addGenericObjectField = () => {
  const name = nextGenericFieldName(objectValue.value)
  emitValue({ ...objectValue.value, [name]: '' })
}

const updateGenericObjectField = (name: string, value: any) => {
  emitValue({ ...objectValue.value, [name]: value })
}

const renameGenericObjectField = (oldName: string, nextName: string) => {
  const trimmedName = nextName.trim().replace(/\s+/g, '_')
  if (!trimmedName || trimmedName === oldName) return
  const next = { ...objectValue.value }
  const value = next[oldName]
  delete next[oldName]
  let safeName = trimmedName
  let suffix = 1
  while (Object.prototype.hasOwnProperty.call(next, safeName))
    safeName = `${trimmedName}_${suffix++}`
  next[safeName] = value
  emitValue(next)
}

const removeGenericObjectField = (name: string) => {
  const next = { ...objectValue.value }
  delete next[name]
  emitValue(next)
}

const addObjectItem = () => emitValue([...items.value, {}])
const removeObjectItem = (index: number) =>
  emitValue(items.value.filter((_, itemIndex) => itemIndex !== index))
const updateObjectItem = (index: number, value: any) => {
  const next = [...items.value]
  next[index] = value
  emitValue(next)
}

const toggleJsonMode = () => {
  if (jsonMode.value) {
    if (!commitJson()) return
    jsonMode.value = false
    return
  }
  jsonDraft.value = stringifyJson(props.modelValue)
  jsonMode.value = true
}

const commitJson = () => {
  if (!jsonDraft.value.trim()) {
    emitValue(isStructuredObjectType.value ? (isListObjectType.value ? [] : {}) : null)
    return true
  }
  try {
    emitValue(JSON.parse(jsonDraft.value))
    return true
  } catch {
    // 保留用户输入，交由提交校验提示格式错误。
    return false
  }
}
</script>

<style scoped>
.structured-value-editor {
  width: 100%;
  min-width: 0;
  color: var(--color-text-2, #4e5969);
}

.structured-object,
.structured-list-object {
  width: 100%;
  min-width: 0;
  overflow: hidden;
  border: 1px solid var(--color-border-2, #e5e6eb);
  border-radius: 6px;
  background: var(--color-fill-1, #f7f8fa);
}

.structured-object--nested,
.structured-list-object--nested {
  overflow: visible;
  border: 0;
  border-left: 1px solid var(--color-border-2, #e5e6eb);
  border-radius: 0;
  background: transparent;
}

.structured-object__header,
.structured-list-object__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 28px;
  gap: 8px;
  padding: 4px 8px;
  border-bottom: 1px solid var(--color-border-2, #e5e6eb);
  background: var(--color-fill-2, #f2f3f5);
  font-size: 12px;
}

.structured-object__title,
.structured-list-object__meta {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: 4px;
  font-weight: 600;
}

.structured-list-object__meta > span:first-child,
.structured-object__title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.structured-fields {
  display: flex;
  flex-direction: column;
  gap: 0;
  padding: 2px 8px;
}

.structured-field {
  display: grid;
  grid-template-columns: minmax(92px, 34%) minmax(0, 1fr);
  align-items: center;
  min-width: 0;
  min-height: 34px;
  gap: 8px;
  padding: 4px 0;
  border-bottom: 1px solid var(--color-border-2, #e5e6eb);
}

.structured-field:last-child {
  border-bottom: 0;
}

.structured-field__label {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: 2px;
  font-size: 12px;
}

.structured-field__name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.structured-field__control {
  min-width: 0;
}

.structured-type-tag {
  flex: 0 0 auto;
  padding: 2px 5px;
  border-radius: 4px;
  background: rgb(22 93 255 / 9%);
  color: rgb(22 93 255);
  font-size: 10px;
  font-weight: 500;
  line-height: 16px;
  white-space: nowrap;
}

.structured-type-tag--muted {
  margin-left: auto;
  background: var(--color-fill-3, #e5e6eb);
  color: var(--color-text-3, #86909c);
}

.structured-required {
  color: #f53f3f;
}

.structured-list-count {
  min-width: 18px;
  padding: 1px 5px;
  border-radius: 9px;
  background: var(--color-fill-3, #e5e6eb);
  color: var(--color-text-3, #86909c);
  font-size: 10px;
  font-weight: 500;
  line-height: 16px;
  text-align: center;
}

.structured-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  padding: 12px 8px;
  color: var(--color-text-3, #86909c);
  font-size: 11px;
  line-height: 18px;
}

.structured-empty--list {
  text-align: center;
}

.structured-empty__title {
  color: var(--color-text-2, #4e5969);
  font-size: 12px;
  font-weight: 500;
}

.structured-empty__action {
  color: rgb(var(--primary-6));
}

.structured-empty__hint {
  color: var(--color-text-3, #86909c);
  font-size: 11px;
}

.structured-list-items {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 4px;
}

.structured-list-item {
  min-width: 0;
  overflow: hidden;
  border: 1px solid var(--color-border-2, #e5e6eb);
  border-radius: 5px;
  background: var(--color-bg-2, #fff);
}

.structured-list-item__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 24px;
  padding: 2px 6px;
  color: var(--color-text-3, #86909c);
  font-size: 11px;
}

.structured-icon-button {
  width: 22px;
  height: 22px;
  padding: 0;
}

.structured-value-editor :deep(.arco-input-wrapper),
.structured-value-editor :deep(.arco-select-view),
.structured-value-editor :deep(.arco-input-number),
.structured-value-editor :deep(.arco-picker),
.structured-value-editor :deep(.arco-textarea-wrapper),
.structured-value-editor :deep(.arco-input-tag) {
  min-height: 28px;
  border-radius: 5px;
}

.structured-value-editor :deep(.arco-textarea-wrapper) {
  min-height: 34px;
}

@media (max-width: 420px) {
  .structured-field {
    grid-template-columns: minmax(76px, 30%) minmax(0, 1fr);
    gap: 5px;
  }

  .structured-type-tag--muted {
    display: none;
  }
}

/* 调试输入使用单层字段流，Object 只负责承载字段，不再生成嵌套表格。 */
.structured-record {
  width: 100%;
  min-width: 0;
}

.structured-record--nested {
  border: 0;
  margin-left: 10px;
  width: calc(100% - 10px);
}

.structured-record__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 28px;
  gap: 8px;
  padding: 2px 0;
}

.structured-record__title,
.structured-record__actions {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: 4px;
}

.structured-record__title {
  color: var(--color-text-2, #4e5969);
  font-size: 12px;
  font-weight: 600;
}

.structured-mode-button {
  padding: 0 5px;
  color: var(--color-text-3, #86909c);
  font-size: 11px;
}

.structured-flat-fields {
  min-width: 0;
  margin-left: 12px;
  width: calc(100% - 12px);
}

.structured-flat-field {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  min-width: 0;
  gap: 3px;
  padding: 8px 0;
  border-bottom: 0;
}

.structured-flat-field__head {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: 4px;
  color: var(--color-text-2, #4e5969);
  font-size: 13px;
  line-height: 20px;
}

.structured-flat-field__name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.structured-flat-field__description {
  color: var(--color-text-3, #86909c);
  font-size: 11px;
  line-height: 17px;
}

.structured-flat-field__control {
  width: 100%;
  min-width: 0;
}

.structured-generic-fields {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 6px 0;
  margin-left: 12px;
  width: calc(100% - 12px);
}

.structured-generic-field {
  display: grid;
  grid-template-columns: minmax(92px, 0.7fr) minmax(0, 1fr) 22px;
  align-items: center;
  min-width: 0;
  gap: 5px;
}

.structured-generic-field__name,
.structured-generic-field__value {
  min-width: 0;
}

.structured-generic-fields__add {
  align-self: flex-start;
  padding: 0 4px;
  color: rgb(var(--primary-6));
  font-size: 11px;
}

.structured-json-input {
  padding: 6px 0;
}

.structured-list-items {
  padding: 0;
  gap: 0;
  margin-left: 10px;
  width: calc(100% - 10px);
}

.structured-list-item {
  overflow: visible;
  border: 0;
  padding-bottom: 8px;
  margin-bottom: 8px;
  border-radius: 0;
  background: transparent;
}

.structured-list-item:last-child {
  padding-bottom: 0;
  margin-bottom: 0;
}

.structured-list-item__header {
  min-height: 26px;
  padding: 2px 0;
}

.structured-list-item > .structured-value-editor {
  padding-bottom: 6px;
}

.structured-list-add {
  align-self: flex-start;
  margin-top: 8px;
  color: rgb(var(--primary-6));
}
</style>
