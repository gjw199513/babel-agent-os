<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { v4 } from 'uuid'
import { getReferencedVariables } from '@/utils/helper'
import { useGetWorkflowsWithPage } from '@/hooks/use-workflow'
import { Message, type ValidatedError } from '@arco-design/web-vue'
import { getWorkflow, getDraftGraph } from '@/services/workflow'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import CompactVariableRow from '@/components/CompactVariableRow.vue'

// 定义接口
interface ReferenceOption {
  value: string
  label: string
  type: string
}

interface ReferenceGroup {
  title: string
  id: string
  options: ReferenceOption[]
}

interface WorkflowMeta {
  id: string
  name: string
  icon?: string
  description?: string
}

// 子工作流输出结构定义
interface SubworkflowOutput {
  name: string
  type: string
  description?: string
}

interface WorkflowSchema {
  inputs: SubworkflowOutput[]
  outputs: SubworkflowOutput[]
}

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
const route = useRoute()
const workflowsModalVisible = ref(false)
const form = ref<Record<string, any>>({
  title: '',
  description: '',
  inputs: [],
  outputs: [],
  workflows: [],
  termination_conditions: [],
  termination_operator_mode: 'or',
  max_loops: 100,
})
const { nodes, edges } = useVueFlow()

// 新增：加载工作流 hook
const {
  loading: getWorkflowsWithPageLoading,
  paginator,
  workflows: originWorkflows,
  loadWorkflows,
} = useGetWorkflowsWithPage()
const workflows = computed(() => {
  return originWorkflows.value.filter((item) => item.id !== route.params?.workflow_id)
})

// 2.定义节点可引用的变量选项 (输入需要 list 类型)
const inputRefOptions = computed(() => {
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})
const variableTypeOptions = [
  { label: 'STRING', value: 'string' },
  { label: 'INT', value: 'int' },
  { label: 'FLOAT', value: 'float' },
  { label: 'BOOLEAN', value: 'boolean' },
  { label: 'DATE', value: 'date' },
  { label: 'DATETIME', value: 'datetime' },
  { label: 'LIST[STRING]', value: 'list[string]' },
  { label: 'LIST[INT]', value: 'list[int]' },
  { label: 'LIST[FLOAT]', value: 'list[float]' },
  { label: 'LIST[BOOLEAN]', value: 'list[boolean]' },
]

// 终止条件变量选项
interface ConditionOption {
  label: string
  value: string
  type: string
}

const conditionVariableOptions = computed<ConditionOption[]>(() => {
  const options: ConditionOption[] = []

  // 只添加子工作流输出字段到选项中
  if (subworkflowOutputSchema.value.length > 0) {
    // 添加子工作流字段
    subworkflowOutputSchema.value.forEach((field) => {
      options.push({
        label: field.label || `result.${field.name}`,
        value: `result.${field.value || field.name}`,
        type: field.type,
      })
    })
  } else {
    // 如果没有子工作流输出字段，添加一个提示选项
    options.push({
      label: '请先选择子工作流',
      value: '',
      type: 'string',
    })
  }

  return options
})

// 获取特定条件行的操作符选项
const getConditionOperators = (variable_selector: string) => {
  // 定义操作符常量
  const STRING_OPERATORS = [
    { label: '包含', value: 'contains' },
    { label: '不包含', value: 'not_contains' },
    { label: '开始是', value: 'start_with' },
    { label: '结束是', value: 'end_with' },
    { label: '是', value: 'is' },
    { label: '不是', value: 'is_not' },
    { label: '为空', value: 'is_empty' },
    { label: '不为空', value: 'is_not_empty' },
  ]

  const NUMBER_OPERATORS = [
    { label: '==', value: '==' },
    { label: '!=', value: '!=' },
    { label: '>', value: '>' },
    { label: '<', value: '<' },
    { label: '>=', value: '>=' },
    { label: '<=', value: '<=' },
    { label: '为空', value: 'is_empty' },
    { label: '不为空', value: 'is_not_empty' },
  ]

  const BOOLEAN_OPERATORS = [
    { label: '是', value: 'is' },
    { label: '不是', value: 'is_not' },
    { label: '为空', value: 'is_empty' },
    { label: '不为空', value: 'is_not_empty' },
  ]

  // 查找选中的变量
  const selectedVar = conditionVariableOptions.value.find((v) => v.value === variable_selector)
  if (!selectedVar || !selectedVar.type) {
    return STRING_OPERATORS // 默认返回字符串操作符
  }

  // 根据变量类型返回不同操作符
  const varType = selectedVar.type.toLowerCase()

  // 处理数值类型
  if (
    varType === 'number' ||
    varType === 'int' ||
    varType === 'float' ||
    varType.includes('number') ||
    varType.includes('int') ||
    varType.includes('float')
  ) {
    return NUMBER_OPERATORS
  }

  // 处理布尔类型
  if (varType === 'boolean' || varType.includes('bool')) {
    return BOOLEAN_OPERATORS
  }

  // 处理字符串类型
  return STRING_OPERATORS
}

