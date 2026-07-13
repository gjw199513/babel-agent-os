<script setup lang="ts">
import { ref, watch } from 'vue'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { cloneDeep } from 'lodash'
import { useI18n } from 'vue-i18n'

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
const emits = defineEmits(['updateNode'])
const { t } = useI18n()
const form = ref<Record<string, any>>({})
const variableTypes = [
  { label: 'STRING', value: 'string' },
  { label: 'TEXT', value: 'text' },
  { label: 'INT', value: 'int' },
  { label: 'FLOAT', value: 'float' },
  { label: 'BOOLEAN', value: 'boolean' },
  { label: 'DATE（日期）', value: 'date' },
  { label: 'DATETIME（日期时间）', value: 'datetime' },
  { label: 'JSON', value: 'json' },
  { label: 'OBJECT', value: 'object' },
  { label: 'MAP', value: 'map' },
  { label: 'LIST[STRING]', value: 'list[string]' },
  { label: 'LIST[INT]', value: 'list[int]' },
  { label: 'LIST[FLOAT]', value: 'list[float]' },
  { label: 'LIST[BOOLEAN]', value: 'list[boolean]' },
  { label: 'FILE（支持图片、文档等）', value: 'file' },
  { label: 'LIST[FILE]（支持图片、文档等）', value: 'list[file]' },
]

const serializeProperties = (properties: Record<string, any> | undefined) => {
  return JSON.stringify(properties || {}, null, 2)
}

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

const parseDefaultContent = (input: Record<string, any>) => {
  if (input.type === 'boolean') {
    if (typeof input.default_content === 'string') {
      return input.default_content.toLowerCase() === 'true'
    }
    return Boolean(input.default_content)
  }
  if (input.type === 'int') {
    return input.default_content === '' || input.default_content === null || input.default_content === undefined
      ? 0
      : parseInt(input.default_content, 10)
  }
  if (input.type === 'float') {
    return input.default_content === '' || input.default_content === null || input.default_content === undefined
      ? 0
      : parseFloat(input.default_content)
  }
  if (!['json', 'object', 'map', 'file'].includes(input.type) && !input.type?.startsWith('list[')) {
    return input.default_content ?? ''
  }
  if (input.default_content === '' || input.default_content === undefined || input.default_content === null) {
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
  input.meta = input.meta || {}
  if (input.type !== 'list[file]') delete input.meta.directory_upload
}

// 2.定义添加字段函数
const addFormInputField = () => {
  form.value?.inputs.push({
    name: '',
    type: 'string',
    description: '',
    required: true,
    value: { type: 'literal', content: '' },
    meta: {},
    properties: {},
    properties_text: '{}',
    default_content: '',
  })
  Message.success('新增输入字段成功')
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
      if (normalizedInput.type === 'object') {
        normalizedInput.properties = JSON.parse(normalizedInput.properties_text || '{}')
      } else {
        normalizedInput.properties = normalizedInput.properties || {}
      }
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
      })),
    }
  },
  { immediate: true },
)

// 6.拖拽相关函数
const dragItem = ref<number | null>(null)

