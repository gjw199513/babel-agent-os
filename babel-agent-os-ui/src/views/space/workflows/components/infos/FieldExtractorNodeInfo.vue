<template>
  <div
    v-if="localVisible"
    id="field-extractor-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-scroll scrollbar-w-none p-3"
  >
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-teal-600 rounded-lg flex-shrink-0">
          <icon-filter />
        </a-avatar>
        <a-input
          v-model="form.title"
          placeholder="请输入标题"
          class="!bg-white text-gray-700 font-semibold px-2"
        />
      </div>
      <!-- 右侧关闭按钮 -->
      <a-button
        type="text"
        size="mini"
        class="!text-gray700 flex-shrink-0"
        @click="() => (localVisible = false)"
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

    <!-- 表单信息 -->
    <a-form size="mini" :model="form" layout="vertical" @submit="onSubmit">
      <!-- 输入参数 -->
      <div class="flex flex-col gap-2 mb-4">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">输入数据</div>
            <WorkflowHoverHint content="选择要处理的数据，可以引用上游节点的输出">
              <icon-question-circle class="text-gray-400" :size="14" />
            </WorkflowHoverHint>
          </div>
          <!-- 右侧新增字段按钮 -->
          <VariableBatchEditor
            v-model:fields="form.inputs"
            variant="reference-only"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            :field-template="{ name: '', type: 'ref', ref: '' }"
          />
        </div>

        <!-- 字段标题 -->
        <div class="flex items-center gap-1 text-xs text-gray-500 mb-2">
          <div class="w-[20%]">参数名</div>
          <div class="w-[25%]">类型</div>
          <div class="w-[47%]">值</div>
          <div class="w-[8%]"></div>
        </div>

        <!-- 循环遍历字段列表 -->
        <template v-for="(input, idx) in form.inputs" :key="idx">
          <CompactVariableRow
            v-model="form.inputs[idx]"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            ref-field="ref"
            :show-type="false"
            :show-mode="false"
            @remove="removeFormInputField(idx)"
          />
        </template>

        <!-- 空数据状态 -->
        <a-empty v-if="!form.inputs || form.inputs.length <= 0" class="my-4">
          该节点暂无输入数据
        </a-empty>
      </div>

      <!-- 输入格式设置 -->
      <div class="mb-4">
        <div class="flex items-center mb-2">
          <div class="w-[120px] flex items-center">
            <span class="text-gray-700 font-semibold mr-1">输入格式</span>
            <WorkflowHoverHint content="选择要处理的数据格式">
              <icon-question-circle class="text-gray-400" :size="14" />
            </WorkflowHoverHint>
          </div>
          <a-select
            v-model="form.input_format"
            :options="formatTypeOptions"
            class="flex-1"
            placeholder="请选择输入格式"
            size="mini"
            allow-clear
          />
        </div>
      </div>

      <!-- 提取路径 -->
      <div class="mb-4">
        <div class="flex items-center mb-2">
          <div class="w-[120px] flex items-center">
            <span class="text-gray-700 font-semibold mr-1">提取路径</span>
            <WorkflowHoverHint :content="getPathHelp()">
              <icon-question-circle class="text-gray-400" :size="14" />
            </WorkflowHoverHint>
          </div>
          <a-input
            v-model="form.extraction_path"
            placeholder="请输入提取路径"
            class="flex-1"
            size="mini"
            allow-clear
          />
        </div>
      </div>

      <!-- 高级选项切换 -->
      <div class="mb-4">
        <div class="flex items-center">
          <div class="w-[120px] flex items-center">
            <span class="text-gray-700 font-semibold mr-1">高级选项</span>
            <WorkflowHoverHint content="设置提取失败时的默认值和数组处理方式">
              <icon-question-circle class="text-gray-400" :size="14" />
            </WorkflowHoverHint>
          </div>
          <a-switch v-model="form.advanced_enabled" size="small" />
        </div>
      </div>

      <!-- 高级选项区域 -->
      <div v-if="form.advanced_enabled" class="pl-4 border-l-2 border-gray-100 mb-4">
        <!-- 默认值 -->
        <div class="mb-3">
          <div class="flex items-center mb-2">
            <div class="w-[120px] flex items-center">
              <span class="text-gray-700 font-semibold mr-1">默认值</span>
              <WorkflowHoverHint content="当提取失败时返回的默认值">
                <icon-question-circle class="text-gray-400" :size="14" />
              </WorkflowHoverHint>
            </div>
            <a-input
              v-model="form.default_value"
              placeholder="提取失败时返回的默认值"
              class="flex-1"
              size="mini"
              allow-clear
            />
          </div>
        </div>

        <!-- 数组处理方式 -->
        <div class="mb-3">
          <div class="flex items-center mb-2">
            <div class="w-[120px] flex items-center">
              <span class="text-gray-700 font-semibold mr-1">数组处理</span>
              <WorkflowHoverHint content="当提取结果为数组时，如何处理数组内容">
                <icon-question-circle class="text-gray-400" :size="14" />
              </WorkflowHoverHint>
            </div>
            <a-select
              v-model="form.array_handling"
              :options="arrayHandlingOptions"
              class="flex-1"
              size="mini"
            />
          </div>
        </div>

        <!-- 连接分隔符 -->
        <div v-if="form.array_handling === 'join'" class="mb-3">
          <div class="flex items-center mb-2">
            <div class="w-[120px] flex items-center">
              <span class="text-gray-700 font-semibold mr-1">连接分隔符</span>
              <WorkflowHoverHint content="当数组处理方式为'连接为字符串'时使用的分隔符">
                <icon-question-circle class="text-gray-400" :size="14" />
              </WorkflowHoverHint>
            </div>
            <a-input
              v-model="form.join_delimiter"
              placeholder="例如: ,"
              class="flex-1"
              size="mini"
              allow-clear
            />
          </div>
        </div>
      </div>

      <!-- 输出参数展示 -->
      <a-divider class="my-4" />
      <div class="flex flex-col gap-2 mb-4">
        <!-- 输出标题 -->
        <div class="font-semibold text-gray-700">输出数据</div>
        <!-- 字段标题 -->
        <div class="text-gray-500 text-xs">参数名</div>

        <!-- 输出展示 -->
        <div class="flex items-center gap-2">
          <div class="text-gray-700">output</div>
          <div class="text-gray-500 bg-gray-200 px-1 py-0.5 rounded">string</div>
        </div>
      </div>

      <!-- 提交按钮 -->
      <a-button
        :loading="loading"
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

