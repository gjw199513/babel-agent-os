<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { cloneDeep } from 'lodash'
import CompactObjectSchemaEditor from '@/components/CompactObjectSchemaEditor.vue'
import CompactVariableRow from '@/components/CompactVariableRow.vue'
import VariableBatchEditor from '@/components/VariableBatchEditor.vue'
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'

// 1.定义自定义组件所需数据
const props = defineProps({
  visible: { type: Boolean, required: true, default: false },
  node: {
    type: Object as any,
    required: true,
    default: () => {
      return {}
    },
  },
  loading: { type: Boolean, required: true, default: false },
})
const emits = defineEmits(['update:visible', 'updateNode'])
const form = ref<Record<string, any>>({})
const variableTypes = [
  { label: 'String', value: 'string' },
  { label: 'Text', value: 'text' },
  { label: 'Int', value: 'int' },
  { label: 'Float', value: 'float' },
  { label: 'Boolean', value: 'boolean' },
  { label: 'Date', value: 'date' },
  { label: 'DateTime', value: 'datetime' },
  { label: 'JSON', value: 'json' },
  { label: 'Object', value: 'object' },
  { label: 'Map', value: 'map' },
  { label: 'List String', value: 'list[string]' },
  { label: 'List Int', value: 'list[int]' },
  { label: 'List Float', value: 'list[float]' },
  { label: 'List Boolean', value: 'list[boolean]' },
  { label: 'List Object', value: 'list[object]' },
  { label: 'File', value: 'file' },
  { label: 'List File', value: 'list[file]' },
]

const serializeProperties = (properties: Record<string, any> | undefined) => {
  return JSON.stringify(properties || {}, null, 2)
}

const isSchemaObjectType = (type = '') => type === 'object' || type === 'list[object]'

const defaultContentByType = (type = 'string') => {
  if (type === 'boolean') return false
  if (type === 'int') return 0
  if (type === 'float') return 0
  if (type?.startsWith('list[')) return []
  if (['json', 'object', 'map', 'file'].includes(type)) return {}
  return ''
}

const serializeDefaultContent = (input: Record<string, any>) => {
  const content = input.value?.content ?? defaultContentByType(input.type)
  if (['json', 'object', 'map', 'file'].includes(input.type) || input.type?.startsWith('list[')) {
    return JSON.stringify(content ?? (input.type?.startsWith('list[') ? [] : {}), null, 2)
  }
  return content
}

const parseSchemaDefault = (input: Record<string, any>) => {
  const raw = String(input.default_content || '').trim()
  const emptyValue = input.type === 'list[object]' ? [] : {}
  if (!raw) return emptyValue

  const parsed = JSON.parse(raw)
  const validObject =
    input.type === 'object'
      ? parsed && typeof parsed === 'object' && !Array.isArray(parsed)
      : Array.isArray(parsed)
  if (!validObject) throw new Error('结构不匹配')
  return parsed
}

const parseDefaultContent = (input: Record<string, any>) => {
  if (input.type === 'boolean') {
    if (typeof input.default_content === 'string') {
      return input.default_content.toLowerCase() === 'true'
    }
    return Boolean(input.default_content)
  }
  if (input.type === 'int') {
    return input.default_content === '' ||
      input.default_content === null ||
      input.default_content === undefined
      ? 0
      : parseInt(input.default_content, 10)
  }
  if (input.type === 'float') {
    return input.default_content === '' ||
      input.default_content === null ||
      input.default_content === undefined
      ? 0
      : parseFloat(input.default_content)
  }
  if (isSchemaObjectType(input.type)) return parseSchemaDefault(input)
  if (!['json', 'object', 'map', 'file'].includes(input.type) && !input.type?.startsWith('list[')) {
    return input.default_content ?? ''
  }
  if (
    input.default_content === '' ||
    input.default_content === undefined ||
    input.default_content === null
  ) {
    return input.type?.startsWith('list[') ? [] : {}
  }
  return JSON.parse(input.default_content)
}

const handleTypeChange = (input: Record<string, any>) => {
  const nextDefault = defaultContentByType(input.type)
  input.default_content =
    ['json', 'object', 'map', 'file'].includes(input.type) || input.type?.startsWith('list[')
      ? JSON.stringify(nextDefault, null, 2)
      : nextDefault
  input.value = {
    ...(input.value || {}),
    type: 'literal',
    content: nextDefault,
  }
  input.default_value = isSchemaObjectType(input.type) ? cloneDeep(nextDefault) : undefined
  input.meta = input.meta || {}
  if (input.type !== 'list[file]') delete input.meta.directory_upload
}

// 3.定义删除字段函数
const removeFormInputField = (idx: number) => {
  form.value?.inputs?.splice(idx, 1)
}

