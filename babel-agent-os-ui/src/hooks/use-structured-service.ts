import { ref } from 'vue'
import {
  getStructuredServices,
  getStructuredService,
  createStructuredService,
  updateStructuredService,
  deleteStructuredService,
  executeStructuredService,
  getExecutions,
  getExecution,
  getStatistics
} from '@/services/structured-service'
import type { StructuredService, StructuredServiceExecution } from '@/models/structured-service'
import { Message } from '@arco-design/web-vue'

// 获取结构化服务列表
export const useGetStructuredServices = () => {
  const loading = ref(false)
  const structuredServices = ref<StructuredService[]>([])
  const error = ref<string | null>(null)
  const pagination = ref({ page: 1, size: 20, total: 0 })

  const fetchStructuredServices = async (params: { page?: number; size?: number; search_word?: string } = {}) => {
    loading.value = true
    error.value = null
    try {
      const resp = await getStructuredServices(params)
      structuredServices.value = resp.data.list || []
      pagination.value = {
        page: resp.data.paginator.current_page,
        size: resp.data.paginator.page_size,
        total: resp.data.paginator.total_record
      }
    } catch (e: any) {
      error.value = e.message || '获取结构化服务列表失败'
    } finally {
      loading.value = false
    }
  }

  return { loading, structuredServices, error, pagination, fetchStructuredServices }
}

// 获取单个结构化服务详情
export const useGetStructuredService = () => {
  const loading = ref(false)
  const assistant = ref<StructuredService | null>(null)
  const error = ref<string | null>(null)
  // 添加请求缓存
  const requestCache = new Map<string, StructuredService>()
  // 记录进行中的请求，防止同一ID的并发请求
  const pendingRequests = new Map<string, Promise<StructuredService | null>>()
  let requestVersion = 0

  const fetchStructuredService = async (id: string) => {
    const version = ++requestVersion
    // 确保id是字符串
    const safeId = String(id || '')

    // 严格检查ID有效性
    if (!safeId || safeId === 'undefined' || safeId === undefined) {
      if (version === requestVersion) {
        assistant.value = null
        loading.value = false
      }
      if (version === requestVersion) error.value = '结构化服务ID无效'
      return null
    }

    if (version === requestVersion) assistant.value = null

    // 检查是否有相同ID的请求正在进行中
    if (pendingRequests.has(safeId)) {
      const pendingRequest = pendingRequests.get(safeId) as Promise<StructuredService | null>
      pendingRequest.then((result) => {
        if (version === requestVersion) {
          assistant.value = result
          loading.value = false
        }
      })
      return pendingRequest
    }

    // 检查缓存
    if (requestCache.has(safeId)) {
      if (version === requestVersion) {
        assistant.value = requestCache.get(safeId) || null
        loading.value = false
      }
      return assistant.value
    }

    loading.value = true
    error.value = null

    // 创建请求Promise并记录
    const requestPromise = new Promise<StructuredService | null>((resolve) => {
      try {
        getStructuredService(safeId).then(response => {
          if (response && response.code === 'success' && response.data) {
            if (version === requestVersion) assistant.value = response.data
            // 添加到缓存
            requestCache.set(safeId, response.data)
            resolve(response.data)
          } else {
            if (version === requestVersion) error.value = '获取结构化服务详情失败：响应格式不正确'
            resolve(null)
          }
        }).catch(e => {
          if (version === requestVersion) error.value = e.message || '获取结构化服务详情失败'
          resolve(null)
        }).finally(() => {
          if (version === requestVersion) loading.value = false
          // 请求完成后，移除记录
          pendingRequests.delete(safeId)
        })
      } catch (e: any) {
        error.value = e.message || '获取结构化服务详情失败'
        loading.value = false
        pendingRequests.delete(safeId)
        resolve(null)
      }
    })

    // 记录请求
    pendingRequests.set(safeId, requestPromise)
    return requestPromise
  }

  const refreshStructuredService = async (id: string) => {
    const safeId = String(id || '')
    requestCache.delete(safeId)
    return fetchStructuredService(safeId)
  }

  return { loading, assistant, error, fetchStructuredService, refreshStructuredService }
}

// 创建结构化服务
export const useCreateStructuredService = () => {
  const loading = ref(false)
  const error = ref<string | null>(null)

  const handleCreateStructuredService = async (payload: Partial<StructuredService>) => {
    loading.value = true
    error.value = null
    try {
      const res = await createStructuredService(payload)
      Message.success('创建结构化服务成功')
      return res
    } catch (e: any) {
      error.value = e.message || '创建结构化服务失败'
      throw e
    } finally {
      loading.value = false
    }
  }

  return { loading, error, handleCreateStructuredService }
}