<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { getReferencedVariables } from '@/utils/helper'
import CompactVariableRow from '@/components/CompactVariableRow.vue'
import VariableBatchEditor from '@/components/VariableBatchEditor.vue'
import { IconFilter, IconClose, IconQuestionCircle } from '@arco-design/web-vue/es/icon'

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
const { nodes, edges } = useVueFlow()

// 初始化表单数据，确保包含基本属性
const form = ref<Record<string, any>>({
  title: '字段提取器',
  description: '从不同格式的数据中提取字段',
  input_format: 'json',
  extraction_path: '',
  default_value: '',
  array_handling: 'all',
  join_delimiter: ',',
  inputs: [{ name: 'input', type: 'ref', ref: '' }],
  node_type: 'field_extractor',
  advanced_enabled: false,
})

// 使用计算属性创建本地的响应式变量，处理visible属性的双向绑定
const localVisible = computed({
  get: () => props.visible,
  set: (value) => emits('update:visible', value),
})

// 格式类型选项
const formatTypeOptions = [
  { label: 'JSON', value: 'json' },
  { label: 'XML', value: 'xml' },
  { label: '文本 (Text)', value: 'text' },
  { label: 'CSV', value: 'csv' },
  { label: 'Markdown', value: 'markdown' },
]

// 数组处理方式选项
const arrayHandlingOptions = [
  { label: '所有元素', value: 'all' },
  { label: '第一个元素', value: 'first' },
  { label: '最后一个元素', value: 'last' },
  { label: '连接为字符串', value: 'join' },
]

// 2.定义节点可引用的变量选项
const inputRefOptions = computed(() => {
  if (!nodes.value || !edges.value || !props.node.id) {
    return []
  }
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})

// 4.定义移除表单字段函数
const removeFormInputField = (idx: number) => {
  if (!form.value?.inputs || form.value.inputs.length <= 1) {
    Message.warning('至少需要保留一个输入字段')
    return
  }
  form.value.inputs.splice(idx, 1)
}

// 5.根据当前格式类型返回不同的路径帮助信息
const getPathHelp = () => {
  if (!form.value || !form.value.input_format) {
    return '请输入提取路径'
  }

  switch (form.value.input_format) {
    case 'json':
      return '使用JSONPath语法提取字段，例如 $.data.items[0].name'
    case 'xml':
      return '使用XPath语法提取字段，例如 /root/items/item[1]/name'
    case 'text':
      return '使用正则表达式提取内容，例如 (\\d+)'
    case 'csv':
      return '使用单元格引用提取内容，例如 A1:B2 表示从A1到B2的范围，或者A表示整个A列'
    case 'markdown':
      return '使用特殊语法提取内容，例如 heading:2:标题 表示提取二级标题内容，list:1 表示提取第一个列表的所有项，table:1:0,1 表示提取第一个表格第一行第二列'
    default:
      return '请输入提取路径'
  }
}

