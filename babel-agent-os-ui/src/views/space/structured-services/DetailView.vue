<template>
  <div class="assistant-detail-page flex-1 w-full min-h-0 bg-white">
    <div class="flex-1 grid grid-cols-[20fr_20fr_20fr] h-full w-full">
      <!-- 左侧工作流节点配置 -->
      <!-- @ts-expect-error 忽略类型不兼容的问题 -->
      <node-config :assistant-config="assistantConfigForChildren" :workflow-loading="workflowLoading" :workflow-name="workflowName"
        :start-node="startNode" :end-node="endNode" :workflows="workflows"
        @update:assistant-config="handleStructuredServiceConfigUpdate" @update-input-config="updateInputConfig"
        @update-status="updateStructuredServiceStatus" />

      <!-- 中间显示配置 -->
      <!-- @ts-expect-error 忽略类型不兼容的问题 -->
      <form-config :assistant-config="assistantConfigForChildren" :assistant-id="String(route.params?.structured_service_id)"
        @update:assistant-config="handleStructuredServiceConfigUpdate" />

      <!-- 右侧表单预览 -->
      <!-- @ts-expect-error 忽略类型不兼容的问题 -->
      <form-preview :assistant-config="assistantConfigForChildren" :workflow-loading="workflowLoading" :start-node="startNode"
        :end-node="endNode" :loading="loading" @update-input-config="updateInputConfig" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useGetStructuredService } from '@/hooks/use-structured-service'
import { getPublishedGraph } from '@/services/workflow'
import { updateDraftConfig } from '@/services/structured-service'
import { Message } from '@arco-design/web-vue'
import NodeConfig from './components/abilities/NodeConfig.vue'
import FormConfig from './components/abilities/FormConfig.vue'
import FormPreview from './components/abilities/FormPreview.vue'

// 定义类型接口
interface InputField {
  name: string
  type: string
  description?: string
  required: boolean
  value?: any
  properties?: Record<string, InputField>
  meta?: Record<string, any>
}

interface OutputField {
  name: string
  type: string
  description?: string
  value?: any
  properties?: Record<string, OutputField>
  meta?: Record<string, any>
}

interface WorkflowNode {
  id: string
  node_type: string
  title?: string
  description?: string
  inputs?: InputField[]
  outputs?: OutputField[]
}

// 定义输入配置接口
interface InputConfig {
  componentType: string
  label: string
  placeholder: string
  required: boolean
  // 文件上传组件特有配置
  fileTypes?: string
  multiple?: boolean
  // 新增字段
  width?: number
  minRows?: number
  maxRows?: number
  options?: any[]
  isMultiple?: boolean
  values?: any[] // 添加values字段用于存储列表类型的值
  // 新增额外字段
  precision?: number // 数字精度
  inputType?: string // 输入标签类型
  isBooleanSelect?: boolean // 是否为布尔选择
  min?: number // 数值最小值
  max?: number // 数值最大值
  step?: number // 数值步长
  dateFormat?: string // 日期格式
  timeFormat?: string // 时间格式
  allowClear?: boolean // 是否允许清除
  validationType?: 'none' | 'email' | 'phone' | 'url' | 'password' | 'regex'
  validationPattern?: string
  validationMessage?: string
  codeLanguage?: string
  codeLanguages?: string[]
}

// 新增：输出项配置接口
interface OutputItemConfig {
  componentType: string
  label: string
  syntax_highlight: boolean
  auto_copy: boolean
  displayFormat: 'text' | 'markdown' | 'html' | 'json' | 'code' | 'mermaid' | 'image' | 'video' | 'file' | 'document'
  code_language?: string
  dateFormat?: string
  datetimeFormat?: string
}

