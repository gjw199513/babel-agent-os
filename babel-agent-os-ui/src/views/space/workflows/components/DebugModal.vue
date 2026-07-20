<script setup lang="ts">
import { useVueFlow } from '@vue-flow/core'
import { computed, ref, watch } from 'vue'
import { useDebugWorkflow } from '@/hooks/use-workflow'
import type { FieldRule, FileItem, RequestOption, UploadRequest, ValidatedError } from '@arco-design/web-vue'
import { Message } from '@arco-design/web-vue'
import { uploadFile } from '@/services/upload-file'
import { cancelWorkflowRun } from '@/services/workflow'
import { useWorkflowDebugResults } from '../hooks/use-workflow-debug-results'
import { useAccountStore } from '@/stores/account'
import { localCache, LocalCacheNamespace } from '@/utils/local-cache'
import { isWorkflowDebugRequiredValueMissing } from '@/utils/workflow-debug-input'
import { useI18n } from 'vue-i18n'
import StructuredValueEditor from '@/components/StructuredValueEditor.vue'
import WorkflowOutputRenderer from './WorkflowOutputRenderer.vue'

// 1.定义自定义组件所需数据
const props = defineProps({
  visible: { type: Boolean, required: true, default: false },
  workflow_id: { type: String, required: true, default: '' },
})
const emits = defineEmits(['update:visible', 'debug-success'])
const { t } = useI18n()
const accountStore = useAccountStore()
const { nodes } = useVueFlow()
const form = ref<Record<string, any>>({})
const nodeResults = ref<Record<string, any>[]>([])
const activatedTab = ref('input')
const hydratedDraft = ref(false)
const folderInputs = ref<Record<string, HTMLInputElement | null>>({})
const folderUploadLoading = ref<Record<string, boolean>>({})
const {
  error: debugWorkflowError,
  loading: debugWorkflowLoading,
  handleDebugWorkflow,
  cancelDebugWorkflow,
} = useDebugWorkflow()
const { clearNodeDebugResults, setLastDebugInputs, setNodeDebugResult } = useWorkflowDebugResults()
const runTraceId = ref('')
const runCancelled = ref(false)
const cancelLoading = ref(false)

const cacheScope = computed(() => {
  return localCache.createScope({
    accountId: accountStore.account.id || 'anonymous',
    workflowId: props.workflow_id || 'unknown',
  })
})

const cacheKey = computed(() => {
  return localCache.createKey({
    accountId: accountStore.account.id || 'anonymous',
    workflowId: props.workflow_id || 'unknown',
    resourceType: 'workflow-debug-input',
  })
})

// 获取当前日期和时间，用于日期类型的默认值
const getCurrentDate = () => {
  const now = new Date()
  return now.toISOString().split('T')[0] // 返回 YYYY-MM-DD 格式
}

// 获取当前日期时间，用于日期时间类型的默认值
const getCurrentDateTime = () => {
  const now = new Date()
  return now.toISOString().slice(0, 16) // 返回 YYYY-MM-DDTHH:MM 格式
}

const hasWorkflowDefaultValue = (input: Record<string, any>) => {
  return (
    input?.value?.type === 'literal' &&
    input.value.content !== undefined &&
    input.value.content !== null
  )
}

const getWorkflowDefaultValue = (input: Record<string, any>) => {
  if (!hasWorkflowDefaultValue(input)) return undefined
  const value = input.value.content
  if (Array.isArray(value) || (value && typeof value === 'object')) {
    return JSON.parse(JSON.stringify(value))
  }
  return value
}

const toDebugFormValue = (input: Record<string, any>, value: any) => {
  if (
    isStructuredInput(input) &&
    !isSchemaObjectInput(input) &&
    value !== undefined &&
    value !== null
  ) {
    return typeof value === 'string' ? value : JSON.stringify(value, null, 2)
  }
  return value
}

const parseStructuredDebugValue = (input: Record<string, any>, value: any) => {
  if (!isStructuredInput(input) || isSchemaObjectInput(input)) return value
  if (value === undefined || value === null || value === '') return {}
  return typeof value === 'string' ? JSON.parse(value) : value
}