// 4.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 4.1 检查表单是否出现错误，如果出现错误则直接结束
  if (errors) return

  try {
    // 4.2 深度拷贝图草稿配置
    const cloneNode = cloneDeep(props.node)
    const cloneInputs = cloneDeep(form.value.inputs).map((input: Record<string, any>) => {
      const normalizedInput = { ...input }
      delete normalizedInput._expanded
      delete normalizedInput._schemaExpanded
      normalizedInput.properties = isSchemaObjectType(normalizedInput.type)
        ? normalizedInput.properties || {}
        : normalizedInput.properties || {}
      delete normalizedInput.properties_text
      normalizedInput.value = normalizedInput.value || { type: 'literal', content: '' }
      normalizedInput.value = {
        ...normalizedInput.value,
        type: 'literal',
        content: parseDefaultContent(normalizedInput),
      }
      delete normalizedInput.default_content
      normalizedInput.meta = normalizedInput.meta || {}
      return normalizedInput
    })

    // 4.3 数据校验通过，通过事件触发数据更新
    emits('updateNode', {
      id: cloneNode.id,
      title: form.value.title,
      description: form.value.description,
      inputs: cloneInputs,
    })
  } catch (error: any) {
    Message.error(error?.message || '输入参数子属性结构不是合法 JSON')
  }
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

// 5.监听数据，将数据映射到表单模型上
watch(
  () => props.node,
  (newNode) => {
    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: newNode.data.title,
      description: newNode.data.description,
      inputs: cloneDeep(newNode.data.inputs).map((input: Record<string, any>) => ({
        ...input,
        value: input.value || { type: 'literal', content: '' },
        meta: input.meta || {},
        properties: input.properties || {},
        properties_text: serializeProperties(input.properties),
        default_content: serializeDefaultContent(input),
        default_value: isSchemaObjectType(input.type)
          ? cloneDeep(input.value?.content || (input.type === 'list[object]' ? [] : {}))
          : undefined,
      })),
    }
  },
  { immediate: true },
)

// 6.拖拽相关函数
const dragItem = ref<number | null>(null)

// 开始拖拽时记录被拖拽的项索引
const onDragStart = (index: number) => {
  dragItem.value = index
}

// 拖拽结束时重置状态
const onDragEnd = () => {
  dragItem.value = null
}

// 允许拖放的处理函数
const onDragOver = (event: DragEvent) => {
  event.preventDefault()
}

// 放置时处理项目重新排序
const onDrop = (index: number) => {
  if (dragItem.value === null) return
  if (dragItem.value === index) return

  // 重新排序逻辑
  const movedItem = form.value.inputs.splice(dragItem.value, 1)[0]
  form.value.inputs.splice(index, 0, movedItem)

  // 拖拽完成重置状态
  dragItem.value = null
}

const startPanel = ref<HTMLElement | null>(null)

const toggleInputSection = async (
  input: Record<string, any>,
  key: '_expanded' | '_schemaExpanded',
) => {
  const scrollTop = startPanel.value?.scrollTop ?? 0
  input[key] = !input[key]
  await nextTick()
  if (!startPanel.value) return
  startPanel.value.scrollTop = scrollTop
  requestAnimationFrame(() => {
    if (startPanel.value) startPanel.value.scrollTop = scrollTop
  })
}
</script>