// 结构化服务配置接口
interface StructuredServiceConfigType {
  name: string
  description: string
  workflow_id: string
  status?: string
  config: {
    form: {
      template: string
      theme: string
      layout: string
    }
    inputs: { [key: string]: InputConfig } // 确保 InputConfig 是正确的类型
    outputs: { [key: string]: OutputItemConfig } // 使用 OutputItemConfig
    display_config: {
      name: string
      description: string
      background: string
      text_effects: string[]
      avatar: string
      settings: {
        require_login: boolean
        collect_statistics: boolean
        max_execution_time: number
      }
    }
  }
}

// 修复类型错误，添加any以兼容API返回的数据
interface StructuredServiceDataType {
  id: string
  name: string
  description?: string
  workflow_id: string
  status?: string
  config: any
  draft_config?: any
  updated_at?: string
  created_at?: string
}

// 1.页面基础数据定义
const route = useRoute()
// 使用defineProps时不指定具体类型
const props = defineProps({
  assistant: {
    type: Object,
    default: null,
    required: false,
  },
})
const { assistant: assistantData, loading, fetchStructuredService } = useGetStructuredService()
// 移除useWorkflow，使用一个简单的空数组代替
const workflows = ref([])

// 添加工作流节点数据
const workflowLoading = ref(false)
const workflowNodes = ref<WorkflowNode[]>([])
const startNode = ref<WorkflowNode | null>(null)
const endNode = ref<WorkflowNode | null>(null)

// 添加是否已加载标记，防止重复请求
const hasInitialized = ref(false)
// 添加工作流缓存
const workflowCache = new Map<
  string,
  {
    nodes: WorkflowNode[]
    startNode: WorkflowNode | null
    endNode: WorkflowNode | null
  }
>()

// 组件状态
const assistantConfig = ref<StructuredServiceConfigType>({
  name: '',
  description: '',
  workflow_id: '',
  status: 'draft',
  config: {
    form: {
      template: 'standard',
      theme: 'blue',
      layout: 'single',
    },
    inputs: {} as { [key: string]: InputConfig }, // 明确指定类型
    outputs: {} as { [key: string]: OutputItemConfig }, // 明确指定类型
    display_config: {
      name: '',
      description: '',
      background: '',
      text_effects: [],
      avatar: '',
      settings: {
        require_login: false,
        collect_statistics: true,
        max_execution_time: 300,
      },
    },
  },
})
const assistantConfigForChildren = computed(() => assistantConfig.value as any)
const handleStructuredServiceConfigUpdate = (value: any) => {
  assistantConfig.value = value as StructuredServiceConfigType
}

// 计算属性
const workflowName = computed(() => {
  if (!assistantConfig.value.workflow_id) return '未选择工作流'
  // 这里我们不再依赖workflows数组，而是使用结构化服务配置中的名称
  // 由于workflow_id是必选的，所以详情页不需要workflows列表来查找工作流名称
  return assistantData.value?.name || '未找到工作流名称'
})

const isObjectType = (type?: string) => {
  const normalized = (type || '').toLowerCase()
  return normalized === 'object' || normalized === 'map' || normalized === 'json'
}

const flattenWorkflowInputs = (inputs: InputField[], parentPath = ''): InputField[] => {
  const flattened: InputField[] = []

  inputs.forEach((input) => {
    const fieldPath = parentPath ? `${parentPath}.${input.name}` : input.name
    const properties = input.properties || {}

    if (isObjectType(input.type) && Object.keys(properties).length > 0) {
      flattened.push(
        ...flattenWorkflowInputs(
          Object.entries(properties).map(([name, property]) => ({
            ...property,
            name,
            required: Boolean(property.required),
          })),
          fieldPath,
        ),
      )
      return
    }

    flattened.push({
      ...input,
      name: fieldPath,
      required: Boolean(input.required),
    })
  })

  return flattened
}

// 更新结构化服务状态
const updateStructuredServiceStatus = (status: string) => {
  assistantConfig.value.status = status
  // 可以添加更多状态变更相关的逻辑
}