const parseBooleanValue = (value: any) => {
  if (typeof value === 'string') return value.toLowerCase() === 'true'
  return Boolean(value)
}

const inputLabel = (input: Record<string, any>) => input?.meta?.label || input?.name || ''
const inputHint = (input: Record<string, any>, fallback: string) =>
  input?.meta?.placeholder || fallback
const inputOptions = (input: Record<string, any>) =>
  Array.isArray(input?.meta?.options)
    ? input.meta.options.map((value: string) => ({ label: value, value }))
    : []
const inputType = (input: Record<string, any>) =>
  String(input?.type || '')
    .trim()
    .toLowerCase()
const isStructuredInput = (input: Record<string, any>) =>
  ['json', 'object', 'map'].includes(inputType(input)) || input?.meta?.structured === true
const isSchemaObjectInput = (input: Record<string, any>) =>
  ['object', 'list[object]'].includes(inputType(input))
const isFolderInput = (input: Record<string, any>) =>
  inputType(input) === 'list[file]' && input?.meta?.directory_upload === true

const getDebugInputRules = (input: Record<string, any>): FieldRule[] => {
  if (!input.required || input.name === 'query') return []

  return [
    {
      validator: (value, callback) => {
        callback(
          isWorkflowDebugRequiredValueMissing(value) ? `${input.name}为必填参数` : undefined,
        )
      },
    },
  ]
}

const setFolderInput = (inputName: string, element: unknown) => {
  folderInputs.value[inputName] = element instanceof HTMLInputElement ? element : null
}

// 2.输入变量列表动态计算函数
const inputs = computed(() => {
  // 2.1 获取节点数据中的开始节点
  const startNode = nodes.value.find((item) => item.type === 'start')

  // 2.2 检查节点数据并返回
  return startNode?.data?.inputs ?? []
})

// 3.定义输出结果动态计算函数
const outputs = computed(() => {
  // 3.1 获取结束节点数据
  const endNodeResult = nodeResults.value.find((item) => item?.node_data?.node_type === 'end')

  // 3.2 如果存在则表示运行成功
  if (endNodeResult) return endNodeResult.outputs

  // 3.3 否则返回空
  return null
})

const endNodeFields = computed(() => {
  const endNode = nodes.value.find((item) => item.type === 'end')
  return endNode?.data?.outputs || []
})

// 4.定义整个工作流的响应耗时
const latency = computed(() => {
  return nodeResults.value.reduce((total, item) => total + (Number(item?.latency) || 0), 0)
})

// 5.定义工具/插件响应耗时
const toolLatency = computed(() => {
  return nodeResults.value.reduce((total, item) => {
    if (item?.node_data?.node_type === 'tool') {
      total += Number(item?.latency) || 0
    }
    return total
  }, 0)
})

// 处理文件上传
const handleFileUploadChange = (
  inputName: string,
  inputType: string,
  option: RequestOption,
): UploadRequest => {
  void (async () => {
    const { fileItem, onSuccess, onError } = option
    if (!fileItem.file) {
      onError(new Error('上传文件为空'))
      return
    }
    try {
      // 调用上传文件服务
      const resp = await uploadFile(fileItem.file)

      if (resp && resp.data) {
        // 确保设置file_url属性
        if (!resp.data.file_url) {
          console.warn('上传文件响应中缺少file_url属性')
        }

        const uploadedFile = {
          ...resp.data,
          uid: resp.data.id || `${inputName}-${Date.now()}`,
          name: resp.data.name || fileItem.file.name,
          type: resp.data.mime_type || fileItem.file.type || 'application/octet-stream',
          size: resp.data.size ?? fileItem.file.size,
          status: 'done',
        }

        // 更新表单中的文件值，同时保留稳定的 name/uid 供上传组件显示。
        if (inputType === 'file') {
          // 单文件模式，直接设置文件对象
          form.value[inputName] = uploadedFile
        } else if (inputType === 'list[file]') {
          // 多文件模式，添加到数组
          if (!form.value[inputName]) {
            form.value[inputName] = []
          }
          form.value[inputName].push(uploadedFile)
        }

        onSuccess(uploadedFile)
      } else {
        onError(new Error('上传失败'))
      }
    } catch (error) {
      onError(error)
    }
  })()

  return {}
}

