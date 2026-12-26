<template>
  <div class="variable-batch-actions">
    <WorkflowHoverHint :content="addLabel">
      <a-button type="text" size="mini" class="variable-batch-actions__add" @click="openAdd">
        <template #icon><icon-plus /></template>
        <span class="variable-batch-actions__label">{{ addLabel }}</span>
      </a-button>
    </WorkflowHoverHint>
    <a-button
      v-if="fields.length"
      type="text"
      size="mini"
      class="variable-batch-actions__edit"
      @click="openBatch"
    >
      <template #icon><icon-edit /></template>
      <span>{{ batchLabel }}</span>
    </a-button>

    <a-modal
      v-model:visible="visible"
      :title="dialogTitle"
      :width="720"
      :ok-text="saveLabel"
      :cancel-text="cancelLabel"
      unmount-on-close
      @before-ok="save"
      @cancel="close"
    >
      <div class="variable-batch-editor">
        <div class="variable-batch-editor__toolbar">
          <div class="variable-batch-editor__mode-tabs" role="tablist">
            <button
              type="button"
              :class="{ 'is-active': editorView === 'fields' }"
              @click="setEditorView('fields')"
            >
              字段配置
            </button>
            <button
              type="button"
              :class="{ 'is-active': editorView === 'json' }"
              @click="setEditorView('json')"
            >
              JSON
            </button>
          </div>
          <span class="variable-batch-editor__hint">{{ dialogHint }}</span>
        </div>

        <template v-if="editorView === 'fields'">
          <a-tabs v-model:active-key="activeKey" type="rounded" class="variable-batch-editor__tabs">
            <a-tab-pane v-for="(field, index) in draftFields" :key="tabKey(index)">
              <template #title>
                <span class="variable-batch-editor__tab-title">
                  {{ field[nameField] || `字段 ${index + 1}` }}
                </span>
              </template>
              <div class="variable-batch-editor__field-panel">
                <div class="variable-batch-editor__field-heading">
                  <span>{{ field[nameField] || `字段 ${index + 1}` }}</span>
                  <a-button
                    v-if="draftFields.length > 1 || mode === 'batch'"
                    type="text"
                    status="danger"
                    size="mini"
                    @click="removeField(index)"
                  >
                    <template #icon><icon-minus-circle /></template>
                    删除字段
                  </a-button>
                </div>

                <div class="variable-batch-editor__grid">
                  <label>变量名称</label>
                  <a-input v-model="field[nameField]" placeholder="输入字段名称" />

                  <label>字段类型</label>
                  <div v-if="isReferenceField(field)" class="variable-batch-editor__inferred">
                    <a-tag color="arcoblue">{{ typeText(field) }}</a-tag>
                    <span>类型随引用变量自动继承</span>
                  </div>
                  <VariableTypePicker
                    v-else
                    :model-value="String(field[typeField] || '')"
                    :options="typeOptions"
                    @update:model-value="updateFieldType(field, $event)"
                  />

                  <template v-if="supportsDescription">
                    <label>说明</label>
                    <a-input v-model="field.description" placeholder="补充字段说明（可选）" />
                  </template>

                  <template v-if="isReferenceVariant">
                    <label>来源</label>
                    <VariableSourceAction
                      v-if="variant !== 'reference-only'"
                      :mode="fieldMode(field)"
                      literal-label="常量"
                      reference-label="变量"
                      @change="setFieldMode(field, $event)"
                    />
                  </template>

                  <label>{{ isReferenceVariant ? '值 / 引用' : '默认值' }}</label>
                  <a-tree-select
                    v-if="isReferenceField(field)"
                    v-model="field[refField]"
                    allow-search
                    allow-clear
                    :fallback-option="true"
                    :tree-props="{ defaultExpandSelected: true, autoExpandParent: true }"
                    :data="referenceTreeOptions"
                    placeholder="选择上游变量"
                    @update:model-value="updateReference(field, $event)"
                    @change="handleReferenceChange"
                    @popup-visible-change="handleReferencePopup(field, $event)"
                  />
                  <BooleanValueSelect
                    v-else-if="isBoolean(field)"
                    v-model="field[literalField]"
                    class="variable-batch-editor__control"
                  />
                  <a-textarea
                    v-else-if="isText(field)"
                    v-model="field[literalField]"
                    class="variable-batch-editor__control"
                    :auto-size="{ minRows: 3, maxRows: 8 }"
                    placeholder="输入文本"
                  />
                  <DateValuePicker
                    v-else-if="isDate(field)"
                    :model-value="field[literalField]"
                    :type="dateType(field)"
                    class="variable-batch-editor__control"
                    @update:model-value="field[literalField] = $event"
                  />
                  <a-input-number
                    v-else-if="isNumber(field)"
                    v-model="field[literalField]"
                    :precision="String(field[typeField]).toLowerCase() === 'int' ? 0 : undefined"
                  />
                  <a-textarea
                    v-else-if="isJson(field)"
                    v-model="field[literalField]"
                    :auto-size="{ minRows: 3, maxRows: 8 }"
                    placeholder="{} 或 []"
                  />
                  <a-input v-else v-model="field[literalField]" placeholder="输入常量" />

                  <template v-if="supportsRequired">
                    <label>必填</label>
                    <a-checkbox v-model="field[requiredField]">必填</a-checkbox>
                  </template>
                </div>
                <slot name="field-extra" :field="field" :index="index" />
              </div>
            </a-tab-pane>
            <template #extra>
              <a-button
                type="text"
                size="mini"
                class="variable-batch-editor__add-tab"
                @click="addField"
              >
                <template #icon><icon-plus /></template>
                添加输入
              </a-button>
            </template>
          </a-tabs>
        </template>

        <div v-else class="variable-batch-editor__json-panel">
          <div class="variable-batch-editor__json-copy">
            <span>JSON 顶层必须是字段数组，可粘贴现有配置后导入。</span>
            <a-button type="text" size="mini" @click="formatJson">格式化</a-button>
          </div>
          <a-textarea
            v-model="jsonDraft"
            :auto-size="{ minRows: 12, maxRows: 22 }"
            spellcheck="false"
            placeholder='[{"name":"user_id","type":"string"}]'
          />
          <div v-if="jsonError" class="variable-batch-editor__json-error">{{ jsonError }}</div>
        </div>
      </div>
    </a-modal>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { cloneDeep } from 'lodash'
