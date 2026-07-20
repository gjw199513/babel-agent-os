<template>
  <div
    class="compact-variable-row"
    :class="[
      `compact-variable-row--${variant}`,
      { 'compact-variable-row--with-drag': showDrag, 'compact-variable-row--modal': isModalMode },
    ]"
  >
    <div class="compact-variable-line">
      <button
        v-if="showDrag"
        type="button"
        class="compact-variable-drag"
        draggable="true"
        aria-label="拖动排序"
        @dragstart="$emit('drag-start')"
        @dragend="$emit('drag-end')"
      >
        <icon-drag-dot-vertical :size="14" />
      </button>

      <slot name="prefix" :model="modelValue" />

      <template v-if="isModalMode">
        <div class="compact-variable-summary-name" :title="summaryName">
          <span class="compact-variable-summary-name__primary">{{ summaryName }}</span>
          <span v-if="summaryDescription" class="compact-variable-summary-name__secondary">
            · {{ summaryDescription }}
          </span>
        </div>
        <a-tag size="small" color="arcoblue" class="compact-variable-type-tag">
          {{ typeLabel }}
        </a-tag>
        <span v-if="showRequired" class="compact-variable-required-mark">
          {{ modelValue[requiredField] ? '必填' : '选填' }}
        </span>
        <div v-if="showValue" class="compact-variable-summary-value" :title="summaryValue">
          {{ summaryValue }}
        </div>
      </template>

      <template v-else>
        <a-input
          v-if="editableName"
          :model-value="modelValue[nameField] || ''"
          size="mini"
          class="compact-variable-name"
          :placeholder="namePlaceholder"
          @update:model-value="updateField(nameField, $event)"
        />
        <div v-else class="compact-variable-label" :title="String(modelValue[nameField] || '')">
          {{ modelValue[nameField] || '未命名变量' }}
        </div>

        <div v-if="showType" class="compact-variable-type-shell">
          <VariableTypePicker
            :model-value="typeSelection"
            class="compact-variable-type"
            :options="typeOptions"
            @update:model-value="updateType"
          />
        </div>
        <a-tag v-else size="small" color="arcoblue" class="compact-variable-type-tag">
          {{ typeSelection }}
        </a-tag>

        <a-checkbox
          v-if="showRequired"
          :model-value="Boolean(modelValue[requiredField])"
          class="compact-variable-required"
          aria-label="必填"
          @update:model-value="updateField(requiredField, $event)"
        />
      </template>

      <VariableSourceAction
        v-if="!isModalMode && showValue && showMode && variant !== 'reference-only'"
        :mode="mode"
        :literal-label="i18n.global.t('workflowVariableRow.literal')"
        :reference-label="i18n.global.t('workflowVariableRow.reference')"
        @click.stop
        @change="toggleMode"
      />
      <div v-if="!isModalMode && showValue" class="compact-variable-value-shell">
        <a-tree-select
          v-if="mode === 'ref'"
          :model-value="modelValue[refField] || ''"
          size="mini"
          class="compact-variable-value"
          allow-search
          allow-clear
          :fallback-option="true"
          :tree-props="{ defaultExpandSelected: true, autoExpandParent: true }"
          :placeholder="i18n.global.t('workflowVariableRow.referencePlaceholder')"
          :data="referenceTreeOptions"
          @update:model-value="updateInlineReference"
          @change="handleInlineReferenceChange"
          @popup-visible-change="handleInlineReferencePopup"
        />
        <button
          v-else-if="isStructuredType"
          type="button"
          class="compact-variable-value compact-variable-summary"
          :title="structuredSummary"
          @click="structuredExpanded = !structuredExpanded"
        >
          <span>{{ structuredSummary }}</span>
          <icon-down :class="{ 'is-expanded': structuredExpanded }" />
        </button>
        <button
          v-else-if="isJsonType"
          type="button"
          class="compact-variable-value compact-variable-summary"
          :title="jsonSummary"
          @click="jsonExpanded = !jsonExpanded"
        >
          <span>{{ jsonSummary }}</span>
          <icon-down :class="{ 'is-expanded': jsonExpanded }" />
        </button>
        <a-textarea
          v-else-if="isTextType"
          :model-value="modelValue[literalField] ?? ''"
          size="mini"
          class="compact-variable-value compact-variable-text"
          :auto-size="{ minRows: 2, maxRows: 4 }"
          placeholder="输入文本"
          @update:model-value="updateField(literalField, $event)"
        />
        <DateValuePicker
          v-else-if="isDateType"
          :model-value="modelValue[literalField]"
          :type="dateType"
          size="mini"
          class="compact-variable-value compact-variable-date"
          @update:model-value="updateField(literalField, $event)"
        />
        <a-switch
          v-else-if="isBooleanType"
          :model-value="Boolean(modelValue[literalField])"
          size="small"
          class="compact-variable-boolean"
          @update:model-value="updateField(literalField, $event)"
        />
        <a-input-tag
          v-else-if="isListType"
          :model-value="Array.isArray(modelValue[literalField]) ? modelValue[literalField] : []"
          size="mini"
          class="compact-variable-value"
          placeholder="输入后回车"
          @update:model-value="updateField(literalField, $event)"
        />
        <a-input-number
          v-else-if="isNumberType"
          :model-value="modelValue[literalField]"
          size="mini"
          class="compact-variable-value"
          :precision="typeSelection === 'int' ? 0 : undefined"
          @update:model-value="updateField(literalField, $event)"
        />
        <a-input
          v-else
          :model-value="modelValue[literalField] ?? ''"
          size="mini"
          class="compact-variable-value"
          :placeholder="i18n.global.t('workflowVariableRow.valuePlaceholder')"
          @update:model-value="updateField(literalField, $event)"
        />
      </div>

      <WorkflowHoverHint
        v-if="isModalMode"
        :content="i18n.global.t('workflowVariableRow.edit')"
        class="compact-variable-action-shell compact-variable-action-shell--edit"
      >
        <a-button
          type="text"
          size="mini"
          html-type="button"
          class="compact-variable-action compact-variable-edit"
          :aria-label="i18n.global.t('workflowVariableRow.edit')"
          @click.stop="openEditor"
        >
          <template #icon><icon-edit /></template>
        </a-button>
      </WorkflowHoverHint>

      <WorkflowHoverHint
        v-if="!isModalMode && showDetailToggle"
        :content="detailHint"
        class="compact-variable-action-shell compact-variable-action-shell--detail"
      >
        <a-button
          type="text"
          size="mini"
          html-type="button"
          class="compact-variable-action"
          :aria-label="detailHint"
          @click.stop="$emit('toggle-detail')"
        >
          <template #icon><icon-expand :class="{ 'is-expanded': detailExpanded }" /></template>
        </a-button>
      </WorkflowHoverHint>
      <WorkflowHoverHint
        v-if="!isModalMode && showSchemaToggle && isSchemaObjectType"
        content="编辑对象属性"
        class="compact-variable-action-shell compact-variable-action-shell--schema"
      >
        <a-button
          type="text"
          size="mini"
          html-type="button"
          class="compact-variable-action"
          :aria-label="schemaExpanded ? '收起对象属性' : '编辑对象属性'"
          @click.stop="$emit('toggle-schema')"
        >
          <template #icon><icon-branch :class="{ 'is-expanded': schemaExpanded }" /></template>
        </a-button>
      </WorkflowHoverHint>
      <slot name="actions" :model="modelValue" />
      <WorkflowHoverHint
        v-if="showDelete"
        content="删除"
        class="compact-variable-action-shell compact-variable-action-shell--delete"
      >
        <a-button
          type="text"
          size="mini"
          status="danger"
          html-type="button"
          class="compact-variable-action compact-variable-delete"
          aria-label="删除"
          @click.stop="$emit('remove')"
        >
          <template #icon><icon-minus-circle /></template>
        </a-button>
      </WorkflowHoverHint>
    </div>

    <div
      v-if="jsonExpanded && showValue && mode === 'literal' && isJsonType"
      class="compact-variable-expanded"
    >
      <a-textarea
        v-model="jsonDraft"
        size="mini"
        :auto-size="{ minRows: 2, maxRows: 6 }"
        placeholder="JSON"
        @blur="commitJson"
      />
    </div>
    <div
      v-if="structuredExpanded && showValue && mode === 'literal' && isStructuredType"
      class="compact-variable-expanded"
    >
      <StructuredValueEditor
        :field="modelValue"
        :model-value="modelValue[literalField]"
        class="compact-variable-structured"
        @update:model-value="updateField(literalField, $event)"
      />
    </div>
    <slot v-if="!isModalMode" name="detail" :model="modelValue" />
    <slot v-if="!isModalMode" name="schema" :model="modelValue" />
  </div>

  <a-modal
    v-model:visible="editorVisible"
    :title="editorTitle"
    :width="420"
    :ok-text="i18n.global.t('workflowVariableRow.save')"
    :cancel-text="i18n.global.t('workflowVariableRow.cancel')"
    @before-ok="saveEditor"
    @cancel="cancelEditor"
  >
    <div class="compact-variable-editor">
      <template v-if="variant === 'declaration'">
        <label class="compact-variable-editor__label">{{
          i18n.global.t('workflowVariableRow.type')
        }}</label>
        <VariableTypePicker
          :model-value="String(editorDraft[typeField] || '')"
          class="compact-variable-editor__control"
          :options="typeOptions"
          @update:model-value="updateEditorType"
        />
        <label class="compact-variable-editor__label">{{
          i18n.global.t('workflowVariableRow.name')
        }}</label>
        <a-input
          v-model="editorDraft[nameField]"
          class="compact-variable-editor__control"
          :placeholder="namePlaceholder"
        />
        <label class="compact-variable-editor__label">{{
          i18n.global.t('workflowVariableRow.description')
        }}</label>
        <a-input
          v-model="editorDraft.description"
          class="compact-variable-editor__control"
          :placeholder="i18n.global.t('workflowVariableRow.descriptionPlaceholder')"
        />
        <slot name="modal-extra" :model="editorDraft" />
        <label class="compact-variable-editor__label">{{
          i18n.global.t('workflowVariableRow.defaultValue')
        }}</label>
        <BooleanValueSelect
          v-if="isBooleanEditorType"
          v-model="editorDraft[defaultEditorField]"
          class="compact-variable-editor__control"
        />
        <a-textarea
          v-else-if="isTextEditorType"
          v-model="editorDraft[defaultEditorField]"
          class="compact-variable-editor__control"
          :auto-size="{ minRows: 3, maxRows: 8 }"
          placeholder="输入文本"
        />
        <DateValuePicker
          v-else-if="isDateEditorType"
          :model-value="editorDraft[defaultEditorField]"
          :type="dateEditorType"
          class="compact-variable-editor__control"
          @update:model-value="editorDraft[defaultEditorField] = $event"
        />
        <a-input-number
          v-else-if="isNumberEditorType"
          v-model="editorDraft[defaultEditorField]"
          class="compact-variable-editor__control"
          :precision="typeSelectionForEditor === 'int' ? 0 : undefined"
        />
        <div v-else-if="isStructuredEditorType" class="compact-variable-structured-default">
          <button
            type="button"
            class="compact-variable-structured-default__toggle"
            :aria-expanded="structuredDefaultExpanded"
            @click="structuredDefaultExpanded = !structuredDefaultExpanded"
          >
            <span class="compact-variable-structured-default__label">对象默认值</span>
            <span class="compact-variable-structured-default__summary">
              {{ structuredDefaultSummary }}
            </span>
            <icon-down
              :class="{ 'is-expanded': structuredDefaultExpanded }"
              class="compact-variable-structured-default__icon"
            />
          </button>
          <StructuredValueEditor
            v-if="structuredDefaultExpanded"
            :field="editorDraft"
            :model-value="structuredEditorValue"
            class="compact-variable-editor__control"
            @update:model-value="updateStructuredEditorValue"
          />
        </div>
        <a-textarea
          v-else-if="isJsonEditorType"
          v-model="editorDraft[defaultEditorField]"
          class="compact-variable-editor__control"
          :auto-size="{ minRows: 2, maxRows: 5 }"
          placeholder="JSON"
        />
        <a-input
          v-else
          v-model="editorDraft[defaultEditorField]"
          class="compact-variable-editor__control"
          :placeholder="i18n.global.t('workflowVariableRow.defaultPlaceholder')"
        />
        <a-checkbox v-model="editorDraft[requiredField]">
          {{ i18n.global.t('workflowVariableRow.required') }}
        </a-checkbox>
      </template>

      <template v-else>
        <VariableSourceAction
          v-if="variant !== 'reference-only'"
          :mode="editorMode"
          :literal-label="i18n.global.t('workflowVariableRow.literal')"
          :reference-label="i18n.global.t('workflowVariableRow.reference')"
          @change="setEditorMode"
        />
        <label class="compact-variable-editor__label">{{
          i18n.global.t('workflowVariableRow.type')
        }}</label>
        <div v-if="editorMode === 'ref'" class="compact-variable-editor__inferred-type">
          <a-tag color="arcoblue">{{ editorTypeLabel }}</a-tag>
          <span>{{ i18n.global.t('workflowVariableRow.inferredType') }}</span>
        </div>
        <VariableTypePicker
          v-else
          :model-value="String(editorDraft[typeField] || '')"
          class="compact-variable-editor__control"
          :options="typeOptions"
          @update:model-value="editorDraft[typeField] = $event"
        />
        <template v-if="editorMode === 'ref'">
          <label class="compact-variable-editor__label">{{
            i18n.global.t('workflowVariableRow.reference')
          }}</label>
          <a-tree-select
            v-model="editorDraft[refField]"
            class="compact-variable-editor__control"
            allow-search
            allow-clear
            :fallback-option="true"
            :tree-props="{ defaultExpandSelected: true, autoExpandParent: true }"
            :data="referenceTreeOptions"
            :placeholder="i18n.global.t('workflowVariableRow.referencePlaceholder')"
            @update:model-value="updateEditorReference"
            @change="handleEditorReferenceChange"
            @popup-visible-change="handleEditorReferencePopup"
          />
        </template>
        <template v-else>
          <label class="compact-variable-editor__label">{{
            i18n.global.t('workflowVariableRow.value')
          }}</label>
          <BooleanValueSelect
            v-if="isBooleanEditorType"
            v-model="editorDraft[literalField]"
            class="compact-variable-editor__control"
          />
          <a-textarea
            v-else-if="isTextEditorType"
            v-model="editorDraft[literalField]"
            class="compact-variable-editor__control"
            :auto-size="{ minRows: 3, maxRows: 8 }"
            placeholder="输入文本"
          />
          <DateValuePicker
            v-else-if="isDateEditorType"
            :model-value="editorDraft[literalField]"
            :type="dateEditorType"
            class="compact-variable-editor__control"
            @update:model-value="editorDraft[literalField] = $event"
          />
          <a-input-number
            v-else-if="isNumberEditorType"
            v-model="editorDraft[literalField]"
            class="compact-variable-editor__control"
            :precision="typeSelectionForEditor === 'int' ? 0 : undefined"
          />
          <StructuredValueEditor
            v-else-if="isStructuredEditorType"
            :field="editorDraft"
            :model-value="structuredEditorValue"
            class="compact-variable-editor__control"
            @update:model-value="updateStructuredEditorValue"
          />
          <a-textarea
            v-else-if="isJsonEditorType"
            v-model="editorDraft[literalField]"
            class="compact-variable-editor__control"
            :auto-size="{ minRows: 2, maxRows: 5 }"
            placeholder="JSON"
          />
          <a-input
            v-else
            v-model="editorDraft[literalField]"
            class="compact-variable-editor__control"
            :placeholder="i18n.global.t('workflowVariableRow.valuePlaceholder')"
          />
        </template>
        <slot name="modal-extra" :model="editorDraft" />
      </template>
    </div>
  </a-modal>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { i18n } from '@/i18n'