// 是否显示条件值输入框
const showConditionValueInput = (operator: string) => {
  return !['is_empty', 'is_not_empty'].includes(operator)
}

// 监听变量选择器变化，并更新操作符为对应类型的第一个选项
const handleVariableSelectorChange = (variable_selector: unknown, condition: any) => {
  const selector = String(variable_selector ?? '')
  // 获取新变量类型的操作符列表
  const operatorOptions = getConditionOperators(selector)
  // 如果操作符列表不为空，则设置为第一个操作符
  if (operatorOptions.length > 0) {
    condition.operator = operatorOptions[0].value
  }
}

// 3. 添加/删除终止条件
const addCondition = () => {
  // 默认选择第一个可用的变量选择器
  const defaultSelector =
    conditionVariableOptions.value.length > 0
      ? conditionVariableOptions.value[0].value
      : 'result.out'

  // 获取默认变量类型的操作符列表
  const operatorOptions = getConditionOperators(defaultSelector)
  // 默认选择第一个操作符
  const defaultOperator = operatorOptions.length > 0 ? operatorOptions[0].value : 'is'

  form.value.termination_conditions.push({
    id: v4(), // 前端使用的临时 ID
    variable_selector: defaultSelector, // 默认选择第一个可用变量
    operator: defaultOperator, // 默认选择对应类型的第一个操作符
    value: '',
  })
}

const removeCondition = (index: number) => {
  form.value.termination_conditions.splice(index, 1)
}

// --- 新增：工作流选择相关函数 (来自 IterationNodeInfo) ---
// 滚动数据分页处理器
const handleScroll = async (event: Event) => {
  // 需要确保 event.target 存在并且是 HTMLElement
  const target = event.target as HTMLElement | null
  if (!target) return

  const { scrollTop, scrollHeight, clientHeight } = target
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (getWorkflowsWithPageLoading.value) return
    await loadWorkflows()
  }
}

// 取消绑定工作流函数
const removeWorkflow = (idx: number) => {
  form.value.workflows.splice(idx, 1)
}

// 工作流选择处理器
const handleSelectWorkflow = (idx: number) => {
  const workflow = workflows.value[idx]
  if (form.value.workflows.some((activateWorkflow: any) => activateWorkflow.id === workflow.id)) {
    form.value.workflows = form.value.workflows.filter(
      (activateWorkflow: any) => activateWorkflow.id !== workflow.id,
    )
  } else {
    if (form.value.workflows.length >= 1) {
      Message.warning('循环节点最多只能引用一个工作流')
      return
    }
    form.value.workflows.push({
      id: workflow.id,
      name: workflow.name,
      icon: workflow.icon,
      description: workflow.description,
    })
  }
}
// --- 结束：工作流选择相关函数 ---