import { Message } from '@arco-design/web-vue'
import WorkflowHoverHint from './WorkflowHoverHint.vue'
import VariableTypePicker from './VariableTypePicker.vue'
import VariableSourceAction from './VariableSourceAction.vue'
import BooleanValueSelect from './BooleanValueSelect.vue'
import DateValuePicker from './DateValuePicker.vue'
import { getVariableTypeLabel, normalizeReferenceTreeOptions } from '@/utils/helper'

type EditorVariant = 'binding' | 'declaration' | 'reference-only'

const props = withDefaults(
  defineProps<{
    fields: Record<string, any>[]
    typeOptions?: Record<string, any>[]
    referenceOptions?: any[]
    variant?: EditorVariant
    nameField?: string
    typeField?: string
    modeField?: string
    literalField?: string
    refField?: string
    requiredField?: string
    fieldTemplate?: Record<string, any>
    addLabel?: string
    batchLabel?: string
  }>(),
  {
    typeOptions: () => [
      { label: 'String', value: 'string' },
      { label: 'Text', value: 'text' },
      { label: 'Int', value: 'int' },
      { label: 'Float', value: 'float' },
      { label: 'Boolean', value: 'boolean' },
      { label: 'JSON', value: 'json' },
      { label: 'Object', value: 'object' },
      { label: 'List String', value: 'list[string]' },
    ],
    referenceOptions: () => [],
    variant: 'binding',
    nameField: 'name',
    typeField: 'type',
    modeField: 'valueType',
    literalField: 'content',
    refField: 'ref',
    requiredField: 'required',
    fieldTemplate: () => ({ name: '', type: 'string', content: '', ref: '' }),
    addLabel: '添加输入',
    batchLabel: '批量编辑',
  },
)

const emit = defineEmits<{ (event: 'update:fields', value: Record<string, any>[]): void }>()
const visible = ref(false)
const mode = ref<'add' | 'batch'>('add')
const editorView = ref<'fields' | 'json'>('fields')
const draftFields = ref<Record<string, any>[]>([])
const activeKey = ref('field-0')
const jsonDraft = ref('[]')
const jsonError = ref('')
const referenceTreeOptions = computed(() =>
  normalizeReferenceTreeOptions(props.referenceOptions || []),
)