import WorkflowHoverHint from './WorkflowHoverHint.vue'
import StructuredValueEditor from './StructuredValueEditor.vue'
import VariableTypePicker from './VariableTypePicker.vue'
import VariableSourceAction from './VariableSourceAction.vue'
import BooleanValueSelect from './BooleanValueSelect.vue'
import DateValuePicker from './DateValuePicker.vue'
import { cloneDeep } from 'lodash'
import { getVariableTypeLabel, normalizeReferenceTreeOptions } from '@/utils/helper'

type VariableRowVariant = 'binding' | 'declaration' | 'reference-only'

const props = withDefaults(
  defineProps<{
    modelValue: Record<string, any>
    typeOptions?: Array<Record<string, any>>
    referenceOptions?: any[]
    variant?: VariableRowVariant
    nameField?: string
    typeField?: string
    modeField?: string
    literalField?: string
    refField?: string
    requiredField?: string
    editableName?: boolean
    showType?: boolean
    showMode?: boolean
    showValue?: boolean
    showRequired?: boolean
    showDrag?: boolean
    showDetailToggle?: boolean
    showSchemaToggle?: boolean
    detailExpanded?: boolean
    schemaExpanded?: boolean
    showDelete?: boolean
    namePlaceholder?: string
    editMode?: 'modal' | 'inline'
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
    editableName: true,
    showType: true,
    showMode: true,
    showValue: true,
    showRequired: false,
    showDrag: false,
    showDetailToggle: false,
    showSchemaToggle: false,
    detailExpanded: false,
    schemaExpanded: false,
    showDelete: true,
    namePlaceholder: '变量名',
    editMode: 'modal',
  },
)