// 6.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 检查表单是否出现错误，如果出现错误则直接结束
  if (errors) return

  // 保存当前高级选项的折叠状态
  const currentAdvancedState = form.value.advanced_enabled

  // 深度拷贝表单数据内容
  const cloneInputs = cloneDeep(form.value.inputs)

  // 处理输入列表的数据结构
  const processedInputs = cloneInputs.map((input: any) => {
    // 如果引用不存在，返回一个带有空引用的输入
    if (!input.ref) {
      return {
        name: input.name || 'input',
        type: 'string',
        value: {
          type: 'ref',
          content: {
            ref_node_id: '',
            ref_var_name: '',
          },
        },
      }
    }

    // 解析引用信息
    const [ref_node_id, ref_var_name] = (input.ref || '/').split('/')
    return {
      name: input.name || 'input',
      type: 'string',
      value: {
        type: 'ref',
        content: {
          ref_node_id: ref_node_id || '',
          ref_var_name: ref_var_name || '',
        },
      },
    }
  })

  // 构建节点数据
  const nodeData = {
    id: props.node.id,
    title: form.value.title || '字段提取器',
    description: form.value.description || '从不同格式的数据中提取字段',
    input_format: form.value.input_format || 'json',
    extraction_path: form.value.extraction_path || '',
    default_value: form.value.default_value || '',
    array_handling: form.value.array_handling || 'all',
    join_delimiter: form.value.join_delimiter || ',',
    inputs: processedInputs,
    outputs: [
      {
        name: 'output',
        type: 'string',
        value: {
          type: 'generated',
          content: '',
        },
      },
    ],
    node_type: 'field_extractor',
  }

  // 触发更新节点事件
  emits('updateNode', nodeData)

  // 提示用户保存成功
  Message.success('字段提取器配置已保存')

  // 在下一个事件循环中恢复高级选项的状态
  setTimeout(() => {
    if (form.value) {
      form.value.advanced_enabled = currentAdvancedState
    }
  }, 0)
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

// 监听节点数据变化
watch(
  () => props.node?.data,
  (newNodeData) => {
    if (!newNodeData) return

    const cloneNodeData = cloneDeep(newNodeData)

    // 处理输入变量
    let mappedInputs = []
    if (cloneNodeData.inputs && cloneNodeData.inputs.length > 0) {
      mappedInputs = cloneNodeData.inputs.map((input: any) => {
        if (!input) return { name: 'input', type: 'ref', ref: '' }

        let ref = ''
        if (input.value?.type === 'ref' && input.value?.content) {
          ref = `${input.value.content.ref_node_id || ''}/${input.value.content.ref_var_name || ''}`
        }

        return {
          name: input.name || 'input',
          type: 'ref',
          ref: ref,
        }
      })
    } else {
      mappedInputs = [{ name: 'input', type: 'ref', ref: '' }]
    }

    // 保存当前高级选项状态
    const currentAdvancedEnabled = form.value?.advanced_enabled

    // 计算是否有高级选项值
    const hasAdvancedOptions =
      cloneNodeData.default_value ||
      (cloneNodeData.array_handling && cloneNodeData.array_handling !== 'all') ||
      cloneNodeData.join_delimiter

    // 更新表单数据
    form.value = {
      id: props.node.id,
      type: props.node.type,
      title: cloneNodeData.title || '字段提取器',
      description: cloneNodeData.description || '从不同格式的数据中提取字段',
      input_format: cloneNodeData.input_format || 'json',
      extraction_path: cloneNodeData.extraction_path || '',
      default_value: cloneNodeData.default_value || '',
      array_handling: cloneNodeData.array_handling || 'all',
      join_delimiter: cloneNodeData.join_delimiter || ',',
      inputs: mappedInputs,
      node_type: 'field_extractor',
      // 如果之前已设置，就保留原来的状态，否则根据是否有高级选项值来决定
      advanced_enabled:
        currentAdvancedEnabled !== undefined ? currentAdvancedEnabled : hasAdvancedOptions,
    }
  },
  { immediate: true, deep: true },
)
</script>

<style scoped>
.scrollbar-w-none {
  scrollbar-width: none;
}

.scrollbar-w-none::-webkit-scrollbar {
  display: none;
}

:deep(.arco-btn) {
  border-radius: 4px;
}

:deep(.arco-radio-button) {
  border-radius: 4px;
  margin-right: 4px;
  margin-bottom: 4px;
  border: 1px solid #e5e7eb;
}

:deep(.arco-radio-button:first-child) {
  border-radius: 4px;
}

:deep(.arco-radio-button:last-child) {
  border-radius: 4px;
}

:deep(.arco-radio-button-checked) {
  border-color: #165dff;
}

:deep(.arco-form-item) {
  margin-bottom: 16px;
}
</style>
