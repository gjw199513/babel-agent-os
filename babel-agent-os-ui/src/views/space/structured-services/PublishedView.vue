<template>
  <div class="structured-service-published">
    <div class="structured-service-shell">
      <div class="structured-service-main">
        <div class="page-header">
          <a-button icon-only @click="router.back()">
            <icon-left />
          </a-button>
          <div class="min-w-0">
            <h1>{{ assistant?.name || '结构化服务' }}</h1>
            <p v-if="assistant?.description">{{ assistant.description }}</p>
          </div>
          <a-button v-if="isOwner" type="outline" @click="handleEdit">编辑</a-button>
        </div>

        <a-spin :loading="loading || workflowLoading" class="block">
          <div class="service-form-panel">
            <div v-if="!assistant" class="empty-state">
              <a-empty description="结构化服务不存在" />
            </div>

            <template v-else>
              <div v-if="startInputs.length === 0" class="empty-state">
                <a-empty description="关联工作流未定义输入字段" />
              </div>

              <a-form v-else layout="vertical" @submit.prevent>
                <div class="form-grid">
                  <InputField
                    v-for="input in startInputs"
                    :key="input.name"
                    v-model="formValues[input.name]"
                    :input="input"
                    :config="inputConfigFor(input)"
                    :error="formErrors[input.name]"
                    @validate="validateField"
                  />
                </div>

                <div class="form-actions">
                  <a-button @click="resetForm">重置</a-button>
                  <a-button type="primary" :loading="executing" @click="handleSubmit">提交</a-button>
                </div>
              </a-form>
            </template>
          </div>
        </a-spin>
      </div>

      <aside class="structured-service-side">
        <section class="result-panel">
          <div class="panel-title">
            <h2>执行结果</h2>
            <span v-if="execution?.execution_time">{{ execution.execution_time.toFixed(2) }}s</span>
          </div>

          <a-spin :loading="executing">
            <a-empty v-if="!execution" description="提交后查看结果" />

            <a-alert
              v-else-if="execution.status === 'failed'"
              type="error"
              :content="execution.output_data?.error || '执行失败，请检查输入后重试'"
              show-icon
            />

            <StructuredOutputRenderer
              v-else
              :outputs="endOutputs"
              :output-data="execution.output_data"
              :output-configs="outputConfigs"
              compact
            />
          </a-spin>
        </section>

        <section class="history-panel">
          <div class="panel-title">
            <h2>历史记录</h2>
            <a-button size="mini" type="text" :loading="loadingHistory" @click="loadHistory">刷新</a-button>
          </div>

          <a-spin :loading="loadingHistory">
            <a-empty v-if="executions.length === 0" description="暂无历史记录" />
            <a-list v-else :bordered="false" size="small">
              <a-list-item
                v-for="item in executions"
                :key="item.id"
                class="history-item"
                @click="handleViewExecution(item)"
              >
                <div class="history-row">
                  <a-tag :color="statusColor(item.status)">{{ statusText(item.status) }}</a-tag>
                  <span>{{ formatDate(Number(item.created_at) * 1000) }}</span>
                  <strong>{{ item.execution_time ? `${item.execution_time.toFixed(2)}s` : '-' }}</strong>
                </div>
              </a-list-item>
            </a-list>
          </a-spin>
        </section>
      </aside>
    </div>

    <create-or-update-structured-service-modal
      v-model:visible="createOrUpdateStructuredServiceModalVisible"
      v-model:structured_service_id="updateStructuredServiceId"
      :callback="refreshStructuredServiceInfo"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Message } from '@arco-design/web-vue'
import {
  useExecuteStructuredService,
  useGetExecutions,
  useGetStructuredService,
} from '@/hooks/use-structured-service'
import { getExecution } from '@/services/structured-service'
import { getPublishedGraph } from '@/services/workflow'
import { uploadFile } from '@/services/upload-file'
import { useAccountStore } from '@/stores/account'
import { formatDate } from '@/utils/format'
import CreateOrUpdateStructuredServiceModal from './components/CreateOrUpdateStructuredServiceModal.vue'
import InputField from './components/abilities/InputField.vue'
import StructuredOutputRenderer from './components/StructuredOutputRenderer.vue'
import type {
  InputConfig,
  InputField as WorkflowInputField,
  OutputConfig,
  OutputField,
  WorkflowNode,
} from './types/FormPreviewTypes'