// 根据工作流的开始节点自动更新输入配置
const updateInputConfig = () => {
  if (!startNode.value || !startNode.value.inputs) return

  // 获取输入字段
  const inputs = flattenWorkflowInputs(startNode.value.inputs)
  if (inputs.length > 0) {
    // 遍历所有输入初始化配置
    inputs.forEach((input) => {
      if (!assistantConfig.value.config.inputs) {
        assistantConfig.value.config.inputs = {}
      }

      const existingInputConfig = assistantConfig.value.config.inputs[input.name]

      if (!existingInputConfig) {
        // 如果不存在，创建默认配置
        const description = input.description || input.name
        const newConfig: InputConfig = {
          componentType: 'text', // 将由 initializeComponentSpecificDefaults 覆盖
          label: description,
          placeholder: `请输入${description}`,
          required: Boolean(input.required),
          fileTypes: '',
          multiple: false, // 将由 initializeComponentSpecificDefaults 根据类型调整
          allowClear: true,
          validationType: input.meta?.ui?.validationType || 'none',
          validationPattern: input.meta?.ui?.validationPattern || '',
          validationMessage: input.meta?.ui?.validationMessage || '',
          codeLanguage: input.meta?.ui?.codeLanguage || 'python',
          codeLanguages: input.meta?.ui?.codeLanguages || [
            'python',
            'javascript',
            'typescript',
            'java',
            'go',
            'rust',
            'sql',
            'shell',
          ],
          // 其他通用默认值可以放这里
          precision: 2, // default for potential floats
          width: 24,
          minRows: 3,
          maxRows: 6,
          options: [],
          values: [],
        }
        initializeComponentSpecificDefaults(input, newConfig, false) // false for creation mode
        assistantConfig.value.config.inputs[input.name] = newConfig
      } else {
        // 如果配置已存在 (可能来自 draft_config)
        // existingInputConfig.required 保持不变 (不被 workflow input.required 覆盖)
        // 更新其他UI相关的、可能从工作流定义衍生的属性
        initializeComponentSpecificDefaults(input, existingInputConfig, true) // true for update mode
      }
    })
  }
}

const getWorkflowUiOptions = (workflowInput: InputField): any[] | undefined => {
  const ui = workflowInput.meta?.ui || {}
  const options = ui.options || ui.enum || workflowInput.meta?.options || workflowInput.meta?.enum
  return Array.isArray(options) ? options : undefined
}