const emit = defineEmits<{
  (event: 'update:modelValue', value: Record<string, any>): void
  (event: 'remove'): void
  (event: 'type-change', value: string): void
  (event: 'source-change', value: 'literal' | 'ref'): void
  (event: 'toggle-detail'): void
  (event: 'toggle-schema'): void
  (event: 'drag-start'): void
  (event: 'drag-end'): void
}>()

const mode = computed<'literal' | 'ref'>(() => {
  if (props.variant === 'reference-only') return 'ref'
  const configured = props.modelValue?.[props.modeField]
  return configured === 'ref' || configured === 'literal'
    ? configured
    : props.modelValue?.type === 'ref'
      ? 'ref'
      : props.referenceOptions.length &&
          (props.modelValue?.[props.literalField] === undefined ||
            props.modelValue?.[props.literalField] === null ||
            props.modelValue?.[props.literalField] === '')
        ? 'ref'
        : 'literal'
})

const isModalMode = computed(() => props.editMode === 'modal')
const editorVisible = ref(false)
const editorDraft = ref<Record<string, any>>({})
const editorMode = ref<'literal' | 'ref'>('literal')
const structuredDefaultExpanded = ref(false)

const typeLabel = computed(() => {
  const option = props.typeOptions.find(
    (item: any) => String(item.value) === String(typeSelection.value),
  )
  const value = String(typeSelection.value || '')
  if (value.startsWith('list[')) {
    return getVariableTypeLabel(value, option?.label)
  }
  return getVariableTypeLabel(typeSelection.value, option?.label)
})
const summaryName = computed(() => String(props.modelValue?.[props.nameField] || '未命名变量'))
const summaryDescription = computed(() => String(props.modelValue?.description || ''))
const summaryValue = computed(() => {
  if (mode.value === 'ref') {
    const leaf = findReferenceOption(String(props.modelValue?.[props.refField] || ''))
    return leaf?.label || props.modelValue?.[props.refField] || '未选择变量'
  }
  return summarizeValue(props.modelValue?.[props.literalField])
})
const editorTitle = computed(() =>
  props.variant === 'declaration'
    ? i18n.global.t('workflowVariableRow.editVariable')
    : i18n.global.t('workflowVariableRow.editValue'),
)
const defaultEditorField = computed(() =>
  props.variant === 'declaration' ? 'default_content' : props.literalField,
)
const typeSelectionForEditor = computed(() => {
  if (props.variant === 'declaration')
    return String(editorDraft.value?.[props.typeField] || typeSelection.value)
  if (props.modeField === props.typeField && editorMode.value === 'ref') {
    return String(editorDraft.value?.original_type || typeSelection.value)
  }
  return String(editorDraft.value?.[props.typeField] || typeSelection.value)
})
const isTextEditorType = computed(() =>
  ['text', 'textarea'].includes(typeSelectionForEditor.value.toLowerCase()),
)
const isDateEditorType = computed(() =>
  ['date', 'datetime'].includes(typeSelectionForEditor.value.toLowerCase()),
)
const dateEditorType = computed<'date' | 'datetime'>(() =>
  typeSelectionForEditor.value.toLowerCase() === 'datetime' ? 'datetime' : 'date',
)
const editorTypeLabel = computed(() => {
  const option = props.typeOptions.find(
    (item: any) => String(item.value) === typeSelectionForEditor.value,
  )
  return getVariableTypeLabel(typeSelectionForEditor.value, option?.label)
})
const isBooleanEditorType = computed(() => typeSelectionForEditor.value.toLowerCase() === 'boolean')
const isNumberEditorType = computed(() =>
  ['int', 'float', 'number'].includes(typeSelectionForEditor.value.toLowerCase()),
)
const isJsonEditorType = computed(() => {
  const normalized = typeSelectionForEditor.value.toLowerCase()
  return ['json', 'map', 'object', 'file'].includes(normalized) || normalized.startsWith('list[')
})
const isStructuredEditorType = computed(() =>
  ['object', 'list[object]'].includes(typeSelectionForEditor.value.toLowerCase()),
)