// 4.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  if (errors) return

  const cloneInputs = cloneDeep(form.value.inputs)
  const cloneWorkflows = cloneDeep(form.value.workflows) // 用于获取 workflow_ids
  const cloneConditions = cloneDeep(form.value.termination_conditions)

  // 构建后端所需的 inputs 结构
  const backendInputs = cloneInputs.map((input: any) => {
    // 循环节点的输入固定为 iterator，且必须是列表类型
    const variableDataType =
      input.type === 'ref'
        ? inputRefOptions.value
            .flatMap((group) => group.options)
            .find((opt) => opt.value === input.ref)?.type || 'list[string]' // 从引用选项获取类型，默认为 list[string]
        : input.type // 使用UI选择的字面量类型，也应该是 list[...]

    // 确保最终类型是列表类型
    const finalDataType = variableDataType.startsWith('list') ? variableDataType : 'list[string]'

    if (input.type === 'ref') {
      const [ref_node_id, ref_var_name] = (input.ref || '/').split('/')
      return {
        name: input.name, // 'iterator'
        type: finalDataType, // 正确的数据类型，如 'list[string]'
        value: {
          type: 'ref', // 值的来源类型
          content: {
            ref_node_id: ref_node_id || '',
            ref_var_name: ref_var_name || '',
          },
        },
        required: true,
      }
    } else {
      // 如果是字面量输入，类型也必须是 list
      return {
        name: input.name, // 'iterator'
        type: finalDataType, // 确保是列表类型
        value: {
          type: 'literal', // 值的来源类型
          content: input.content, // 字面量列表内容
        },
        required: true,
      }
    }
  })

  // 构建后端所需的 outputs 结构 (固定)
  const backendOutputs = [
    {
      name: 'outputs', // 统一输出名称
      type: 'list[string]', // 类型应与子工作流输出匹配，或更通用，这里暂时硬编码
      value: { type: 'generated', content: null },
    },
  ]

  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    // --- 更新的部分 ---
    inputs: backendInputs,
    outputs: backendOutputs,
    workflow_ids: cloneWorkflows.map((wf: WorkflowMeta) => wf.id),
    meta: { workflows: cloneWorkflows }, // 保留 meta 用于前端显示
    termination_conditions: cloneConditions.map((cond: any) => ({
      variable_selector: cond.variable_selector,
      operator: cond.operator,
      value: cond.value,
    })),
    termination_operator_mode: form.value.termination_operator_mode || 'or', // 添加条件组合模式
    max_loops: form.value.max_loops,
    node_type: 'loop', // 确保节点类型正确设置
    // --- 结束更新的部分 ---
  })
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

// 5.监听数据，将数据映射到表单模型上
watch(
  () => props.node,
  (newNode) => {
    if (!newNode || !newNode.data) return

    const nodeData = newNode.data
    // 确保节点类型正确设置
    if (!nodeData.node_type) {
      nodeData.node_type = 'loop'
    }

    const cloneInputs = cloneDeep(nodeData.inputs || [])
    const cloneOutputs = cloneDeep(nodeData.outputs || []) // 虽然固定，但保持一致性
    const cloneWorkflows = cloneDeep(nodeData.meta?.workflows || [])
    const cloneConditions = cloneDeep(nodeData.termination_conditions || [])

    // 映射输入
    const mappedInputs = cloneInputs.map((input: any) => {
      let ref = ''
      let refExists = false

      if (input.value?.type === 'ref' && input.value?.content) {
        ref = `${input.value.content.ref_node_id}/${input.value.content.ref_var_name}`
        // 校验引用是否存在
        for (const group of inputRefOptions.value) {
          if (group.options && group.options.some((opt: ReferenceOption) => opt.value === ref)) {
            refExists = true
            break
          }
        }
      }

      return {
        name: input.name,
        type: input.value.type === 'ref' ? 'ref' : input.type, // 数据类型
        content: input.value.type === 'literal' ? input.value.content : '', // 变量值内容
        ref: input.value.type === 'ref' && refExists ? ref : '', // 变量引用信息，存储引用路径
      }
    })

    // 如果 mappedInputs 为空，确保有一个默认输入项用于 UI 显示
    if (mappedInputs.length === 0) {
      mappedInputs.push({ name: 'inputs', type: 'ref', content: '', ref: '' })
    }

    // 确保只有 outputs 输出
    const mappedOutputs = [
      {
        name: 'outputs',
        type: cloneOutputs?.[0]?.type || 'list[string]', // 从现有数据获取类型，或默认
        value: { type: 'generated', content: null }, // 输出值由后端生成
      },
    ]

    // 处理终止条件，添加前端ID并确保操作符与变量类型匹配
    const mappedConditions = cloneConditions.map((cond: any) => {
      const condWithId = { ...cond, id: v4() }

      // 确保操作符与变量类型匹配
      // 这里不立即生效是因为conditionVariableOptions可能还未更新
      // 在subworkflowOutputSchema watch中会触发更新

      return condWithId
    })

    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: nodeData.title || '',
      description: nodeData.description || '',
      inputs: mappedInputs,
      outputs: mappedOutputs,
      workflows: cloneWorkflows,
      termination_conditions: mappedConditions,
      termination_operator_mode: nodeData.termination_operator_mode || 'or',
      max_loops: nodeData.max_loops ?? 100,
    }
  },
  { immediate: true, deep: true },
)

// 新增：组件挂载时加载工作流
onMounted(() => {
  loadWorkflows('', 'published', true)
})