// 辅助函数，用于根据 input.type 设置组件特定的默认值
// isUpdateMode: true 表示配置已存在，可能只需要更新部分由工作流类型决定的默认值
//             false 表示是新创建配置，需要设置所有相关的默认值
function initializeComponentSpecificDefaults(
  workflowInput: InputField,
  currentInputConfig: InputConfig,
  isUpdateMode = false,
) {
  const inputType = workflowInput.type.toLowerCase()
  const workflowOptions = getWorkflowUiOptions(workflowInput)
  const ui = workflowInput.meta?.ui || {}

  // 仅在创建时或componentType未定义/为基础text时，根据工作流类型积极设置componentType
  if (
    !isUpdateMode ||
    !currentInputConfig.componentType ||
    currentInputConfig.componentType === 'text'
  ) {
    if (inputType === 'string') {
      currentInputConfig.componentType = 'text'
    } else if (inputType === 'text') {
      currentInputConfig.componentType = 'textarea'
    } else if (inputType === 'json' || inputType === 'object' || inputType === 'map') {
      currentInputConfig.componentType = 'textarea'
    } else if (inputType === 'int') {
      currentInputConfig.componentType = 'number'
      // isUpdateMode下，只有当draft_config中没有这些值时才设置
      if (!isUpdateMode || currentInputConfig.precision === undefined)
        currentInputConfig.precision = 0
      if (!isUpdateMode || currentInputConfig.step === undefined) currentInputConfig.step = 1
    } else if (inputType === 'float') {
      currentInputConfig.componentType = 'number'
      if (!isUpdateMode || currentInputConfig.precision === undefined)
        currentInputConfig.precision = 2
      if (!isUpdateMode || currentInputConfig.step === undefined) currentInputConfig.step = 0.1
    } else if (inputType === 'boolean') {
      currentInputConfig.componentType = 'select'
      if (!isUpdateMode || !currentInputConfig.options?.length)
        currentInputConfig.options = [true, false]
      // isBooleanSelect 是组件行为标志，通常只在创建时设置
      if (!isUpdateMode) currentInputConfig.isBooleanSelect = true
      // multiple 对于单布尔值，通常是false，除非用户在draft_config中明确改了componentType并设置multiple
      if (!isUpdateMode && currentInputConfig.multiple === undefined)
        currentInputConfig.multiple = false
    } else if (inputType === 'date') {
      currentInputConfig.componentType = 'date'
      if (!isUpdateMode) currentInputConfig.placeholder = '请选择日期'
      if (!isUpdateMode || currentInputConfig.dateFormat === undefined)
        currentInputConfig.dateFormat = 'YYYY-MM-DD'
    } else if (inputType === 'datetime') {
      currentInputConfig.componentType = 'datetime'
      if (!isUpdateMode) currentInputConfig.placeholder = '请选择日期和时间'
      if (!isUpdateMode || currentInputConfig.dateFormat === undefined)
        currentInputConfig.dateFormat = 'YYYY-MM-DD HH:mm:ss'
    } else if (inputType === 'file') {
      currentInputConfig.componentType = 'upload'
      if (!isUpdateMode || currentInputConfig.multiple === undefined)
        currentInputConfig.multiple = false
      if (!isUpdateMode || currentInputConfig.fileTypes === undefined)
        currentInputConfig.fileTypes = ''
    } else if (inputType.startsWith('list[')) {
      // 对于列表类型，multiple 属性由工作流类型决定，应为 true
      currentInputConfig.multiple = true
      const listItemType = inputType.substring(5, inputType.length - 1)
      if (listItemType === 'string') {
        currentInputConfig.componentType = 'input-tag'
        if (!isUpdateMode) currentInputConfig.placeholder = '输入后按Enter添加'
      if (!isUpdateMode || currentInputConfig.inputType === undefined)
        currentInputConfig.inputType = 'string'
      } else if (listItemType === 'int') {
        currentInputConfig.componentType = 'input-tag'
        if (!isUpdateMode) currentInputConfig.placeholder = '输入整数后按Enter添加'
        if (!isUpdateMode || currentInputConfig.inputType === undefined)
          currentInputConfig.inputType = 'int'
      } else if (listItemType === 'float') {
        currentInputConfig.componentType = 'input-tag'
        if (!isUpdateMode) currentInputConfig.placeholder = '输入小数后按Enter添加'
        if (!isUpdateMode || currentInputConfig.inputType === undefined)
          currentInputConfig.inputType = 'float'
        if (!isUpdateMode || currentInputConfig.precision === undefined)
          currentInputConfig.precision = 2
      } else if (listItemType === 'boolean') {
        currentInputConfig.componentType = 'select' // 列表布尔通常用多选下拉
        if (!isUpdateMode || !currentInputConfig.options?.length)
          currentInputConfig.options = [true, false]
        if (!isUpdateMode) currentInputConfig.isBooleanSelect = true // 行为标记
      } else if (listItemType === 'file') {
        currentInputConfig.componentType = 'upload'
        if (!isUpdateMode || currentInputConfig.fileTypes === undefined)
          currentInputConfig.fileTypes = ''
      } else if (listItemType === 'date') {
        currentInputConfig.componentType = 'date' // 或自定义的多日期选择器
        if (!isUpdateMode) currentInputConfig.placeholder = '请选择日期'
        if (!isUpdateMode || currentInputConfig.dateFormat === undefined)
          currentInputConfig.dateFormat = 'YYYY-MM-DD'
      } else if (listItemType === 'datetime') {
        currentInputConfig.componentType = 'datetime' // 或自定义的多日期时间选择器
        if (!isUpdateMode) currentInputConfig.placeholder = '请选择日期和时间'
        if (!isUpdateMode || currentInputConfig.dateFormat === undefined)
          currentInputConfig.dateFormat = 'YYYY-MM-DD HH:mm:ss'
      } else {
        // 其他未明确处理的 list item type
        currentInputConfig.componentType = 'input-tag'
        if (!isUpdateMode) currentInputConfig.placeholder = '输入后按Enter添加'
      }
    } else {
      // 其他未知的基础类型
      currentInputConfig.componentType = 'text'
    }
  }

  if (ui.componentType) {
    currentInputConfig.componentType = ui.componentType
  }

  // 确保 label 和 placeholder 与工作流定义同步（即使在更新模式下），因为它们是描述性的
  // 只有当它们未定义，或者在更新模式下且与工作流定义不同时才更新
  const workflowLabel = workflowInput.description || workflowInput.name
  if (
    currentInputConfig.label === undefined ||
    (isUpdateMode && currentInputConfig.label !== workflowLabel)
  ) {
    currentInputConfig.label = workflowLabel
  }
  const workflowPlaceholder = `请输入${currentInputConfig.label}` // 使用更新后的label
  if (
    currentInputConfig.placeholder === undefined ||
    (isUpdateMode && currentInputConfig.placeholder !== workflowPlaceholder)
  ) {
    currentInputConfig.placeholder = workflowPlaceholder
  }

  currentInputConfig.required = Boolean(workflowInput.required) || Boolean(currentInputConfig.required)

  if (workflowOptions) {
    currentInputConfig.options = workflowOptions
  } else if (inputType === 'boolean' || inputType === 'list[boolean]') {
    currentInputConfig.options = [true, false]
  }

  if (inputType.startsWith('list[')) {
    currentInputConfig.multiple = true
    if (currentInputConfig.componentType === 'select') {
      currentInputConfig.componentType = 'multiselect'
    }
  }

  currentInputConfig.validationType = ui.validationType || currentInputConfig.validationType || 'none'
  currentInputConfig.validationPattern = ui.validationPattern || currentInputConfig.validationPattern || ''
  currentInputConfig.validationMessage = ui.validationMessage || currentInputConfig.validationMessage || ''
  currentInputConfig.codeLanguage = ui.codeLanguage || currentInputConfig.codeLanguage || 'python'
  currentInputConfig.codeLanguages = ui.codeLanguages || currentInputConfig.codeLanguages || [
    'python',
    'javascript',
    'typescript',
    'java',
    'go',
    'rust',
    'sql',
    'shell',
  ]

  // 对于非列表类型，确保 multiple 为 false，除非组件类型是 input-tag
  // 或者除非在更新模式下，draft_config 中已经明确设置了 multiple (这种情况需要更复杂的逻辑来决定是否保留)
  // 为简化，如果工作流类型不是list，且组件不是input-tag，则强制 multiple 为 false (除非在更新模式下它已经是true)
  if (!inputType.startsWith('list[')) {
    if (currentInputConfig.componentType !== 'input-tag') {
      if (!(isUpdateMode && currentInputConfig.multiple === true)) {
        // Don't override if draft explicitly set it true
        currentInputConfig.multiple = false
      }
    }
    // 如果是 input-tag 但 workflow type 不是 list，这是个矛盾的配置，但 multiple 应该由 input-tag 决定 (true)
    // 此处不处理，input-tag 自身逻辑会处理 multiple。
  }
  // 其他属性如 width, minRows, maxRows, allowClear 通常是用户自定义的，
  // 只有在创建 (isUpdateMode=false) 且 currentInputConfig 中未定义时才设置默认值。
  // 示例： if (!isUpdateMode && currentInputConfig.width === undefined) currentInputConfig.width = 24;
}