const isReferenceVariant = computed(() => props.variant !== 'declaration')
const supportsDescription = computed(
  () => props.variant === 'declaration' || props.fields.some((field) => 'description' in field),
)
const supportsRequired = computed(
  () =>
    props.variant === 'declaration' || props.fields.some((field) => props.requiredField in field),
)
const dialogTitle = computed(() => (mode.value === 'add' ? '添加输入' : '批量编辑输入'))
const dialogHint = computed(() =>
  mode.value === 'add' ? '一次配置多个字段，字段名会显示在上方 Tab。' : '修改后一次保存全部字段。',
)
const saveLabel = '保存'
const cancelLabel = '取消'
const tabKey = (index: number) => `field-${index}`
const fieldMode = (field: Record<string, any>) => {
  if (props.variant === 'reference-only') return 'ref'
  if (props.modeField === props.typeField) return field.type === 'ref' ? 'ref' : 'literal'
  return field[props.modeField] === 'ref' ? 'ref' : 'literal'
}
const isReferenceField = (field: Record<string, any>) =>
  isReferenceVariant.value && fieldMode(field) === 'ref'
const effectiveType = (field: Record<string, any>) => {
  const rawType = String(field[props.typeField] || '')
  if (rawType === 'ref') return String(field.original_type || field.variableType || 'string')
  return rawType || String(field.original_type || 'string')
}
const typeText = (field: Record<string, any>) => {
  const type = effectiveType(field)
  const option = props.typeOptions.find((item) => String(item.value) === type)
  return getVariableTypeLabel(type, option?.label)
}
const isBoolean = (field: Record<string, any>) => effectiveType(field).toLowerCase() === 'boolean'
const isText = (field: Record<string, any>) =>
  ['text', 'textarea'].includes(effectiveType(field).toLowerCase())
const isDate = (field: Record<string, any>) =>
  ['date', 'datetime'].includes(effectiveType(field).toLowerCase())
const dateType = (field: Record<string, any>): 'date' | 'datetime' =>
  effectiveType(field).toLowerCase() === 'datetime' ? 'datetime' : 'date'
const normalizeBoolean = (value: unknown) => value === true || value === 'true'
const normalizeBooleanFields = (fields: Record<string, any>[]) =>
  fields.map((field) => {
    if (field && typeof field === 'object' && isBoolean(field)) {
      field[props.literalField] = normalizeBoolean(field[props.literalField])
    }
    return field
  })
const isNumber = (field: Record<string, any>) =>
  ['int', 'float', 'number'].includes(effectiveType(field).toLowerCase())
const isJson = (field: Record<string, any>) => {
  const type = effectiveType(field).toLowerCase()
  return ['json', 'map', 'object', 'file'].includes(type) || type.startsWith('list[')
}
const referenceLeaf = (value: string) => {
  const visit = (items: any[]): any => {
    for (const item of items) {
      if (String(item?.value || '') === value) return item
      const children = item?.children || item?.options
      if (Array.isArray(children)) {
        const found = visit(children)
        if (found) return found
      }
    }
    return undefined
  }
  return visit(props.referenceOptions || [])
}

const createField = () => {
  const field = cloneDeep(props.fieldTemplate)
  if (props.variant === 'declaration') {
    field[props.nameField] = ''
    field[props.typeField] = field[props.typeField] || 'string'
    field.description = field.description || ''
    field[props.requiredField] = field[props.requiredField] ?? true
    field.default_content = field.default_content ?? ''
    field[props.literalField] = field[props.literalField] ?? ''
    field.properties = field.properties || {}
  } else {
    field[props.nameField] = field[props.nameField] || ''
    field[props.typeField] = field[props.typeField] || 'string'
    field[props.literalField] = field[props.literalField] ?? ''
    field[props.refField] = field[props.refField] || ''
    if (props.variant === 'reference-only') {
      if (props.modeField === props.typeField) field[props.typeField] = 'ref'
      else field[props.modeField] = 'ref'
    } else if (props.referenceOptions.length) {
      if (props.modeField === props.typeField) field[props.typeField] = 'ref'
      else field[props.modeField] = 'ref'
    }
  }
  return field
}
const normalizeForJson = (fields: Record<string, any>[]) =>
  cloneDeep(fields).map((field) => {
    if (
      props.variant === 'declaration' &&
      field.default_content !== undefined &&
      typeof field.default_content === 'string' &&
      isJson(field)
    ) {
      try {
        field.default_content = JSON.parse(field.default_content)
      } catch {
        /* keep invalid text */
      }
    }
    return field
  })