const route = useRoute()
const router = useRouter()
const accountStore = useAccountStore()
const { assistant, loading, fetchStructuredService } = useGetStructuredService()
const { execution, executing, handleExecuteStructuredService } = useExecuteStructuredService()
const { executions, loadingHistory, fetchExecutions } = useGetExecutions()

const structuredServiceId = computed(() => route.params.structured_service_id as string)
const currentUser = computed(() => accountStore.account)
const isOwner = computed(() => currentUser.value?.id === assistant.value?.account_id)

const workflowLoading = ref(false)
const startNode = ref<WorkflowNode | null>(null)
const endNode = ref<WorkflowNode | null>(null)
const formValues = reactive<Record<string, any>>({})
const formErrors = reactive<Record<string, string>>({})
const createOrUpdateStructuredServiceModalVisible = ref(false)
const updateStructuredServiceId = ref('')

const publishedConfig = computed(() => assistant.value?.config || {})
const inputConfigs = computed<Record<string, InputConfig>>(() => publishedConfig.value.inputs || {})
const outputConfigs = computed<Record<string, OutputConfig>>(() => publishedConfig.value.outputs || {})
const startInputs = computed<WorkflowInputField[]>(() => flattenWorkflowInputs(startNode.value?.inputs || []))
const endOutputs = computed<OutputField[]>(() => endNode.value?.outputs || [])

const isObjectType = (type?: string) => {
  const normalized = (type || '').toLowerCase()
  return normalized === 'object' || normalized === 'map' || normalized === 'json'
}