// 移除已上传的文件
const handleRemoveFile = async (inputName: string, inputType: string, file: FileItem) => {
  if (inputType === 'file') {
    // 单文件模式，直接清空
    form.value[inputName] = null
  } else if (inputType === 'list[file]') {
    // 多文件模式，从数组中移除
    if (form.value[inputName] && Array.isArray(form.value[inputName])) {
      form.value[inputName] = form.value[inputName].filter((f: FileItem) => f.uid !== file.uid)
    }
  }
  return true
}

const handleFolderInput = async (inputName: string, event: Event) => {
  const target = event.target as HTMLInputElement
  const files = Array.from(target.files || [])
  if (!files.length) return

  folderUploadLoading.value[inputName] = true
  try {
    const uploadedFiles: Record<string, any>[] = []
    let skippedCount = 0
    for (const file of files) {
      try {
        const response = await uploadFile(file)
        if (!response?.data) throw new Error(t('localFiles.folderImportFailed'))
        uploadedFiles.push({
          ...response.data,
          relative_path: file.webkitRelativePath || file.name,
        })
      } catch {
        skippedCount += 1
      }
    }
    if (!uploadedFiles.length) throw new Error(t('localFiles.folderImportFailed'))
    form.value[inputName] = uploadedFiles
    Message.success(t('localFiles.folderImported', { count: uploadedFiles.length }))
    if (skippedCount) Message.warning(t('localFiles.folderFilesSkipped', { count: skippedCount }))
  } catch (error) {
    Message.error(error instanceof Error ? error.message : t('localFiles.folderImportFailed'))
  } finally {
    folderUploadLoading.value[inputName] = false
    target.value = ''
  }
}

// 5.定义预处理表单数据函数
const preprocessFormData = () => {
  const processedData: Record<string, any> = {}
  inputs.value.forEach((input) => {
    const value = form.value[input.name]
    const type = inputType(input)

    // 针对不同类型的数据进行预处理
    if (type === 'file' && value?.id) {
      processedData[input.name] = {
        type: 'file',
        id: value.id,
        name: value.name,
        key: value.key,
      }
    } else if (type === 'list[file]' && Array.isArray(value)) {
      processedData[input.name] = value.map((file) => ({
        type: 'file',
        id: file.id,
        name: file.name,
        key: file.key,
        ...(file.relative_path ? { relative_path: file.relative_path } : {}),
      }))
    } else if (type === 'int' && value !== undefined && value !== '') {
      // 处理整数类型
      processedData[input.name] = parseInt(value, 10)
    } else if (type === 'float' && value !== undefined && value !== '') {
      // 处理浮点数类型
      processedData[input.name] = parseFloat(value)
    } else if (type === 'boolean' && value !== undefined) {
      // 处理布尔类型
      processedData[input.name] = parseBooleanValue(value)
    } else if (type === 'date' && value) {
      // 处理日期类型，确保是YYYY-MM-DD格式
      const dateValue = value instanceof Date ? value : new Date(value)
      const dateStr = dateValue.toISOString().split('T')[0]
      processedData[input.name] = dateStr
    } else if (type === 'datetime' && value) {
      // 处理日期时间类型，确保是ISO格式
      const dateValue = value instanceof Date ? value : new Date(value)
      processedData[input.name] = dateValue.toISOString()
    } else if (isStructuredInput(input)) {
      processedData[input.name] = parseStructuredDebugValue(input, value)
    } else {
      // 其他类型直接传递
      processedData[input.name] = value
    }
  })
  return processedData
}