const serializeFields = (fields: Record<string, any>[]) =>
  JSON.stringify(normalizeForJson(fields), null, 2)
const parseJsonFields = (raw: string): Record<string, any>[] => {
  const parsed = JSON.parse(raw)
  if (!Array.isArray(parsed)) throw new Error('JSON 顶层必须是数组')
  return normalizeBooleanFields(parsed)
}
watch(
  draftFields,
  (fields) => {
    if (editorView.value !== 'fields') return
    jsonDraft.value = serializeFields(fields)
    jsonError.value = ''
  },
  { deep: true },
)
watch(jsonDraft, (raw) => {
  if (editorView.value !== 'json') return
  try {
    draftFields.value = parseJsonFields(raw)
    jsonError.value = ''
  } catch (error: any) {
    jsonError.value = error?.message || 'JSON 格式不正确'
  }
})
const syncJsonFromFields = () => {
  jsonDraft.value = serializeFields(draftFields.value)
  jsonError.value = ''
}
const syncFieldsFromJson = () => {
  try {
    draftFields.value = parseJsonFields(jsonDraft.value)
    jsonError.value = ''
    return true
  } catch (error: any) {
    jsonError.value = error?.message || 'JSON 格式不正确'
    return false
  }
}
const setEditorView = (nextView: 'fields' | 'json') => {
  if (nextView === editorView.value) return
  if (nextView === 'json') {
    syncJsonFromFields()
    editorView.value = 'json'
    return
  }
  if (syncFieldsFromJson()) editorView.value = 'fields'
}
const openAdd = () => {
  mode.value = 'add'
  editorView.value = 'fields'
  draftFields.value = normalizeBooleanFields([createField()])
  activeKey.value = tabKey(0)
  syncJsonFromFields()
  visible.value = true
}
const openBatch = () => {
  mode.value = 'batch'
  editorView.value = 'fields'
  draftFields.value = normalizeBooleanFields(cloneDeep(props.fields))
  activeKey.value = tabKey(0)
  syncJsonFromFields()
  visible.value = true
}
const addField = () => {
  draftFields.value.push(createField())
  activeKey.value = tabKey(draftFields.value.length - 1)
}
const removeField = (index: number) => {
  draftFields.value.splice(index, 1)
  if (!draftFields.value.length) addField()
  activeKey.value = tabKey(Math.min(index, draftFields.value.length - 1))
}
const setFieldMode = (field: Record<string, any>, nextMode: 'literal' | 'ref') => {
  if (props.modeField === props.typeField)
    field.type = nextMode === 'ref' ? 'ref' : field.original_type || 'string'
  else field[props.modeField] = nextMode
  if (nextMode === 'ref') updateReference(field, field[props.refField])
}
const updateReference = (field: Record<string, any>, value: any) => {
  field[props.refField] =
    value && typeof value === 'object' && 'value' in value
      ? String((value as { value?: unknown }).value || '')
      : String(value || '')
  const leaf = referenceLeaf(field[props.refField])
  const inferred = leaf?.type || leaf?.variableType
  if (inferred) {
    if (props.modeField === props.typeField) field.original_type = inferred
    else field[props.typeField] = inferred
  }
}

const handleReferencePopup = (field: Record<string, any>, visible: boolean) => {
  if (visible) void locateReferenceOption(field[props.refField])
}
const handleReferenceChange = (value: unknown) => {
  void locateReferenceOption(value)
}