// 获取工作流节点数据
const fetchWorkflowNodes = async (workflowId: string) => {
  if (!workflowId) return

  // 检查缓存
  if (workflowCache.has(workflowId)) {
    const cached = workflowCache.get(workflowId)!
    workflowNodes.value = cached.nodes
    startNode.value = cached.startNode
    endNode.value = cached.endNode

    // 更新表单配置
    if (startNode.value) {
      updateInputConfig()
    }
    if (endNode.value) {
      updateOutputConfig()
    }
    return
  }

  workflowLoading.value = true
  try {
    // 获取已发布的工作流图
    const response = await getPublishedGraph(workflowId)

    if (response && response.data && response.data.nodes) {
      // 使用类型断言来处理API返回的数据
      workflowNodes.value = response.data.nodes as WorkflowNode[]

      // 查找开始节点和结束节点（使用node_type而非type）
      startNode.value = workflowNodes.value.find((node) => node.node_type === 'start') || null
      endNode.value = workflowNodes.value.find((node) => node.node_type === 'end') || null

      // 缓存数据
      workflowCache.set(workflowId, {
        nodes: [...workflowNodes.value],
        startNode: startNode.value,
        endNode: endNode.value,
      })

      // 自动更新开始节点配置
      if (startNode.value) {
        updateInputConfig()
      }

      // 自动更新结束节点配置
      if (endNode.value) {
        updateOutputConfig()
      }
    } else {
      // 获取已发布图失败，显示错误信息
      console.error('工作流图数据结构不完整或工作流未发布')
      Message.error('工作流尚未发布，请先发布工作流后再配置结构化服务')
    }
  } catch (error) {
    // 获取已发布图出错，显示错误信息
    console.error('获取工作流节点数据出错:', error)
    Message.error('工作流尚未发布，请先发布工作流后再配置结构化服务')
  } finally {
    workflowLoading.value = false
  }
}