// 处理用户创建自定义result属性
const handleCreateResultSelector = (val: string) => {
  // 如果用户创建的值已经包含result.前缀，直接使用
  if (val.startsWith('result.')) {
    return val
  }
  // 否则自动添加result.前缀
  return `result.${val}`
}

// 子工作流输出结构状态
const subworkflowLoading = ref(false)
const subworkflowOutputSchema = ref<{ name: string; value: string; type: string; label: string }[]>(
  [],
)
const subworkflowCommonResultFields = ref([
  { name: 'out', value: 'out', type: 'string', label: '输出 (out)' },
])

// 新增：加载工作流输出结构
const loadWorkflowSchema = async (workflowId: string) => {
  if (!workflowId) {
    subworkflowOutputSchema.value = []
    return
  }

  try {
    subworkflowLoading.value = true
    // 获取工作流图结构
    const response = await getDraftGraph(workflowId)

    // 尝试找到工作流的结束节点，它通常包含输出结构
    if (response.data) {
      // 临时存储解析的输出结构
      const outputFields: { name: string; value: string; type: string; label: string }[] = []

      // 查找end节点并获取其输出定义
      if (response.data.nodes && Array.isArray(response.data.nodes)) {
        // 找到类型为end的节点
        const endNode = response.data.nodes.find((node: any) => node.node_type === 'end')

        if (endNode && endNode.outputs && Array.isArray(endNode.outputs)) {
          // 解析end节点的输出字段
          endNode.outputs.forEach((output: any) => {
            outputFields.push({
              name: output.name,
              value: output.name,
              type: output.type || 'string',
              label: `${output.name} (result.${output.name})`,
            })
          })
        }
      }

      // 如果找到了输出字段，使用它们
      if (outputFields.length > 0) {
        subworkflowOutputSchema.value = outputFields
      } else {
        // 如果无法获取确切的输出结构，使用通用字段
        subworkflowOutputSchema.value = subworkflowCommonResultFields.value
      }
    }
  } catch (error) {
    // 使用通用的结果字段作为回退
    subworkflowOutputSchema.value = subworkflowCommonResultFields.value
  } finally {
    subworkflowLoading.value = false
  }
}

// 在setup函数内，其他代码之后
watch(
  () => form.value.workflows,
  async (newWorkflows) => {
    if (newWorkflows && newWorkflows.length > 0) {
      const workflowId = newWorkflows[0].id
      await loadWorkflowSchema(workflowId)
    } else {
      subworkflowOutputSchema.value = subworkflowCommonResultFields.value
    }
  },
  { immediate: true, deep: true },
)

// 监听子工作流输出结构变化，更新终止条件的操作符
watch(
  () => subworkflowOutputSchema.value,
  () => {
    // 更新所有终止条件操作符以匹配变量类型
    if (form.value.termination_conditions && form.value.termination_conditions.length > 0) {
      form.value.termination_conditions.forEach((condition) => {
        // 获取当前变量选择器对应的操作符列表
        const operatorOptions = getConditionOperators(condition.variable_selector)

        // 检查当前操作符是否在新的操作符列表中
        const operatorExists = operatorOptions.some((op) => op.value === condition.operator)

        // 如果当前操作符不适用于新的变量类型，则更新为新类型的第一个操作符
        if (!operatorExists && operatorOptions.length > 0) {
          condition.operator = operatorOptions[0].value
        }
      })
    }
  },
  { deep: true },
)
</script>