const locateReferenceOption = async (value: unknown) => {
  const reference =
    value && typeof value === 'object' && 'value' in value
      ? String((value as { value?: unknown }).value || '')
      : String(value || '')
  if (!reference || typeof document === 'undefined') return

  await nextTick()
  const findOption = () =>
    Array.from(document.querySelectorAll<HTMLElement>('.arco-tree-node[data-key]')).find(
      (element) => element.dataset.key === reference,
    )
  let option = findOption()
  if (!option && typeof requestAnimationFrame === 'function') {
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))
    option = findOption()
  }
  if (!option) return

  option.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' })
  option.classList.add('workflow-reference-option-current')
  window.setTimeout(() => option?.classList.remove('workflow-reference-option-current'), 1200)
}
const resetDefault = (field: Record<string, any>, value?: string | number | boolean) => {
  const type = String(value ?? field[props.typeField] ?? 'string').toLowerCase()
  if (type === 'boolean') field[props.literalField] = false
  else if (type === 'int' || type === 'float') field[props.literalField] = 0
  else if (type.startsWith('list[')) field[props.literalField] = '[]'
  else if (['json', 'map', 'object', 'file'].includes(type)) field[props.literalField] = '{}'
  else field[props.literalField] = ''
  if (props.variant === 'declaration') field.default_content = field[props.literalField]
}
const updateFieldType = (field: Record<string, any>, value: string | number | boolean) => {
  field[props.typeField] = String(value)
  resetDefault(field, value)
}
const formatJson = () => {
  try {
    const parsed = parseJsonFields(jsonDraft.value)
    jsonDraft.value = JSON.stringify(parsed, null, 2)
    draftFields.value = parsed
    jsonError.value = ''
  } catch (error: any) {
    jsonError.value = error?.message || 'JSON 格式不正确'
  }
}
const save = (done?: (closed?: boolean) => void) => {
  let nextFields = cloneDeep(draftFields.value)
  if (editorView.value === 'json') {
    if (!syncFieldsFromJson()) {
      Message.error(jsonError.value)
      done?.(false)
      return
    }
    nextFields = cloneDeep(draftFields.value)
  }
  if (props.variant === 'declaration') {
    nextFields = nextFields.map((field) => ({
      ...field,
      [props.literalField]: field.default_content ?? field[props.literalField] ?? '',
    }))
  }
  // “添加输入”只编辑本次新增的字段，保存时必须追加到已有字段；
  // “批量编辑”才用当前草稿完整替换已有字段。
  const fields =
    mode.value === 'add' ? [...cloneDeep(props.fields), ...nextFields] : nextFields
  emit('update:fields', fields)
  visible.value = false
  done?.(true)
}
const close = () => {
  visible.value = false
}
</script>

<style scoped>
.variable-batch-actions {
  display: inline-flex;
  align-items: center;
  gap: 2px;
}
.variable-batch-actions__add,
.variable-batch-actions__edit {
  color: var(--color-text-2);
}
.variable-batch-actions__label {
  margin-left: 3px;
}
.variable-batch-editor {
  min-height: 360px;
}
.variable-batch-editor__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.variable-batch-editor__mode-tabs {
  display: inline-flex;
  padding: 3px;
  border-radius: 8px;
  background: var(--color-fill-2);
}
.variable-batch-editor__mode-tabs button {
  border: 0;
  border-radius: 6px;
  padding: 5px 14px;
  color: var(--color-text-3);
  background: transparent;
  cursor: pointer;
  font-size: 12px;
}
.variable-batch-editor__mode-tabs button.is-active {
  color: rgb(var(--primary-6));
  background: var(--color-bg-2);
  box-shadow: 0 1px 3px rgba(31, 35, 41, 0.12);
}
.variable-batch-editor__hint,
.variable-batch-editor__json-copy {
  color: var(--color-text-3);
  font-size: 12px;
}
.variable-batch-editor__tabs {
  min-height: 300px;
}
.variable-batch-editor__tab-title {
  max-width: 130px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.variable-batch-editor__field-panel {
  padding: 14px 4px 4px;
}
.variable-batch-editor__field-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  color: var(--color-text-1);
  font-size: 14px;
  font-weight: 600;
}
.variable-batch-editor__grid {
  display: grid;
  grid-template-columns: 82px minmax(0, 1fr);
  align-items: center;
  gap: 10px 12px;
}
.variable-batch-editor__grid > label {
  color: var(--color-text-2);
  font-size: 12px;
}
.variable-batch-editor__grid .arco-input-wrapper,
.variable-batch-editor__grid .arco-select,
.variable-batch-editor__grid .arco-textarea-wrapper,
.variable-batch-editor__grid .arco-tree-select {
  width: 100%;
}
.variable-batch-editor__inferred {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 32px;
  color: var(--color-text-3);
  font-size: 11px;
}
.variable-batch-editor__add-tab {
  color: rgb(var(--primary-6));
}
.variable-batch-editor__json-panel {
  padding-top: 8px;
}
.variable-batch-editor__json-copy {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}
.variable-batch-editor__json-error {
  margin-top: 7px;
  color: rgb(var(--danger-6));
  font-size: 12px;
}
@media (max-width: 560px) {
  .variable-batch-editor__toolbar {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