// 开始拖拽时记录被拖拽的项索引
const onDragStart = (index: number, event: DragEvent) => {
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
</script>

<template>
  <div v-if="props.visible" id="start-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-scroll scrollbar-w-none p-3">
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-blue-700 rounded-lg flex-shrink-0">
          <icon-home />
        </a-avatar>
        <a-input v-model:model-value="form.title" placeholder="请输入标题"
          class="!bg-white text-gray-700 font-semibold px-2" />
      </div>
      <!-- 右侧关闭按钮 -->
      <a-button type="text" size="mini" class="!text-gray700 flex-shrink-0">
        <template #icon>
          <icon-close />
        </template>
      </a-button>
    </div>
    <!-- 描述信息 -->
    <a-textarea :auto-size="{ minRows: 3, maxRows: 5 }" v-model="form.description"
      class="rounded-lg text-gray-700 !text-xs" placeholder="输入描述..." />
    <!-- 分隔符 -->
    <a-divider class="my-2" />
    <!-- 输入数据容器 -->
    <div class="">
      <!-- 容器header -->
      <div class="flex items-center justify-between mb-2">
        <!-- 左侧标题 -->
        <div class="flex items-center gap-2 text-gray-700 font-semibold">
          <div class="">输入参数</div>
          <a-tooltip content="定义组件运行时的输入参数，大模型调用该组件时，将根据此信息抽取输入参数。可拖动参数调整顺序。">
            <icon-question-circle />
          </a-tooltip>
        </div>
      </div>
      <!-- 输入数据列表容器 -->
      <div class="flex flex-col gap-2">
        <!-- 输入数据表单 -->
        <a-form :model="form" size="mini" auto-label-width @submit="onSubmit">
          <div class="flex flex-col gap-2">
            <!-- 有数据UI -->
            <div v-for="(input, idx) in form.inputs" :key="idx" class="bg-gray-50 rounded-lg p-3" @dragover="onDragOver"
              @drop="onDrop(idx)">
              <!-- 变量标题 -->
              <div class="flex items-center justify-between mb-2">
                <!-- 标题 -->
                <div class="flex items-center gap-2 flex-1">
                  <div draggable="true" @dragstart="onDragStart(idx, $event)" @dragend="onDragEnd" class="cursor-move">
                    <icon-drag-dot-vertical :size="16" class="text-gray-400" />
                  </div>
                  <icon-paste :size="16" />
                  <div class="text-gray-700 font-semibold line-clamp-1 break-all">
                    {{ input.name }}
                  </div>
                </div>
                <!-- 删除按钮 -->
                <a-button size="mini" type="text" class="!text-gray-700 flex-shrink-0"
                  @click="() => removeFormInputField(idx)">
                  <template #icon>
                    <icon-close />
                  </template>
                </a-button>
              </div>
              <!-- 变量字段 -->
              <a-form-item :field="`inputs[${idx}].name`" label="参数名称" required asterisk-position="end">
                <a-input v-model="input.name" size="small" placeholder="请输入变量名称" />
              </a-form-item>
              <a-form-item :field="`inputs[${idx}].type`" label="变量类型" required asterisk-position="end">
                <a-select size="mini" v-model="input.type" :options="variableTypes" @change="() => handleTypeChange(input)" />
              </a-form-item>
              <a-form-item :field="`inputs[${idx}].default_content`" label="默认值">
                <a-switch v-if="input.type === 'boolean'" v-model="input.default_content" size="small" />
                <a-input-number
                  v-else-if="['int', 'float'].includes(input.type)"
                  v-model="input.default_content"
                  size="small"
                  :precision="input.type === 'int' ? 0 : undefined"
                  placeholder="请输入默认数值"
                  class="w-full"
                />
                <a-textarea
                  v-else-if="['json', 'object', 'map', 'file'].includes(input.type) || input.type.startsWith('list[')"
                  v-model="input.default_content"
                  :auto-size="{ minRows: 3, maxRows: 8 }"
                  size="small"
                  placeholder="请输入合法 JSON 默认值"
                />
                <a-input v-else v-model="input.default_content" size="small" placeholder="请输入默认值" />
              </a-form-item>
              <a-form-item
                v-if="input.type === 'object'"
                :field="`inputs[${idx}].properties_text`"
                label="子属性结构"
              >
                <a-textarea
                  v-model="input.properties_text"
                  :auto-size="{ minRows: 5, maxRows: 10 }"
                  size="small"
                  placeholder='例如 {"company_name":{"name":"company_name","type":"string","description":"公司名称","required":true}}'
                />
              </a-form-item>
              <a-form-item :field="`inputs[${idx}].description`" label="参数描述" required asterisk-position="end">
                <a-textarea :auto-size="{ minRows: 3, maxRows: 3 }" v-model="input.description" size="small"
                  placeholder="请准确描述该参数锁代表的含义，这将帮助大模型更好理解用户意图。" />
              </a-form-item>
              <a-form-item v-if="input.type === 'list[file]'" :label="t('localFiles.folderSelection')">
                <a-switch v-model="input.meta.directory_upload" size="small" />
              </a-form-item>
              <a-form-item :field="`inputs[${idx}].required`" label="是否必填" required asterisk-position="end">
                <a-switch size="small" v-model="input.required" />
              </a-form-item>
            </div>
            <!-- 没数据UI -->
            <a-empty v-if="form?.inputs.length <= 0" class="my-4">该节点暂无输入数据</a-empty>

            <!-- 新增字段按钮 -->
            <a-button type="dashed" size="small" class="rounded-lg mb-2" @click="() => addFormInputField()">
              <template #icon>
                <icon-plus />
              </template>
              添加输入参数
            </a-button>

            <!-- 保存按钮 -->
            <a-button :loading="props.loading" type="primary" size="small" html-type="submit" long class="rounded-lg">
              保存
            </a-button>
          </div>
        </a-form>
      </div>
    </div>
  </div>
</template>

<style>
#start-node-info {
  .arco-textarea {
    @apply !text-xs;
  }

  .cursor-move {
    cursor: move;
  }
}
</style>