// 根据工作流的结束节点自动更新输出配置
const updateOutputConfig = () => {
  if (!endNode.value || !endNode.value.outputs) return

  // 获取输出字段
  const outputs = endNode.value.outputs
  if (outputs.length > 0) {
    // 遍历所有输出初始化配置
    outputs.forEach((output) => {
      if (!assistantConfig.value.config.outputs) {
        assistantConfig.value.config.outputs = {}
      }

      if (!assistantConfig.value.config.outputs[output.name]) {
        // 获取字段描述
        const description = output.description || output.name
        const outputType = output.type.toLowerCase()
        const outputSemanticName = `${output.name} ${output.description || ''}`.toLowerCase()
        const metaUi = output.meta?.ui || {}
        let initialDisplayFormat: OutputItemConfig['displayFormat'] = metaUi.displayFormat || 'text'
        if (metaUi.displayFormat) {
          initialDisplayFormat = metaUi.displayFormat
        } else if (
          outputType.includes('video') ||
          outputSemanticName.includes('video') ||
          outputSemanticName.includes('视频')
        ) {
          initialDisplayFormat = 'video'
        } else if (
          outputType.includes('image') ||
          outputSemanticName.includes('image') ||
          outputSemanticName.includes('图片')
        ) {
          initialDisplayFormat = 'image'
        } else if (
          outputType.includes('file') ||
          outputType.includes('document') ||
          outputType.includes('pdf') ||
          outputSemanticName.includes('file') ||
          outputSemanticName.includes('document') ||
          outputSemanticName.includes('文档')
        ) {
          initialDisplayFormat = 'document'
        } else if (
          outputType.includes('json') ||
          outputType.includes('object') ||
          outputType.includes('dict') ||
          outputSemanticName.includes('json')
        ) {
          initialDisplayFormat = 'json'
        } else if (
          outputType.includes('markdown') ||
          outputType.includes('md') ||
          outputSemanticName.includes('markdown')
        ) {
          initialDisplayFormat = 'markdown'
        } else if (outputType.includes('html')) {
          initialDisplayFormat = 'html'
        } else if (outputType.includes('code')) {
          initialDisplayFormat = 'code'
        } else if (outputType.includes('date') || outputType.includes('time')) {
          initialDisplayFormat = 'text'
        }

        // 如果不存在，创建默认配置
        assistantConfig.value.config.outputs[output.name] = {
          componentType: 'text', // 默认使用文本类型, 后续可根据 displayFormat 调整
          label: description, // 默认标签使用描述
          syntax_highlight: false, // 纯文本默认不需要语法高亮
          auto_copy: true, // 默认显示复制按钮
          displayFormat: initialDisplayFormat,
          code_language: metaUi.code_language,
          dateFormat: metaUi.dateFormat || (outputType === 'date' ? 'YYYY-MM-DD' : undefined),
          datetimeFormat: metaUi.datetimeFormat || (outputType === 'datetime' ? 'YYYY-MM-DD HH:mm:ss' : undefined),
        }
      }
    })
  }
}