// 更新结构化服务
export const useUpdateStructuredService = () => {
  const loading = ref(false)
  const error = ref<string | null>(null)

  const handleUpdateStructuredService = async (id: string, payload: Partial<StructuredService>) => {
    loading.value = true
    error.value = null
    try {
      const res = await updateStructuredService(id, payload)
      Message.success('更新结构化服务成功')
      return res
    } catch (e: any) {
      error.value = e.message || '更新结构化服务失败'
      throw e
    } finally {
      loading.value = false
    }
  }

  return { loading, error, handleUpdateStructuredService }
}

// 删除结构化服务
export const useDeleteStructuredService = () => {
  const loading = ref(false)
  const error = ref<string | null>(null)

  const handleDeleteStructuredService = async (id: string) => {
    loading.value = true
    error.value = null
    try {
      await deleteStructuredService(id)
      Message.success('删除结构化服务成功')
    } catch (e: any) {
      error.value = e.message || '删除结构化服务失败'
      throw e
    } finally {
      loading.value = false
    }
  }

  return { loading, error, handleDeleteStructuredService }
}

// 执行结构化服务
export const useExecuteStructuredService = () => {
  const executing = ref(false)
  const execution = ref<StructuredServiceExecution | null>(null)
  const error = ref<string | null>(null)

  const handleExecuteStructuredService = async (id: string, formData: any) => {
    executing.value = true
    error.value = null
    try {
      const result = await executeStructuredService(id, formData)
      if (result.data) {
        execution.value = result.data
        return result.data
      } else {
        throw new Error('执行结构化服务响应格式错误')
      }
    } catch (e: any) {
      error.value = e.message || '执行结构化服务失败'
      throw e
    } finally {
      executing.value = false
    }
  }

  return { executing, execution, error, handleExecuteStructuredService }
}

// 获取执行历史
export const useGetExecutions = () => {
  const loadingHistory = ref(false)
  const executions = ref<StructuredServiceExecution[]>([])
  const error = ref<string | null>(null)
  const pagination = ref({ page: 1, size: 20, total: 0 })

  const fetchExecutions = async (structuredServiceId: string, params: { page?: number; size?: number } = {}) => {
    loadingHistory.value = true
    error.value = null
    try {
      const resp = await getExecutions(structuredServiceId, params)
      executions.value = resp.data.list || []
      pagination.value = {
        page: resp.data.paginator.current_page,
        size: resp.data.paginator.page_size,
        total: resp.data.paginator.total_record
      }
      return resp
    } catch (e: any) {
      error.value = e.message || '获取执行历史失败'
      throw e
    } finally {
      loadingHistory.value = false
    }
  }

  return { loadingHistory, executions, error, pagination, fetchExecutions }
}

// 获取单次执行详情
export const useGetExecution = () => {
  const loading = ref(false)
  const execution = ref<StructuredServiceExecution | null>(null)
  const error = ref<string | null>(null)

  const fetchExecution = async (structuredServiceId: string, executionId: string) => {
    loading.value = true
    error.value = null
    try {
      const result = await getExecution(structuredServiceId, executionId)
      if (result.data) {
        execution.value = result.data
        return result.data
      } else {
        throw new Error('获取执行详情响应格式错误')
      }
    } catch (e: any) {
      error.value = e.message || '获取执行详情失败'
      throw e
    } finally {
      loading.value = false
    }
  }

  return { loading, execution, error, fetchExecution }
}

// 获取统计数据
export const useGetStatistics = () => {
  const loading = ref(false)
  const statistics = ref<{ total_executions: number; success_rate: number; avg_execution_time: number }>({
    total_executions: 0,
    success_rate: 0,
    avg_execution_time: 0
  })
  const error = ref<string | null>(null)

  const fetchStatistics = async (structuredServiceId: string) => {
    loading.value = true
    error.value = null
    try {
      const result = await getStatistics(structuredServiceId)
      if (result.data) {
        statistics.value = result.data
        return result.data
      } else {
        throw new Error('获取统计数据响应格式错误')
      }
    } catch (e: any) {
      error.value = e.message || '获取统计数据失败'
      throw e
    } finally {
      loading.value = false
    }
  }

  return { loading, statistics, error, fetchStatistics }
}