const typeSelection = computed(() => {
  if (props.modeField === props.typeField && mode.value === 'ref') {
    return props.modelValue?.original_type || 'string'
  }
  return props.modelValue?.[props.typeField] || 'string'
})

const referenceTreeOptions = computed(() =>
  normalizeReferenceTreeOptions(props.referenceOptions || []),
)

const findReferenceOption = (value: string): any => {
  const visit = (options: any[]): any => {
    for (const option of options) {
      if (String(option?.value || '') === value) return option
      const nested = option?.children || option?.options
      if (Array.isArray(nested)) {
        const found = visit(nested)
        if (found) return found
      }
    }
    return undefined
  }
  return visit(referenceTreeOptions.value)
}

const summarizeValue = (value: any): string => {
  if (value === undefined || value === null || value === '') return '未设置'
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (typeof value === 'object') {
    if (Array.isArray(value)) return value.length ? `${value.length} 项` : '空列表'
    return `${Object.keys(value).length} 个属性`
  }
  return String(value)
}

const isSchemaObjectType = computed(() =>
  ['object', 'list[object]'].includes(String(typeSelection.value).toLowerCase()),
)
const isTextType = computed(() =>
  ['text', 'textarea'].includes(String(typeSelection.value).toLowerCase()),
)
const isDateType = computed(() =>
  ['date', 'datetime'].includes(String(typeSelection.value).toLowerCase()),
)
const dateType = computed<'date' | 'datetime'>(() =>
  String(typeSelection.value).toLowerCase() === 'datetime' ? 'datetime' : 'date',
)
const isStructuredType = computed(() => isSchemaObjectType.value)
const isJsonType = computed(() =>
  ['json', 'map'].includes(String(typeSelection.value).toLowerCase()),
)
const isListType = computed(
  () => String(typeSelection.value).toLowerCase().startsWith('list[') && !isSchemaObjectType.value,
)
const isNumberType = computed(() =>
  ['int', 'float', 'number'].includes(String(typeSelection.value).toLowerCase()),
)
const isBooleanType = computed(() => String(typeSelection.value).toLowerCase() === 'boolean')