const buildDefaultForm = () => {
  const defaultForm: Record<string, any> = {}
  if (inputs.value && inputs.value.length > 0) {
    inputs.value.forEach((input) => {
      const workflowDefaultValue = getWorkflowDefaultValue(input)
      if (workflowDefaultValue !== undefined) {
        defaultForm[input.name] = toDebugFormValue(input, workflowDefaultValue)
      } else if (isSchemaObjectInput(input)) {
        defaultForm[input.name] = inputType(input) === 'list[object]' ? [] : {}
      } else if (inputType(input) === 'date') {
        defaultForm[input.name] = getCurrentDate()
      } else if (inputType(input) === 'datetime') {
        defaultForm[input.name] = getCurrentDateTime()
      }
    })
  }
  return defaultForm
}

const loadDebugInputDraft = async () => {
  const draft = await localCache.get<Record<string, any>>(
    LocalCacheNamespace.workflowDebug,
    cacheKey.value,
  )
  const nextForm = buildDefaultForm()
  const inputByName = new Map(inputs.value.map((input) => [input.name, input]))
  const allowedNames = new Set(inputByName.keys())
  Object.entries(draft || {}).forEach(([key, value]) => {
    const input = inputByName.get(key)
    if (allowedNames.has(key) && input) nextForm[key] = toDebugFormValue(input, value)
  })
  form.value = nextForm
  hydratedDraft.value = true
  try {
    setLastDebugInputs(preprocessFormData())
  } catch (error) {
    setLastDebugInputs({})
  }
}

const saveDebugInputDraft = async () => {
  if (!props.workflow_id || !props.visible || !hydratedDraft.value) return
  await localCache.set<Record<string, any>>(
    LocalCacheNamespace.workflowDebug,
    cacheKey.value,
    form.value,
    {
      scope: cacheScope.value,
      schemaVersion: 1,
    },
  )
}

const consumeWorkflowEvent = (event_response: Record<string, any>) => {
  const event = event_response?.event || event_response?.data?.event
  const data = event_response?.data ?? {}
  if (data?.event === 'run_started') {
    runTraceId.value = data.run_trace_id || ''
    return
  }
  if (data?.event === 'workflow_cancelled') {
    runCancelled.value = true
    return
  }
  if (event === 'error' || data?.event === 'error' || data?.code === 'fail') {
    debugWorkflowError.value = data?.message || data?.observation || '工作流运行失败'
    return
  }
  if (!data?.node_data?.id) return
  nodeResults.value.push(data)
  setNodeDebugResult(data.node_data.id, {
    record_id: data.debug_record_id || data.record_id || data.id,
    status: data.status,
    inputs: data.inputs,
    outputs: data.outputs,
    error: data.error,
    latency: data.latency,
  })
}

const cancelRun = async () => {
  if (!debugWorkflowLoading.value || cancelLoading.value) return

  cancelLoading.value = true
  try {
    if (runTraceId.value) {
      const response = await cancelWorkflowRun(props.workflow_id, runTraceId.value)
      if (response?.data?.status && response.data.status !== 'cancelled') {
        Message.info('工作流已结束，无需中断')
        return
      }
    }
    runCancelled.value = true
    cancelDebugWorkflow()
    Message.info('工作流已中断')
  } catch (error) {
    Message.error(error instanceof Error ? error.message : '中断工作流失败')
  } finally {
    cancelLoading.value = false
  }
}