<template>
  <div
    v-if="props.visible"
    ref="startPanel"
    id="start-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] min-w-0 border-l z-50 bg-white overflow-y-auto overflow-x-hidden scrollbar-w-none p-3"
  >
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-blue-700 rounded-lg flex-shrink-0">
          <icon-home />
        </a-avatar>
        <a-input
          v-model:model-value="form.title"
          placeholder="请输入标题"
          class="!bg-white text-gray-700 font-semibold px-2"
        />
      </div>
      <!-- 右侧关闭按钮 -->
      <a-button
        type="text"
        size="mini"
        html-type="button"
        class="!text-gray700 flex-shrink-0"
        @click="emits('update:visible', false)"
      >
        <template #icon>
          <icon-close />
        </template>
      </a-button>
    </div>
    <!-- 描述信息 -->
    <a-textarea
      :auto-size="{ minRows: 3, maxRows: 5 }"
      v-model="form.description"
      class="rounded-lg text-gray-700 !text-xs"
      placeholder="输入描述..."
    />
    <!-- 分隔符 -->
    <a-divider class="my-2" />
    <a-form :model="form" size="mini" @submit="onSubmit">
      <div class="start-input-section">
        <div class="start-input-header">
          <div class="start-input-title">
            <icon-down class="start-input-caret" />
            <span>输入</span>
            <WorkflowHoverHint content="工作流开始时接收的输入变量">
              <icon-info-circle class="start-input-info" />
            </WorkflowHoverHint>
          </div>
          <div class="start-input-actions">
            <VariableBatchEditor
              v-model:fields="form.inputs"
              variant="declaration"
              :type-options="variableTypes"
              literal-field="default_content"
              add-label="添加输入"
              batch-label="批量编辑"
            >
              <template #field-extra="{ field }">
                <div v-if="isSchemaObjectType(field.type)" class="start-input-schema">
                  <div class="mb-1 text-xs text-gray-500">对象属性</div>
                  <CompactObjectSchemaEditor v-model="field.properties" />
                </div>
              </template>
            </VariableBatchEditor>
          </div>
        </div>

        <div class="start-input-list">
          <div
            v-for="(input, idx) in form.inputs"
            :key="idx"
            class="start-input-item"
            @dragover="onDragOver"
            @drop="onDrop(idx)"
          >
            <CompactVariableRow
              v-model="form.inputs[idx]"
              variant="declaration"
              :type-options="variableTypes"
              :show-mode="false"
              :show-value="false"
              :show-required="true"
              :show-drag="true"
              :show-detail-toggle="true"
              :show-schema-toggle="true"
              :detail-expanded="Boolean(input._expanded)"
              :schema-expanded="Boolean(input._schemaExpanded)"
              name-placeholder="输入变量名"
              @type-change="handleTypeChange(input)"
              @toggle-detail="toggleInputSection(input, '_expanded')"
              @toggle-schema="toggleInputSection(input, '_schemaExpanded')"
              @drag-start="onDragStart(idx)"
              @drag-end="onDragEnd"
              @remove="removeFormInputField(idx)"
            >
              <template #modal-extra="{ model }">
                <div v-if="isSchemaObjectType(model.type)" class="start-input-schema">
                  <div class="mb-1 text-xs text-gray-500">对象属性</div>
                  <CompactObjectSchemaEditor v-model="model.properties" />
                </div>
              </template>
            </CompactVariableRow>
          </div>
        </div>

        <a-empty v-if="form?.inputs.length <= 0" class="my-3" description="暂无输入" />
      </div>

      <a-button
        :loading="props.loading"
        type="primary"
        size="small"
        html-type="submit"
        long
        class="rounded-lg"
      >
        保存
      </a-button>
    </a-form>
  </div>
</template>

<style>
#start-node-info {
  min-width: 0;
  overflow-x: hidden;
  overflow-y: auto;
  overflow-anchor: none;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;

  .arco-textarea {
    @apply !text-xs;
  }

  .cursor-move {
    cursor: move;
  }

  .start-input-section {
    margin-bottom: 14px;
  }

  .start-input-header,
  .start-input-title,
  .start-input-actions,
  .start-input-row,
  .start-input-details {
    display: flex;
    align-items: center;
  }

  .start-input-header {
    justify-content: space-between;
    min-height: 32px;
  }

  .start-input-title {
    gap: 7px;
    color: var(--color-text-1);
    font-size: 16px;
    font-weight: 600;
  }

  .start-input-caret {
    color: var(--color-text-3);
    font-size: 13px;
  }

  .start-input-info {
    color: var(--color-text-3);
    font-size: 14px;
  }

  .start-input-actions {
    gap: 2px;
  }

  .start-input-list {
    display: flex;
    flex-direction: column;
  }

  .start-input-item {
    overflow-anchor: none;
  }

  .start-input-row {
    gap: 4px;
    min-height: 38px;
    padding: 2px 0;
  }

  .start-input-drag {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 20px;
    padding: 0;
    border: 0;
    background: transparent;
    color: var(--color-text-3);
    cursor: move;
  }

  .start-input-name,
  .start-input-type,
  .start-input-default,
  .start-input-description {
    min-width: 0;
  }

  .start-input-name {
    flex: 1 1 0;
  }

  .start-input-type {
    flex: 0 0 104px;
  }

  .start-input-required {
    flex: 0 0 30px;
    margin: 0;
    text-align: center;
  }

  .start-input-action {
    flex: 0 0 24px;
    padding: 0;
    color: var(--color-text-3);
  }

  .start-input-row > .workflow-hover-hint {
    flex: 0 0 24px;
    justify-content: center;
  }

  .start-input-schema,
  .start-input-details {
    margin: 2px 0 7px 25px;
    padding: 5px 0 5px 9px;
    border-left: 1px solid var(--color-border-2);
  }

  .start-input-details {
    gap: 5px;
    align-items: flex-start;
    flex-wrap: wrap;
  }

  .start-input-description {
    flex: 1 1 100%;
  }

  .start-input-default {
    flex: 1 1 0;
  }
}
</style>