const literalDraft = ref<any>(props.modelValue?.[props.literalField])
const referenceDraft = ref(String(props.modelValue?.[props.refField] || ''))
const jsonDraft = ref('')
const jsonExpanded = ref(false)
const structuredExpanded = ref(false)

const jsonString = (value: any) => {
  if (value === undefined || value === null || value === '') return ''
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value)
  } catch {
    return String(value)
  }
}

const jsonSummary = computed(() => {
  const value = jsonString(modelValueForLiteral.value)
  return value || '输入 JSON'
})

const structuredSummary = computed(() => {
  const value = modelValueForLiteral.value
  if (typeSelection.value === 'list[object]') {
    return Array.isArray(value) ? `${value.length} 个对象` : '对象列表'
  }
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    return `${Object.keys(value).length} 个属性`
  }
  return '编辑对象'
})

const modelValueForLiteral = computed(
  () => props.modelValue?.[props.literalField] ?? literalDraft.value,
)
const detailHint = computed(() => (props.detailExpanded ? '收起说明和默认值' : '编辑说明和默认值'))

watch(
  () => props.modelValue?.[props.literalField],
  (value) => {
    if (mode.value === 'literal') literalDraft.value = value
    if (isJsonType.value) jsonDraft.value = jsonString(value)
  },
  { immediate: true, deep: true },
)

watch(
  () => props.modelValue?.[props.refField],
  (value) => {
    if (mode.value === 'ref') referenceDraft.value = String(value || '')
  },
  { immediate: true },
)

watch(typeSelection, () => {
  if (isJsonType.value) jsonDraft.value = jsonString(modelValueForLiteral.value)
})

const updateField = (field: string, value: any) => {
  if (field === props.literalField) literalDraft.value = value
  if (field === props.refField) referenceDraft.value = String(value || '')
  emit('update:modelValue', { ...props.modelValue, [field]: value })
}

const toReferenceValue = (value: unknown) =>
  value && typeof value === 'object' && 'value' in value
    ? String((value as { value?: unknown }).value || '')
    : String(value || '')

const updateInlineReference = (value: unknown) => {
  const reference = toReferenceValue(value)
  updateField(props.refField, reference)
}

const handleInlineReferencePopup = (visible: boolean) => {
  if (visible) void locateReferenceOption(props.modelValue?.[props.refField])
}

const handleInlineReferenceChange = (value: unknown) => {
  void locateReferenceOption(value)
}

const handleEditorReferencePopup = (visible: boolean) => {
  if (visible) void locateReferenceOption(editorDraft.value[props.refField])
}