// 添加获取工作流图形数据函数
const fetchWorkflowGraph = async (workflowId: string) => {
  if (!workflowId) return

  // 检查缓存
  if (workflowCache.has(workflowId)) {
    const cached = workflowCache.get(workflowId)!
    workflowNodes.value = cached.nodes
    startNode.value = cached.startNode
    endNode.value = cached.endNode

    // 更新表单配置
    if (startNode.value) {
      updateInputConfig()
    }
    return
  }

  workflowLoading.value = true
  try {
    // 获取已发布的工作流图
    const response = await getPublishedGraph(workflowId)
    if (response.code === 'success') {
      const graphData = response.data

      // 提取节点数据并转换为WorkflowNode类型
      workflowNodes.value = (graphData.nodes || []) as WorkflowNode[]

      // 找到开始节点和结束节点
      startNode.value = workflowNodes.value.find((node) => node.node_type === 'start') || null
      endNode.value = workflowNodes.value.find((node) => node.node_type === 'end') || null

      // 缓存数据
      workflowCache.set(workflowId, {
        nodes: [...workflowNodes.value],
        startNode: startNode.value,
        endNode: endNode.value,
      })

      // 如果开始节点有输入字段，则更新表单配置
      if (startNode.value?.inputs) {
        updateInputConfig()
      }
    } else {
      // 获取已发布图失败，显示错误信息
      console.error('获取已发布工作流图失败:', response.message)
      Message.error('工作流尚未发布，请先发布工作流后再配置结构化服务')
    }
  } catch (error: any) {
    // 获取已发布图出错，显示错误信息
    console.error('获取已发布工作流图出错:', error)
    Message.error('工作流尚未发布，请先发布工作流后再配置结构化服务')
  } finally {
    workflowLoading.value = false
  }
}

// 监听结构化服务数据
watch(
  assistantData,
  (newData: StructuredServiceDataType | null) => {
    if (newData) {
      // 确保config中的所有必要结构都存在
      const config =
        newData.draft_config && Object.keys(newData.draft_config).length > 0
          ? newData.draft_config
          : newData.config || {}

      // 确保基本结构存在
      if (!config.form) {
        config.form = {
          template: 'standard',
          theme: 'blue',
          layout: 'single',
        }
      }
      if (!config.inputs) {
        config.inputs = {}
      }
      if (!config.outputs) {
        config.outputs = {}
      }
      if (!config.settings) {
        config.settings = {
          require_login: false,
          collect_statistics: true,
          max_execution_time: 300,
        }
      }

      // 确保 display_config 和 settings 存在 (从原有逻辑迁移并加以确认)
      if (!config.display_config) {
        config.display_config = {
          name: '',
          description: '',
          background: '',
          text_effects: [],
          avatar: '',
          settings: { // settings 应该在 display_config 内部
            require_login: false,
            collect_statistics: true,
            max_execution_time: 300,
          },
        }
      } else if (!config.display_config.settings) {
        // 如果 display_config 存在但 settings 不存在
        config.display_config.settings = {
          require_login: false,
          collect_statistics: true,
          max_execution_time: 300,
        }
      }

      // 更新结构化服务配置
      assistantConfig.value = {
        name: newData.name,
        description: newData.description || '',
        workflow_id: newData.workflow_id,
        status: newData.status,
        config: config as StructuredServiceConfigType['config'],
      }

      // 不再在这里获取工作流图数据，已移至onMounted中处理
      // 避免重复请求
    }
  },
  { immediate: true },
)