<template>
  <div
    v-if="props.visible"
    id="loop-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-y-auto scrollbar-w-none p-3"
  >
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-purple-700 rounded-lg flex-shrink-0">
          <icon-loop :size="18" />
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
        class="!text-gray-700 flex-shrink-0"
        @click="() => emits('update:visible', false)"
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
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">输入数据</div>
            <WorkflowHoverHint
              content="传递给循环的数据，参数类型必须是列表型数据，支持列表型string/int/float/bool数据。"
            >
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
        </div>
        <div v-for="(input, idx) in form?.inputs" :key="idx" class="border-b border-gray-100">
          <CompactVariableRow
            v-model="form.inputs[idx]"
            :type-options="variableTypeOptions"
            :reference-options="inputRefOptions"
            mode-field="type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            :editable-name="false"
            :show-delete="false"
          />
        </div>
      </div>

      <a-divider class="my-4" />

      <!-- 循环工作流 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">循环工作流</div>
            <WorkflowHoverHint content="绑定需要循环的工作流，最多可以绑定一个工作流进行循环处理。">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <!-- 右侧绑定工作流按钮 -->
          <a-button
            size="mini"
            type="text"
            class="!text-gray-700"
            @click="() => (workflowsModalVisible = true)"
          >
            <template #icon>
              <icon-plus />
            </template>
          </a-button>
        </div>
        <div v-if="form.workflows?.length > 0" class="flex flex-col gap-1">
          <div
            v-for="(workflow, idx) in form.workflows"
            :key="workflow.id"
            class="flex items-center justify-between bg-white p-3 rounded-lg cursor-pointer hover:shadow-sm group border"
          >
            <!-- 左侧工作流信息 -->
            <div class="flex items-center gap-2">
              <!-- 图标 -->
              <WorkbenchAssetVisual :name="workflow.name" :image="workflow.icon" :size="36" />
              <!-- 名称与描述信息 -->
              <div class="flex flex-col flex-1 gap-1 h-9">
                <div class="text-gray-700 font-bold leading-[18px] line-clamp-1 break-all">
                  {{ workflow.name }}
                </div>
                <div class="text-gray-500 text-xs line-clamp-1 break-all">
                  {{ workflow.description }}
                </div>
              </div>
            </div>
            <!-- 右侧删除按钮 -->
            <a-button
              size="mini"
              type="text"
              class="hidden group-hover:block flex-shrink-0 ml-2 !text-red-700 rounded"
              @click="() => removeWorkflow(idx)"
            >
              <template #icon>
                <icon-delete />
              </template>
            </a-button>
          </div>
        </div>
        <div v-else class="text-xs text-gray-500 leading-[22px]">
          执行循环的工作流，循环节点最多支持绑定 1 个已发布工作流。
        </div>
      </div>

      <a-divider class="my-4" />

      <!-- 循环终止条件 -->
      <div class="flex flex-col gap-2">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">循环终止条件</div>
            <WorkflowHoverHint
              content="当满足任意一个条件时，循环将提前终止。可以基于循环索引 (index) 或子工作流的输出来设置条件。"
            >
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <a-button size="mini" type="text" class="!text-gray-700" @click="addCondition">
            <template #icon>
              <icon-plus />
            </template>
          </a-button>
        </div>
        <div
          v-if="form.termination_conditions.length === 0"
          class="text-xs text-gray-500 leading-[22px]"
        >
          无终止条件，将完整循环或达到最大次数
        </div>
        <div v-else class="flex flex-col gap-1">
          <!-- 条件组合模式选择器 -->
          <div v-if="form.termination_conditions.length > 1" class="mb-2">
            <a-radio-group
              v-model="form.termination_operator_mode"
              :options="[
                { label: 'AND (全部满足)', value: 'and' },
                { label: 'OR (任一满足)', value: 'or' },
              ]"
            />
          </div>

          <div
            v-for="(condition, index) in form.termination_conditions"
            :key="condition.id"
            class="flex items-center justify-between bg-white p-2 rounded-lg cursor-pointer hover:shadow-sm group border"
          >
            <!-- 条件配置项 -->
            <div class="flex items-center gap-2 flex-1">
              <a-select
                v-model="condition.variable_selector"
                placeholder="选择变量"
                size="mini"
                class="w-[100px]"
                :options="conditionVariableOptions"
                allow-create
                allow-search
                @create="handleCreateResultSelector"
                @change="(val) => handleVariableSelectorChange(val, condition)"
              >
                <template #create="{ val }">
                  <span>创建 "result.{{ val }}"</span>
                </template>
              </a-select>
              <a-select
                v-model="condition.operator"
                placeholder="操作符"
                size="mini"
                class="w-[100px]"
                :options="getConditionOperators(condition.variable_selector)"
              />
              <a-input
                v-if="showConditionValueInput(condition.operator)"
                v-model="condition.value"
                placeholder="比较值"
                size="mini"
                class="flex-1"
              />
            </div>
            <!-- 删除按钮 -->
            <a-button
              size="mini"
              type="text"
              class="hidden group-hover:block flex-shrink-0 ml-2 !text-red-700 rounded"
              @click="() => removeCondition(index)"
            >
              <template #icon>
                <icon-delete />
              </template>
            </a-button>
          </div>
        </div>
      </div>

      <a-divider class="my-4" />

      <!-- 最大循环次数 -->
      <div class="flex flex-col gap-2">
        <div class="flex items-center gap-2 text-gray-700 font-semibold">
          <div class="">最大循环次数</div>
          <WorkflowHoverHint content="防止无限循环的安全设置，达到次数后将强制终止循环。">
            <icon-question-circle />
          </WorkflowHoverHint>
        </div>
        <a-input-number
          v-model="form.max_loops"
          placeholder="输入最大次数"
          :min="1"
          class="w-full"
        />
      </div>

      <a-divider class="my-4" />

      <!-- 输出参数 -->
      <div class="flex flex-col gap-2">
        <!-- 输出标题 -->
        <div class="font-semibold text-gray-700">输出数据</div>
        <!-- 字段标题 -->
        <div class="text-gray-500 text-xs">参数名</div>
        <!-- 输出参数列表 -->
        <div v-if="form?.outputs?.[0]" class="flex flex-col gap-2">
          <!-- 直接显示第一个（也是唯一一个）输出 -->
          <div class="flex items-center gap-2">
            <div class="text-gray-700">{{ form.outputs[0].name }}</div>
            <div class="text-gray-500 bg-gray-200 px-1 py-0.5 rounded">
              {{ form.outputs[0].type }}
            </div>
          </div>
        </div>
      </div>

      <a-divider class="my-4" />

      <!-- 保存按钮 -->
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

    <!-- 工作流选择模态框 -->
    <a-modal
      v-model:visible="workflowsModalVisible"
      hide-title
      :footer="false"
      :width="400"
      modal-class="h-[calc(100vh-32px)]"
      @cancel="() => (workflowsModalVisible = false)"
    >
      <!-- 顶部标题 -->
      <div class="flex items-center justify-between mb-6">
        <div class="text-lg font-bold text-gray-700">选择循环工作流</div>
        <a-button
          type="text"
          class="!text-gray-700"
          size="small"
          @click="() => (workflowsModalVisible = false)"
        >
          <template #icon>
            <icon-close />
          </template>
        </a-button>
      </div>
      <!-- 中间工作流容器 -->
      <div class="h-[calc(100vh-180px)] mb-4 overflow-scroll scrollbar-w-none">
        <a-spin
          :loading="getWorkflowsWithPageLoading"
          class="block h-full w-full scrollbar-w-none overflow-scroll"
          @scroll="handleScroll"
        >
          <!-- 工作流列表 -->
          <div class="flex flex-col gap-2">
            <!-- 有数据UI状态 -->
            <div
              v-for="(workflow, idx) in workflows"
              :key="workflow.id"
              :class="`flex items-center gap-2 border px-3 py-2 rounded-lg cursor-pointer hover:bg-blue-50 hover:border-blue-700 ${
                form.workflows.some((activateWorkflow: any) => activateWorkflow.id === workflow.id)
                  ? 'bg-blue-50 border-blue-700'
                  : ''
              }`"
              @click="() => handleSelectWorkflow(idx)"
            >
              <WorkbenchAssetVisual :name="workflow.name" :image="workflow.icon" :size="24" />
              <div class="line-clamp-1 text-gray-500 flex-1">{{ workflow.name }}</div>
            </div>
            <!-- 无数据UI状态 -->
            <a-empty
              v-if="workflows.length === 0"
              description="没有可用的工作流"
              class="h-[400px] flex flex-col items-center justify-center"
            />
          </div>
          <!-- 加载器 -->
          <a-row
            v-if="
              paginator.total_page >= 2 &&
              (getWorkflowsWithPageLoading || paginator.current_page > paginator.total_page)
            "
          >
            <!-- 加载数据中 -->
            <a-col v-if="getWorkflowsWithPageLoading" :span="24" class="!text-center">
              <a-space class="my-4">
                <a-spin />
                <div class="text-gray-400">加载中</div>
              </a-space>
            </a-col>
            <!-- 数据加载完成 -->
            <a-col v-else :span="24" class="!text-center">
              <div class="text-gray-400 my-4">没有更多数据了</div>
            </a-col>
          </a-row>
        </a-spin>
      </div>
      <!-- 底部选中工作流及按钮 -->
      <div class="flex items-center justify-between">
        <!-- 左侧提示文字 -->
        <div class="">{{ form.workflows.length }} 个工作流被选中</div>
        <!-- 按钮组 -->
        <a-space :size="12">
          <a-button
            type="primary"
            class="rounded-lg"
            @click="() => (workflowsModalVisible = false)"
          >
            确定
          </a-button>
        </a-space>
      </div>
    </a-modal>
  </div>
</template>

<style scoped></style>