// 6.定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 6.1 运行前先将历史运行清空
  nodeResults.value = []
  debugWorkflowError.value = ''
  runTraceId.value = ''
  runCancelled.value = false
  clearNodeDebugResults()

  // 6.2 检查表单是否出错，如果出错则直接结束
  if (errors) {
    // 检查必填字段
    const missingRequiredFields = inputs.value
      .filter(
        (input) =>
          input.required && isWorkflowDebugRequiredValueMissing(form.value[input.name]),
      )
      .map((input) => input.name)

    if (missingRequiredFields.length > 0) {
      const fieldNames = missingRequiredFields.join(', ')
      Message.error(`请填写必填参数: ${fieldNames}`)
      return
    }

    // 检查是否只有query字段错误，且存在文件上传
    const hasFileUploaded = Object.keys(form.value).some((key) => {
      const value = form.value[key]
      return (
        value &&
        typeof value === 'object' &&
        ((value.key && value.id) || (Array.isArray(value) && value.length > 0))
      )
    })

    // 如果只有query错误且已上传文件，忽略错误继续执行
    if (hasFileUploaded && Object.keys(errors).length === 1 && errors['query']) {
      // 继续执行
    } else {
      return // 其他错误，终止执行
    }
  }

  // 6.3 将tab选项切换到输出选项卡
  activatedTab.value = 'output'

  // 6.4 预处理表单数据
  let processedForm: Record<string, any>
  try {
    processedForm = preprocessFormData()
  } catch (error) {
    Message.error('JSON/Map 输入不是合法 JSON，请检查后重试')
    return
  }
  setLastDebugInputs(processedForm)
  await saveDebugInputDraft()

  // 6.5 调用hooks发起请求
  const isSucceeded = await handleDebugWorkflow(
    props.workflow_id,
    processedForm,
    consumeWorkflowEvent,
  )

  if (isSucceeded && !runCancelled.value) emits('debug-success')
}

// 7.监听调试模态窗的显示或隐藏
watch(
  () => props.visible,
  async (newValue) => {
    if (newValue) {
      debugWorkflowError.value = ''
      nodeResults.value = []
      clearNodeDebugResults()
      runTraceId.value = ''
      runCancelled.value = false
      cancelLoading.value = false
      activatedTab.value = 'input'
      hydratedDraft.value = false
      await loadDebugInputDraft()
    }
  },
)

watch(
  form,
  () => {
    void saveDebugInputDraft()
  },
  { deep: true },
)
</script>