// 监听工作流ID变化
watch(
  () => assistantConfig.value.workflow_id,
  (newWorkflowId, oldWorkflowId) => {
    // 如果是初始化加载，跳过（由onMounted处理）
    if (!oldWorkflowId && route.params?.structured_service_id) {
      return
    }

    if (newWorkflowId) {
      fetchWorkflowNodes(newWorkflowId)
    } else {
      workflowNodes.value = []
      startNode.value = null
      endNode.value = null
    }
  },
)

// 添加自动保存相关状态和函数
const autoSaveTimer = ref<NodeJS.Timeout | null>(null)
const autoSaveDelay = 1500 // 1.5秒延迟，防止频繁保存
const autoSaveInProgress = ref(false)
const saveStatus = ref<string | null>(null)

// 统一的自动保存草稿函数
const autoSaveDraftConfig = async () => {
  const id = String(route.params?.structured_service_id)
  if (!id || id === 'undefined' || autoSaveInProgress.value) return

  autoSaveInProgress.value = true

  try {
    // 深拷贝一份当前的 config 来修改，避免直接修改响应式对象触发不必要的 watch
    const currentConfig = JSON.parse(JSON.stringify(assistantConfig.value.config))

    // 重新组织数据结构 - 按照要求的结构
    const draftConfig = {
      // 表单配置
      form: currentConfig.form,
      // 输入配置
      inputs: currentConfig.inputs,
      // 输出配置
      outputs: currentConfig.outputs,
      // 显示配置，同时包含name、description和界面样式
      display_config: {
        // 从assistantConfig取name和description
        name: assistantConfig.value.name,
        description: assistantConfig.value.description,
        // 界面样式相关
        background: currentConfig.display_config?.background || '',
        text_effects: currentConfig.display_config?.text_effects || [],
        avatar: currentConfig.display_config?.avatar || '',
        // settings直接放在display_config下
        settings: currentConfig.display_config?.settings || {
          require_login: false,
          collect_statistics: true,
          max_execution_time: 300,
        },
      },
    }

    // 调用API保存草稿
    await updateDraftConfig(id, draftConfig)
    saveStatus.value = 'success'
    Message.success('草稿已保存')
  } catch (error) {
    console.error('保存草稿失败:', error)
    saveStatus.value = 'error'
    Message.error('保存草稿失败')
  } finally {
    autoSaveInProgress.value = false
  }
}

// 监听assistantConfig变化，自动保存
watch(
  () => assistantConfig.value,
  () => {
    const id = String(route.params?.structured_service_id)
    if (!id || id === 'undefined') return

    // 清除之前的定时器
    if (autoSaveTimer.value) {
      clearTimeout(autoSaveTimer.value)
    }

    // 设置新的定时器
    autoSaveTimer.value = setTimeout(() => {
      autoSaveDraftConfig()
    }, autoSaveDelay)
  },
  { deep: true },
)

// 组件卸载前清除定时器
onBeforeUnmount(() => {
  if (autoSaveTimer.value) {
    clearTimeout(autoSaveTimer.value)
    autoSaveTimer.value = null
  }
})

// 初始化
onMounted(async () => {
  try {
    // 不再调用fetchStructuredService，结构化服务数据已从父组件传入
    // 父组件StructuredServiceLayoutView.vue已经请求过结构化服务数据并传入
    const structuredServiceId = route.params.structured_service_id

    if (props.assistant && !hasInitialized.value) {
      // 直接使用props传入的assistant数据，使用as any解决类型问题
      assistantData.value = props.assistant as any
      hasInitialized.value = true

      // 如果有工作流ID，则获取工作流数据
      if (props.assistant.workflow_id) {
        fetchWorkflowGraph(props.assistant.workflow_id)
      }
    }
  } catch (error) {
    console.error('初始化数据出错：', error)
  }
})
</script>

<style scoped></style>