const handleEditorReferenceChange = (value: unknown) => {
  void locateReferenceOption(value)
}

const locateReferenceOption = async (value: unknown) => {
  const reference = toReferenceValue(value)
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

const toggleMode = (requestedMode?: 'literal' | 'ref') => {
  const nextMode: 'literal' | 'ref' = requestedMode || (mode.value === 'ref' ? 'literal' : 'ref')
  if (nextMode === 'literal') {
    if (props.modeField === props.typeField) {
      emit('update:modelValue', {
        ...props.modelValue,
        type: props.modelValue?.original_type || typeSelection.value,
        content: literalDraft.value ?? '',
      })
    } else {
      emit('update:modelValue', {
        ...props.modelValue,
        [props.modeField]: 'literal',
        [props.literalField]: literalDraft.value ?? '',
      })
    }
  } else {
    literalDraft.value = props.modelValue?.[props.literalField] ?? literalDraft.value
    referenceDraft.value = String(props.modelValue?.[props.refField] || referenceDraft.value || '')
    if (props.modeField === props.typeField) {
      emit('update:modelValue', {
        ...props.modelValue,
        type: 'ref',
        original_type: typeSelection.value,
        content: null,
        [props.refField]: referenceDraft.value,
      })
    } else {
      emit('update:modelValue', {
        ...props.modelValue,
        [props.modeField]: 'ref',
        [props.refField]: referenceDraft.value,
      })
    }
  }
  emit('source-change', nextMode)
}

const updateType = (value: string | number | boolean) => {
  const nextType = String(value)
  if (props.modeField === props.typeField && mode.value === 'ref') {
    emit('update:modelValue', { ...props.modelValue, original_type: nextType })
  } else {
    emit('update:modelValue', { ...props.modelValue, [props.typeField]: nextType })
  }
  emit('type-change', nextType)
}

const commitJson = () => {
  if (!jsonDraft.value.trim()) return updateField(props.literalField, null)
  try {
    updateField(props.literalField, JSON.parse(jsonDraft.value))
  } catch {
    // 保留草稿，节点提交时继续执行原有校验。
  }
}

const openEditor = () => {
  editorDraft.value = cloneDeep(props.modelValue || {})
  editorMode.value = props.variant === 'reference-only' ? 'ref' : mode.value
  structuredDefaultExpanded.value = false
  if (editorMode.value === 'ref') {
    const reference = findReferenceOption(String(editorDraft.value[props.refField] || ''))
    const inferredType = reference?.type || reference?.variableType
    if (inferredType) {
      if (props.modeField === props.typeField) editorDraft.value.original_type = inferredType
      else editorDraft.value[props.typeField] = inferredType
    }
  }
  if (props.variant === 'declaration' && editorDraft.value.default_content === undefined) {
    editorDraft.value.default_content = editorDraft.value[props.literalField]
  }
  if (isBooleanTypeName(typeSelectionForEditor.value)) {
    const field = defaultEditorField.value
    editorDraft.value[field] =
      editorDraft.value[field] === true || editorDraft.value[field] === 'true'
  }
  if (editorMode.value === 'literal' && isJsonEditorType.value) {
    const field = defaultEditorField.value
    const value = editorDraft.value[field]
    if (value && typeof value === 'object')
      editorDraft.value[field] = JSON.stringify(value, null, 2)
  }
  editorVisible.value = true
}

const cancelEditor = () => {
  editorVisible.value = false
}

const setEditorMode = (nextMode: 'literal' | 'ref') => {
  editorMode.value = nextMode
  if (nextMode === 'ref' && !editorDraft.value[props.refField]) {
    editorDraft.value[props.refField] = ''
  }
}

const resetEditorDefault = (value: string | number | boolean) => {
  const nextType = String(value)
  if (isBooleanTypeName(nextType)) editorDraft.value[defaultEditorField.value] = false
  else if (isNumberTypeName(nextType)) editorDraft.value[defaultEditorField.value] = 0
  else if (nextType.startsWith('list[')) {
    editorDraft.value[defaultEditorField.value] = '[]'
  } else if (['json', 'map', 'object', 'file'].includes(nextType)) {
    editorDraft.value[defaultEditorField.value] = '{}'
  } else editorDraft.value[defaultEditorField.value] = ''
}

const updateEditorType = (value: string | number | boolean) => {
  editorDraft.value[props.typeField] = String(value)
  resetEditorDefault(value)
}

const parseStructuredEditorValue = (value: any, type: string) => {
  const emptyValue = type.toLowerCase() === 'list[object]' ? [] : {}
  if (value === undefined || value === null || value === '') return emptyValue
  if (typeof value !== 'string') return value
  try {
    const parsed = JSON.parse(value)
    return parsed && typeof parsed === 'object' ? parsed : emptyValue
  } catch {
    return emptyValue
  }
}

const structuredEditorValue = computed(() =>
  parseStructuredEditorValue(
    editorDraft.value[defaultEditorField.value],
    typeSelectionForEditor.value,
  ),
)

const structuredDefaultSummary = computed(() => {
  const value = structuredEditorValue.value
  if (Array.isArray(value)) return value.length ? `已添加 ${value.length} 个对象` : '未设置'
  if (value && typeof value === 'object') {
    const count = Object.keys(value).length
    return count ? `已填写 ${count} 个字段` : '未设置'
  }
  return '未设置'
})

const updateStructuredEditorValue = (value: any) => {
  editorDraft.value[defaultEditorField.value] = JSON.stringify(value, null, 2)
}

const isBooleanTypeName = (value: string) => value.toLowerCase() === 'boolean'
const isNumberTypeName = (value: string) => ['int', 'float', 'number'].includes(value.toLowerCase())

const updateEditorReference = (value: any) => {
  const refValue = toReferenceValue(value)
  editorDraft.value[props.refField] = refValue
  const reference = findReferenceOption(refValue)
  const inferredType = reference?.type || reference?.variableType
  if (inferredType) {
    if (props.modeField === props.typeField) {
      editorDraft.value.original_type = inferredType
    } else {
      editorDraft.value[props.typeField] = inferredType
    }
  }
}

const normalizeEditorDraft = () => {
  const next = cloneDeep(editorDraft.value)
  if (props.variant === 'declaration') {
    next[props.literalField] = next.default_content
    return next
  }
  if (props.modeField === props.typeField) {
    if (editorMode.value === 'ref') {
      next.type = 'ref'
      next.original_type = next.original_type || typeSelectionForEditor.value
      next.content = null
    } else {
      next.type = next.original_type || typeSelectionForEditor.value
      next.content = parseEditorJson(next[props.literalField], typeSelectionForEditor.value)
    }
  } else {
    next[props.modeField] = editorMode.value
    if (editorMode.value === 'literal') {
      next[props.literalField] = parseEditorJson(
        next[props.literalField],
        typeSelectionForEditor.value,
      )
    }
  }
  return next
}

const parseEditorJson = (value: any, type: string) => {
  const normalized = String(type).toLowerCase()
  if (!(['json', 'map', 'object', 'file'].includes(normalized) || normalized.startsWith('list['))) {
    return value
  }
  if (typeof value !== 'string') return value
  if (!value.trim()) return normalized.startsWith('list[') ? [] : {}
  try {
    return JSON.parse(value)
  } catch {
    return value
  }
}

const saveEditor = (done?: (closed?: boolean) => void) => {
  const next = normalizeEditorDraft()
  emit('update:modelValue', next)
  if (props.variant === 'declaration' && next[props.typeField]) {
    emit('type-change', String(next[props.typeField]))
  }
  editorVisible.value = false
  done?.(true)
}
</script>

<style scoped>
.compact-variable-row {
  width: 100%;
  min-width: 0;
  padding: 5px 0;
}

.compact-variable-line {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  min-height: 30px;
}

.compact-variable-name,
.compact-variable-label,
.compact-variable-value-shell {
  min-width: 0;
}

.compact-variable-summary-name {
  display: flex;
  min-width: 0;
  flex: 1 1 auto;
  align-items: baseline;
  gap: 4px;
  overflow: hidden;
  color: var(--color-text-1);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}

.compact-variable-summary-name__primary,
.compact-variable-summary-name__secondary {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.compact-variable-summary-name__secondary {
  color: var(--color-text-3);
  font-weight: 400;
}

.compact-variable-summary-value {
  min-width: 0;
  max-width: 38%;
  overflow: hidden;
  color: var(--color-text-3);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.compact-variable-required-mark {
  flex: 0 0 auto;
  color: var(--color-text-3);
  font-size: 11px;
}

.compact-variable-name,
.compact-variable-label {
  flex: 1 1 0;
}

.compact-variable-label {
  overflow: hidden;
  color: var(--color-text-2);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.compact-variable-type-shell {
  width: 104px;
  min-width: 104px;
  flex: 0 0 104px;
}

.compact-variable-type {
  width: 100% !important;
  min-width: 0;
  flex: 1 1 auto;
}

.compact-variable-type-tag {
  flex: 0 0 auto;
  max-width: 90px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.compact-variable-editor {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.compact-variable-editor__label {
  margin-top: 4px;
  color: var(--color-text-2);
  font-size: 12px;
  font-weight: 600;
}

.compact-variable-editor__control {
  width: 100%;
}

.compact-variable-structured-default {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.compact-variable-structured-default__toggle {
  display: flex;
  align-items: center;
  width: 100%;
  min-height: 34px;
  gap: 8px;
  padding: 6px 9px;
  border: 1px solid var(--color-border-2);
  border-radius: 6px;
  background: var(--color-fill-1);
  color: var(--color-text-2);
  cursor: pointer;
  text-align: left;
}

.compact-variable-structured-default__label {
  flex: 0 0 auto;
  font-size: 12px;
  font-weight: 500;
}

.compact-variable-structured-default__summary {
  min-width: 0;
  overflow: hidden;
  color: var(--color-text-3);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.compact-variable-structured-default__icon {
  flex: 0 0 auto;
  margin-left: auto;
  transition: transform 0.16s ease;
}

.compact-variable-structured-default__icon.is-expanded {
  transform: rotate(180deg);
}

.compact-variable-editor__inferred-type {
  display: flex;
  align-items: center;
  gap: 7px;
  min-height: 28px;
  color: var(--color-text-3);
  font-size: 11px;
}

.compact-variable-drag,
.compact-variable-action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 28px;
  width: 28px;
  height: 28px;
  padding: 0;
}

.compact-variable-drag {
  flex-basis: 24px;
  width: 24px;
  border: 0;
  background: transparent;
  color: var(--color-text-3);
  cursor: move;
}

.compact-variable-required {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 28px;
  width: 28px;
  margin: 0;
}

.compact-variable-value-shell {
  display: flex;
  flex: 2 1 0;
  align-items: center;
  min-width: 120px;
}

.compact-variable-value {
  flex: 1 1 0;
  min-width: 0;
}

.compact-variable-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  min-height: 24px;
  padding: 0 7px;
  overflow: hidden;
  border: 1px solid var(--color-border-2);
  border-radius: 4px;
  background: var(--color-fill-1);
  color: var(--color-text-2);
  cursor: pointer;
  font-size: 12px;
  text-align: left;
}

.compact-variable-summary span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.compact-variable-summary svg,
.compact-variable-action svg {
  flex: 0 0 auto;
  transition: transform 0.16s ease;
}

.compact-variable-action:not(.compact-variable-delete) :deep(svg) {
  width: 16px;
  height: 16px;
}

.compact-variable-delete :deep(svg) {
  width: 18px;
  height: 18px;
}

.compact-variable-summary svg.is-expanded,
.compact-variable-action svg.is-expanded {
  transform: rotate(180deg);
}

.compact-variable-boolean {
  flex: 0 0 auto;
  margin: 0 6px;
}

.compact-variable-expanded {
  min-width: 0;
  margin: 4px 0 2px 24px;
}

.compact-variable-structured :deep(.structured-value-editor) {
  width: 100%;
}

.compact-variable-delete {
  color: var(--color-danger-6);
}

.compact-variable-row--declaration .compact-variable-name,
.compact-variable-row--declaration .compact-variable-label {
  flex: 2.4 1 0;
  min-width: 140px;
}

.compact-variable-row--declaration.compact-variable-row--with-drag .compact-variable-line {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr) 104px 40px 28px 28px 28px;
  gap: 4px;
}

.compact-variable-row--declaration.compact-variable-row--with-drag .compact-variable-name,
.compact-variable-row--declaration.compact-variable-row--with-drag .compact-variable-label,
.compact-variable-row--declaration.compact-variable-row--with-drag .compact-variable-type-shell {
  width: auto;
  min-width: 0;
  flex: initial;
}

.compact-variable-row--declaration.compact-variable-row--with-drag
  .compact-variable-action-shell--detail {
  grid-column: 5;
}

.compact-variable-row--declaration.compact-variable-row--with-drag
  .compact-variable-action-shell--edit {
  grid-column: 5;
}

.compact-variable-row--declaration.compact-variable-row--with-drag
  .compact-variable-action-shell--schema {
  grid-column: 6;
}

.compact-variable-row--declaration.compact-variable-row--with-drag
  .compact-variable-action-shell--delete {
  grid-column: 7;
}

.compact-variable-row--modal .compact-variable-line {
  min-height: 36px;
  padding: 2px 0;
}

.compact-variable-row--modal.compact-variable-row--binding .compact-variable-line {
  border: 1px solid var(--color-border-2);
  border-radius: 9px;
  padding: 4px 6px;
  background: var(--color-fill-1);
}

.compact-variable-row--modal.compact-variable-row--declaration .compact-variable-line {
  border: 1px solid var(--color-border-2);
  border-radius: 9px;
  padding: 4px 6px;
  background: var(--color-fill-1);
}

.compact-variable-row--modal.compact-variable-row--declaration.compact-variable-row--with-drag
  .compact-variable-line {
  grid-template-columns: 24px minmax(0, 1fr) auto 40px 28px 28px;
}

.compact-variable-row--modal.compact-variable-row--declaration.compact-variable-row--with-drag
  .compact-variable-action-shell--edit {
  grid-column: 5;
}

.compact-variable-row--modal.compact-variable-row--declaration.compact-variable-row--with-drag
  .compact-variable-action-shell--delete {
  grid-column: 6;
}

.compact-variable-row--modal.compact-variable-row--binding .compact-variable-summary-name {
  flex-basis: 34%;
}

.compact-variable-row--modal.compact-variable-row--binding .compact-variable-summary-value {
  flex: 1 1 auto;
}

.compact-variable-row--declaration .compact-variable-type {
  width: 104px;
  min-width: 104px;
  flex-basis: 104px;
}

.compact-variable-row--binding .compact-variable-name,
.compact-variable-row--binding .compact-variable-label {
  flex: 1.8 1 0;
  min-width: 112px;
}

.compact-variable-row--binding .compact-variable-type {
  width: 104px;
  min-width: 104px;
  flex-basis: 104px;
}

.compact-variable-row--binding .compact-variable-value-shell {
  flex: 2.2 1 0;
  min-width: 140px;
}

@media (max-width: 420px) {
  .compact-variable-type-shell,
  .compact-variable-row--binding .compact-variable-type-shell,
  .compact-variable-row--declaration .compact-variable-type-shell {
    width: 88px;
    min-width: 88px;
    flex-basis: 88px;
  }

  .compact-variable-row--binding .compact-variable-name,
  .compact-variable-row--binding .compact-variable-label,
  .compact-variable-row--declaration .compact-variable-name,
  .compact-variable-row--declaration .compact-variable-label {
    min-width: 96px;
  }

  .compact-variable-value-shell {
    min-width: 120px;
  }
}
</style>