<template>
  <div
    v-if="props.visible"
    class="absolute right-0 top-0 bottom-0 w-[400px] bg-white z-50 border-l overflow-scroll scrollbar-w-none p-4"
  >
    <!-- 调试面板标题 -->
    <div class="flex items-center justify-between mb-2">
      <!-- 左侧标题 -->
      <div class="text-base font-bold text-gray-700">工作流调试</div>
      <!-- 右侧关闭按钮 -->
      <a-button
        size="mini"
        type="text"
        class="!text-gray-700"
        @click="() => emits('update:visible', false)"
      >
        <template #icon>
          <icon-close />
        </template>
      </a-button>
    </div>
    <!-- tab面板 -->
    <a-tabs v-model:active-key="activatedTab">
      <a-tab-pane key="input" title="输入">
        <!-- 无输入数据样式 -->
        <a-empty v-if="inputs.length <= 0" class="my-4">该工作流暂无输入数据</a-empty>
        <!-- 有数据的UI -->
        <a-form :model="form" layout="vertical" @submit="onSubmit">
          <!-- 输入数据表单列表 -->
          <a-form-item
            v-for="(input, idx) in inputs"
            :key="idx"
            :field="input.name"
            hide-asterisk
            :rules="getDebugInputRules(input)"
          >
            <template #label>
              <div class="flex items-center gap-2">
                <div class="">{{ inputLabel(input) }}</div>
                <div v-if="input.required && input.name !== 'query'" class="text-red-700">*</div>
                <div class="text-xs text-gray-500 bg-gray-200 px-1 py-0.5 rounded flex-shrink-0">
                  {{ input.type }}
                </div>
              </div>
            </template>
            <p v-if="input.description" class="mt-1 text-xs text-gray-500">
              {{ input.description }}
            </p>
            <!-- 枚举选择 -->
            <a-select
              v-if="inputOptions(input).length"
              v-model="form[input.name]"
              :options="inputOptions(input)"
              :placeholder="inputHint(input, '请选择')"
              class="!rounded-lg"
            />
            <!-- 字符串输入 -->
            <a-input
              v-else-if="inputType(input) === 'string'"
              v-model="form[input.name]"
              :placeholder="inputHint(input, '请输入内容')"
              class="!rounded-lg"
            />
            <!-- 多行文本输入 -->
            <a-textarea
              v-else-if="inputType(input) === 'text'"
              v-model="form[input.name]"
              :placeholder="inputHint(input, '请输入内容')"
              class="!rounded-lg"
              :auto-size="{ minRows: 3, maxRows: 8 }"
            />
            <!-- 结构化 JSON 输入 -->
            <StructuredValueEditor
              v-else-if="isSchemaObjectInput(input)"
              :field="input"
              v-model="form[input.name]"
            />
            <a-textarea
              v-else-if="isStructuredInput(input)"
              v-model="form[input.name]"
              :placeholder="inputHint(input, '请输入合法 JSON')"
              class="!rounded-lg"
              :auto-size="{ minRows: 5, maxRows: 12 }"
            />
            <!-- 数字输入 -->
            <a-input-number
              v-else-if="['int', 'float'].includes(inputType(input))"
              v-model="form[input.name]"
              placeholder="请输入参考值"
              class="!rounded-lg"
            />
            <!-- 布尔值输入 -->
            <a-radio-group v-else-if="inputType(input) === 'boolean'" v-model="form[input.name]">
              <a-radio :value="true">是</a-radio>
              <a-radio :value="false">否</a-radio>
            </a-radio-group>
            <!-- 基础列表输入 -->
            <a-input-tag
              v-else-if="inputType(input).startsWith('list') && inputType(input) !== 'list[file]'"
              v-model="form[input.name]"
              :placeholder="inputHint(input, '输入后按回车添加一项')"
              class="!rounded-lg"
            />
            <!-- 日期选择器 -->
            <a-date-picker
              v-else-if="inputType(input) === 'date'"
              v-model="form[input.name]"
              class="!rounded-lg w-full"
              :default-value="getCurrentDate()"
            />
            <!-- 日期时间选择器 -->
            <a-date-picker
              v-else-if="inputType(input) === 'datetime'"
              v-model="form[input.name]"
              class="!rounded-lg w-full"
              show-time
              format="YYYY-MM-DD HH:mm"
              :default-value="getCurrentDateTime()"
            />
            <!-- 文件上传 - 单文件 -->
            <a-upload
              v-else-if="inputType(input) === 'file'"
              accept=".pdf,.doc,.docx,.txt,.md,.jpg,.jpeg,.png,.webp,.gif,.svg"
              :limit="1"
              :multiple="false"
              tip="支持PDF、TXT、DOC、DOCX、MD等文档格式及JPG、PNG、GIF等图片格式"
              :file-list="form[input.name] ? [form[input.name]] : []"
              :custom-request="(option) => handleFileUploadChange(input.name, input.type, option)"
              :on-before-remove="(file) => handleRemoveFile(input.name, input.type, file)"
            >
              <template #upload-button>
                <a-button type="primary" size="mini"> 上传文件 </a-button>
              </template>
            </a-upload>
            <!-- 文件上传 - 多文件 -->
            <template v-else-if="isFolderInput(input)">
              <input
                :ref="(element) => setFolderInput(input.name, element)"
                class="hidden"
                type="file"
                webkitdirectory
                directory
                multiple
                @change="handleFolderInput(input.name, $event)"
              />
              <a-space direction="vertical" fill>
                <a-button
                  type="primary"
                  size="mini"
                  :loading="folderUploadLoading[input.name]"
                  @click="folderInputs[input.name]?.click()"
                >
                  {{ t('localFiles.selectFolder') }}
                </a-button>
                <span v-if="form[input.name]?.length" class="text-xs text-gray-500">
                  {{ t('localFiles.folderFilesSelected', { count: form[input.name].length }) }}
                </span>
              </a-space>
            </template>
            <a-upload
              v-else-if="inputType(input) === 'list[file]'"
              accept=".pdf,.doc,.docx,.txt,.md,.jpg,.jpeg,.png,.webp,.gif,.svg"
              :limit="10"
              :multiple="true"
              tip="支持PDF、TXT、DOC、DOCX、MD等文档格式及JPG、PNG、GIF等图片格式，最多10个文件"
              :file-list="form[input.name] || []"
              :custom-request="(option) => handleFileUploadChange(input.name, input.type, option)"
              :on-before-remove="(file) => handleRemoveFile(input.name, input.type, file)"
            >
              <template #upload-button>
                <a-button type="primary" size="mini"> 上传多个文件 </a-button>
              </template>
            </a-upload>
          </a-form-item>
          <a-button
            :loading="debugWorkflowLoading"
            type="primary"
            html-type="submit"
            long
            class="rounded-lg"
          >
            <template #icon>
              <icon-play-arrow />
            </template>
            开始运行
          </a-button>
        </a-form>
      </a-tab-pane>
      <a-tab-pane key="output" title="输出">
        <!-- 运行中的状态 -->
        <div
          v-if="debugWorkflowLoading"
          class="flex flex-col gap-2 bg-green-100 rounded-lg border border-green-500 p-3 mb-2"
        >
          <!-- 加载状态 -->
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <icon-loading class="text-green-500" />
              <div class="text-green-500">工作流运行中</div>
            </div>
            <a-button
              size="small"
              type="outline"
              status="danger"
              :loading="cancelLoading"
              class="rounded-lg"
              @click="cancelRun"
            >
              <template #icon><icon-close /></template>
              中断运行
            </a-button>
          </div>
          <!-- 当前执行完成的节点 -->
          <div class="text-gray-500 text-xs">
            已成功运行节点【{{ nodeResults.slice(-1)[0]?.node_data?.title ?? '-' }}】
          </div>
        </div>
        <!-- 已中断状态 -->
        <div
          v-else-if="runCancelled"
          class="flex flex-col gap-2 bg-orange-50 rounded-lg border border-orange-300 p-3 mb-2"
        >
          <div class="flex items-center gap-2 text-orange-600">
            <icon-close-circle />
            <div>工作流已中断</div>
          </div>
          <div class="text-xs text-gray-500">已停止继续执行，已完成的节点结果仍保留。</div>
        </div>
        <!-- 非运行时状态 -->
        <div v-else class="flex flex-col gap-2">
          <!-- 运行失败UI -->
          <div
            v-if="debugWorkflowError"
            class="flex flex-col gap-2 bg-red-100 p-3 rounded-lg border border-red-700"
          >
            <div class="flex items-center gap-2 text-red-500">
              <icon-exclamation-circle-fill />
              <div>工作流运行失败</div>
            </div>
            <div class="text-xs text-gray-500">{{ debugWorkflowError }}</div>
          </div>
          <!-- 运行成功UI -->
          <div
            v-if="outputs"
            class="flex flex-col gap-2 bg-green-100 p-3 rounded-lg border border-green-500"
          >
            <!-- 状态统计 -->
            <div class="flex items-center gap-2 text-green-500">
              <icon-check-circle-fill />
              <div class="">运行成功</div>
            </div>
            <!-- 数据统计 -->
            <div class="flex items-center gap-2 text-xs">
              <div class="flex-1 flex flex-col gap-2">
                <div class="text-gray-500">总消耗</div>
                <div class="text-gray-700">500 Tokens</div>
              </div>
              <div class="flex-1 flex flex-col gap-2">
                <div class="text-gray-500">总用时</div>
                <div class="text-gray-700">{{ latency.toFixed(2) }}s</div>
              </div>
              <div class="flex-1 flex flex-col gap-2">
                <div class="text-gray-500">插件消耗</div>
                <div class="text-gray-700">{{ toolLatency.toFixed(2) }}s</div>
              </div>
            </div>
          </div>
          <!-- 运行结果：默认按结束节点字段渲染，也可切换回 JSON -->
          <WorkflowOutputRenderer v-if="outputs" :outputs="outputs" :fields="endNodeFields" />
        </div>
        <!-- 空数据状态 -->
        <a-empty
          v-if="!debugWorkflowLoading && !runCancelled && !outputs && !debugWorkflowError"
          class="my-4"
        >
          该工作流暂无运行调试结果
        </a-empty>
      </a-tab-pane>
    </a-tabs>
  </div>
</template>