const flattenWorkflowInputs = (
  inputs: WorkflowInputField[],
  parentPath = '',
): WorkflowInputField[] => {
  const flattened: WorkflowInputField[] = []

  inputs.forEach((input) => {
    const fieldPath = parentPath ? `${parentPath}.${input.name}` : input.name
    const properties = input.properties || {}

    if (isObjectType(input.type) && Object.keys(properties).length > 0) {
      flattened.push(...flattenWorkflowInputs(
        Object.entries(properties).map(([name, property]) => ({
          ...property,
          name,
          required: Boolean(property.required),
        })),
        fieldPath,
      ))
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

const setValueByPath = (target: Record<string, any>, path: string, value: any) => {
  const segments = path.split('.').filter(Boolean)
  if (segments.length === 0) return

  let current = target
  segments.slice(0, -1).forEach((segment) => {
    if (!current[segment] || typeof current[segment] !== 'object' || Array.isArray(current[segment])) {
      current[segment] = {}
    }
    current = current[segment]
  })
  current[segments[segments.length - 1]] = value
}

const defaultInputConfig = (input: WorkflowInputField): InputConfig => {
  const type = input.type.toLowerCase()
  const label = input.description || input.name
  const config: InputConfig = {
    componentType: 'text',
    label,
    placeholder: `请输入${label}`,
    required: Boolean(input.required),
    multiple: type.includes('list'),
    values: [],
    width: 24,
    minRows: 3,
    maxRows: 6,
    options: [],
    precision: type.includes('int') ? 0 : 2,
    inputType: type,
    step: type.includes('float') ? 0.1 : 1,
    allowClear: true,
    dateFormat: type.includes('datetime') ? 'YYYY-MM-DD HH:mm:ss' : 'YYYY-MM-DD',
    fileTypes: '',
    validationType: 'none',
    validationPattern: '',
    validationMessage: '',
    codeLanguage: 'python',
    codeLanguages: ['python', 'javascript', 'typescript', 'java', 'go', 'rust', 'sql', 'shell'],
  }

  if (type.includes('int') || type.includes('float')) config.componentType = 'number'
  else if (type === 'boolean') {
    config.componentType = 'select'
    config.options = [true, false] as any
  } else if (type.includes('date')) config.componentType = type.includes('datetime') ? 'datetime' : 'date'
  else if (type.includes('file')) config.componentType = 'upload'
  else if (type === 'list[boolean]') config.componentType = 'multiselect'
  else if (type.startsWith('list[')) config.componentType = 'input-tag'
  else if (type.includes('markdown') || type.includes('text')) config.componentType = 'textarea'

  return config
}

const inputConfigFor = (input: WorkflowInputField): InputConfig => {
  const metaUi = input.meta?.ui || {}
  const config = {
    ...defaultInputConfig(input),
    ...(inputConfigs.value[input.name] || {}),
    ...metaUi,
  }
  config.required = Boolean(input.required) || Boolean(config.required)
  const workflowOptions = metaUi.options || metaUi.enum || input.meta?.options || input.meta?.enum
  if (Array.isArray(workflowOptions)) {
    config.options = workflowOptions
  }
  if (input.type.toLowerCase().startsWith('list[')) {
    config.multiple = true
  }
  return config
}

const hasWorkflowDefaultValue = (input: WorkflowInputField) => {
  return input.value?.type === 'literal' && input.value.content !== undefined && input.value.content !== null
}

const getWorkflowDefaultValue = (input: WorkflowInputField) => {
  if (!hasWorkflowDefaultValue(input)) return undefined
  const value = input.value.content
  if (Array.isArray(value) || (value && typeof value === 'object')) {
    return JSON.parse(JSON.stringify(value))
  }
  return value
}

const toFormDefaultValue = (input: WorkflowInputField, value: any) => {
  if (['json', 'object', 'map'].includes(input.type.toLowerCase()) && value !== undefined && value !== null) {
    return typeof value === 'string' ? value : JSON.stringify(value, null, 2)
  }
  return value
}

const optionValueOf = (option: any) => {
  if (option && typeof option === 'object' && 'value' in option) return option.value
  return option
}

const isSameOptionValue = (left: any, right: any) => {
  return left === right || String(left) === String(right)
}

const getConfigOptionValues = (config: InputConfig) => {
  return (config.options || []).map(optionValueOf)
}

const normalizeSelectFormValue = (config: InputConfig, value: any) => {
  if (!['select', 'multiselect'].includes(config.componentType)) return value
  const optionValues = getConfigOptionValues(config)
  if (optionValues.length === 0) return config.componentType === 'multiselect' || config.multiple ? [] : undefined

  if (config.componentType === 'multiselect' || config.multiple) {
    const values = Array.isArray(value)
      ? value
      : value === undefined || value === null || value === ''
        ? []
        : [value]
    return values.filter((item) => optionValues.some((optionValue) => isSameOptionValue(optionValue, item)))
  }

  return optionValues.some((optionValue) => isSameOptionValue(optionValue, value)) ? value : undefined
}

const parseStructuredFormValue = (input: WorkflowInputField, value: any) => {
  if (!['json', 'object', 'map'].includes(input.type.toLowerCase())) return value
  if (value === undefined || value === null || value === '') return {}
  return typeof value === 'string' ? JSON.parse(value) : value
}

const parseBooleanValue = (value: any) => {
  if (typeof value === 'string') return value.toLowerCase() === 'true'
  return Boolean(value)
}

const parseListValue = (input: WorkflowInputField, value: any) => {
  const type = input.type.toLowerCase()
  if (!type.startsWith('list[')) return value
  const values = Array.isArray(value) ? value : value === undefined || value === null || value === '' ? [] : [value]
  if (type === 'list[int]') return values.map((item) => parseInt(item, 10)).filter((item) => !Number.isNaN(item))
  if (type === 'list[float]') return values.map((item) => parseFloat(item)).filter((item) => !Number.isNaN(item))
  if (type === 'list[boolean]') return values.map(parseBooleanValue)
  return values
}

const textValidationRule = (config: InputConfig) => {
  const componentType = config.componentType
  const validationType = componentType === 'regex' ? 'regex' : config.validationType
  if (componentType === 'email' || validationType === 'email') {
    return {
      pattern: /^[^\s@]+@[^\s@]+\.[^\s@]+$/,
      message: config.validationMessage || '请输入有效的邮箱地址',
    }
  }
  if (componentType === 'phone' || validationType === 'phone') {
    return {
      pattern: /^(\+?\d{1,4}[-\s]?)?(\d[-\s]?){6,14}\d$/,
      message: config.validationMessage || '请输入有效的电话号',
    }
  }
  if (componentType === 'url' || validationType === 'url') {
    return {
      pattern: /^https?:\/\/[^\s]+$/i,
      message: config.validationMessage || '请输入以 http:// 或 https:// 开头的 URL',
    }
  }
  if (validationType === 'regex' && config.validationPattern) {
    return {
      pattern: new RegExp(config.validationPattern),
      message: config.validationMessage || '输入内容不符合格式要求',
    }
  }
  return null
}

const resetForm = () => {
  Object.keys(formErrors).forEach((key) => delete formErrors[key])
  startInputs.value.forEach((input) => {
    const config = inputConfigFor(input)
    const type = input.type.toLowerCase()
    const workflowDefaultValue = getWorkflowDefaultValue(input)
    if (workflowDefaultValue !== undefined) {
      formValues[input.name] = normalizeSelectFormValue(
        config,
        toFormDefaultValue(input, workflowDefaultValue),
      )
    } else if (config.componentType === 'upload' || type.startsWith('list[')) {
      formValues[input.name] = []
    } else if (type.includes('int') || type.includes('float')) {
      formValues[input.name] = null
    } else if (type === 'boolean') {
      formValues[input.name] = false
    } else {
      formValues[input.name] = ''
    }
  })
}

const validateField = (fieldName: string) => {
  const input = startInputs.value.find((item) => item.name === fieldName)
  if (!input) return true

  const config = inputConfigFor(input)
  const value = formValues[fieldName]
  const required = config.required || input.required
  const empty =
    value === undefined ||
    value === null ||
    value === '' ||
    (Array.isArray(value) && value.length === 0)

  if (required && empty) {
    formErrors[fieldName] = `${config.label || input.name}不能为空`
    return false
  }

  if (!empty && typeof value === 'string') {
    try {
      const rule = textValidationRule(config)
      if (rule && !rule.pattern.test(value)) {
        formErrors[fieldName] = rule.message
        return false
      }
    } catch (error) {
      formErrors[fieldName] = '正则表达式配置无效，请联系发布者检查表单配置'
      return false
    }
  }

  delete formErrors[fieldName]
  return true
}

const validateForm = () => startInputs.value.every((input) => validateField(input.name))

const serializeFileValue = async (value: any, multiple: boolean) => {
  const files = Array.isArray(value) ? value : value ? [value] : []
  const uploaded = []

  for (const file of files) {
    if (!(file instanceof File)) {
      uploaded.push(file)
      continue
    }
    const resp = await uploadFile(file)
    uploaded.push({
      name: file.name,
      type: file.type,
      size: file.size,
      url: resp.data.file_url,
      file_url: resp.data.file_url,
    })
  }

  return multiple ? uploaded : uploaded[0]
}

const buildPayload = async () => {
  const payload: Record<string, any> = {}

  for (const input of startInputs.value) {
    const config = inputConfigFor(input)
    const value = formValues[input.name]
    let serializedValue = value
    if (config.componentType === 'upload') {
      serializedValue = await serializeFileValue(value, Boolean(config.multiple))
    } else if (input.type.toLowerCase() === 'boolean') {
      serializedValue = parseBooleanValue(serializedValue)
    } else if (input.type.toLowerCase().startsWith('list[')) {
      serializedValue = parseListValue(input, serializedValue)
    } else {
      serializedValue = parseStructuredFormValue(input, serializedValue)
    }
    setValueByPath(payload, input.name, serializedValue)
  }

  return payload
}

const fetchWorkflowNodes = async () => {
  if (!assistant.value?.workflow_id) return
  workflowLoading.value = true
  try {
    const resp = await getPublishedGraph(assistant.value.workflow_id)
    const nodes = (resp.data.nodes || []) as WorkflowNode[]
    startNode.value = nodes.find((node) => node.node_type === 'start') || null
    endNode.value = nodes.find((node) => node.node_type === 'end') || null
    resetForm()
  } catch (error) {
    console.error('获取工作流图失败:', error)
    Message.error('关联工作流未发布或图谱不可用')
  } finally {
    workflowLoading.value = false
  }
}

const handleSubmit = async () => {
  if (!validateForm()) return

  try {
    const payload = await buildPayload()
    await handleExecuteStructuredService(structuredServiceId.value, payload)
    await loadHistory()
  } catch (error) {
    console.error('结构化服务执行失败:', error)
    if (error instanceof SyntaxError) {
      Message.error('JSON/Object/Map 输入不是合法 JSON，请检查后重试')
      return
    }
    Message.error('执行失败')
  }
}

const loadHistory = async () => {
  await fetchExecutions(structuredServiceId.value, { page: 1, size: 10 })
}

const handleViewExecution = async (item: any) => {
  const resp = await getExecution(structuredServiceId.value, item.id)
  execution.value = resp.data
}

const handleEdit = () => {
  updateStructuredServiceId.value = structuredServiceId.value
  createOrUpdateStructuredServiceModalVisible.value = true
}

const refreshStructuredServiceInfo = async () => {
  await fetchStructuredService(structuredServiceId.value)
  await fetchWorkflowNodes()
}

const statusColor = (status: string) => {
  if (status === 'completed') return 'green'
  if (status === 'failed') return 'red'
  return 'gray'
}

const statusText = (status: string) => {
  if (status === 'completed') return '成功'
  if (status === 'failed') return '失败'
  return '处理中'
}

watch(startInputs, resetForm)

onMounted(async () => {
  await fetchStructuredService(structuredServiceId.value)
  await fetchWorkflowNodes()
  await loadHistory()
})
</script>

<style scoped>
.structured-service-published {
  min-height: 100%;
  background: #f7f8fa;
  padding: 24px;
}

.structured-service-shell {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 420px;
  gap: 20px;
  max-width: 1440px;
  margin: 0 auto;
}

.structured-service-main,
.structured-service-side {
  min-width: 0;
}

.page-header,
.service-form-panel,
.result-panel,
.history-panel {
  border: 1px solid var(--app-border, #e5e6eb);
  border-radius: 8px;
  background: var(--app-surface, #fff);
}

.page-header {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  padding: 14px 16px;
}

.page-header h1 {
  margin: 0;
  overflow: hidden;
  color: var(--app-text, #1d2129);
  font-size: 18px;
  font-weight: 650;
  line-height: 1.35;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.page-header p {
  margin: 4px 0 0;
  color: var(--app-text-secondary, #4e5969);
  font-size: 13px;
  line-height: 1.5;
}

.service-form-panel {
  padding: 18px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--app-border, #e5e6eb);
}

.structured-service-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.result-panel,
.history-panel {
  padding: 16px;
}

.panel-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.panel-title h2 {
  margin: 0;
  color: var(--app-text, #1d2129);
  font-size: 16px;
  font-weight: 650;
}

.panel-title span {
  color: var(--app-text-secondary, #4e5969);
  font-size: 12px;
}

.history-item {
  cursor: pointer;
}

.history-row {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  width: 100%;
  color: var(--app-text-secondary, #4e5969);
  font-size: 12px;
}

.history-row span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.history-row strong {
  color: var(--app-text, #1d2129);
  font-weight: 600;
}

.empty-state {
  display: flex;
  min-height: 260px;
  align-items: center;
  justify-content: center;
}

@media (max-width: 1100px) {
  .structured-service-shell {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 720px) {
  .structured-service-published {
    padding: 12px;
  }

  .form-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .page-header {
    grid-template-columns: auto minmax(0, 1fr);
  }

  .page-header > button:last-child {
    grid-column: 2;
    justify-self: start;
  }
}
</style>
