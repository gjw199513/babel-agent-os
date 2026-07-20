import { ref } from 'vue'
import { Message, Modal } from '@arco-design/web-vue'
import {
  createToolProvider,
  deleteToolProvider,
  getToolProvider,
  getToolProvidersWithPage,
  updateToolProvider,
  validateToolSchema,
} from '@/services/tool'
import type { CreateToolProviderRequest } from '@/models/tool'

export const useGetToolProvider = () => {
  const loading = ref(false)
  const tool_provider = ref<Record<string, any>>({})
  const loadToolProvider = async (providerId: string) => {
    loading.value = true
    try {
      tool_provider.value = (await getToolProvider(providerId)).data
    } finally {
      loading.value = false
    }
  }
  return { loading, tool_provider, loadToolProvider }
}

export const useGetToolProvidersWithPage = () => {
  const loading = ref(false)
  const tool_providers = ref<Record<string, any>[]>([])
  const paginator = ref({ current_page: 1, page_size: 20, total_page: 0, total_record: 0 })
  const loadToolProviders = async (init = false, searchWord = '') => {
    if (init) paginator.value = { current_page: 1, page_size: 20, total_page: 0, total_record: 0 }
    else if (paginator.value.current_page > paginator.value.total_page) return
    loading.value = true
    try {
      const data = (await getToolProvidersWithPage(
        paginator.value.current_page,
        paginator.value.page_size,
        searchWord,
      )).data
      paginator.value = data.paginator
      if (paginator.value.current_page <= paginator.value.total_page) paginator.value.current_page += 1
      if (init) tool_providers.value = data.list
      else tool_providers.value.push(...data.list)
    } finally {
      loading.value = false
    }
  }
  return { loading, tool_providers, paginator, loadToolProviders }
}

export const useProtocolToolMutations = () => {
  const loading = ref(false)
  const run = async (action: () => Promise<any>) => {
    loading.value = true
    try {
      const response = await action()
      Message.success(response.message)
      return response
    } finally {
      loading.value = false
    }
  }
  const handleCreate = (request: CreateToolProviderRequest) => run(() => createToolProvider(request))
  const handleUpdate = (providerId: string, request: CreateToolProviderRequest) => run(() => updateToolProvider(providerId, request))
  const handleDelete = (providerId: string, callback?: () => void) => {
    Modal.warning({
      title: '删除这个工具?',
      content: '如果工具仍被工作流或对话服务引用，系统会阻止删除并提示引用位置。',
      hideCancel: false,
      onOk: async () => {
        await run(() => deleteToolProvider(providerId))
        callback?.()
      },
    })
  }
  return { loading, handleCreate, handleUpdate, handleDelete }
}

export const useValidateProtocolTool = () => {
  const loading = ref(false)
  const preview = ref<any[]>([])
  const handleValidate = async (sourceType: string, schema: string) => {
    loading.value = true
    try {
      const response = await validateToolSchema(sourceType, schema)
      preview.value = response.data
      return response.data
    } finally {
      loading.value = false
    }
  }
  return { loading, preview, handleValidate }
}
