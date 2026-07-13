import { get, post, ssePost } from '@/utils/request'
import { httpCode } from '@/config'
import type {
  CreateWorkflowRequest,
  GetDraftGraphResponse,
  GetWorkflowResponse,
  GetWorkflowsWithPageRequest,
  GetWorkflowsWithPageResponse,
  UpdateDraftGraphRequest,
  UpdateWorkflowRequest,
  RunWorkflowModelComparisonRequest,
  WorkflowModelComparison,
  MultiAgentOrchestration,
  MultiAgentGraphVersion,
  MultiAgentTemplate,
  MultiAgentRunTrace,
  MultiAgentStreamEvent,
  RunMultiAgentOrchestrationRequest,
  MultiAgentDraftGraphPreview,
  WorkflowNodeDebugRecord,
  WorkflowRunTrace,
  WorkflowRunTraceDetail,
} from '@/models/workflow'
import type { BasePaginatorRequest, BasePaginatorResponse, BaseResponse } from '@/models/base'

// 获取工作流分页列表数据
export const getWorkflowsWithPage = (req: GetWorkflowsWithPageRequest) => {
  return get<GetWorkflowsWithPageResponse>(`/workflows`, { params: req })
}

// 在当前账号下新增工作流
export const createWorkflow = (req: CreateWorkflowRequest) => {
  return post<BaseResponse<{ id: string }>>(`/workflows`, { body: req })
}

// 修改工作流基础信息
export const updateWorkflow = (workflow_id: string, req: UpdateWorkflowRequest) => {
  return post<BaseResponse<any>>(`/workflows/${workflow_id}`, { body: req })
}

// 获取工作流基础信息
export const getWorkflow = (workflow_id: string) => {
  return get<GetWorkflowResponse>(`/workflows/${workflow_id}`)
}

// 删除指定的工作流
export const deleteWorkflow = (workflow_id: string) => {
  return post<BaseResponse<any>>(`/workflows/${workflow_id}/delete`)
}

// 获取指定工作流的graph图草稿配置
export const getDraftGraph = (workflow_id: string) => {
  return get<GetDraftGraphResponse>(`/workflows/${workflow_id}/draft-graph`)
}

// 获取指定工作流的已发布graph图配置
export const getPublishedGraph = (workflow_id: string) => {
  return get<GetDraftGraphResponse>(`/workflows/${workflow_id}/graph`)
}

// 更新指定工作流的graph图草稿配置
export const updateDraftGraph = (workflow_id: string, req: UpdateDraftGraphRequest) => {
  return post<BaseResponse<any>>(`/workflows/${workflow_id}/draft-graph`, { body: req })
}

// 发布指定的工作流
export const publishWorkflow = (workflow_id: string) => {
  return post<BaseResponse<any>>(`/workflows/${workflow_id}/publish`)
}

// 取消发布指定的工作流
export const cancelPublishWorkflow = (workflow_id: string) => {
  return post<BaseResponse<any>>(`/workflows/${workflow_id}/cancel-publish`)
}

// 导出工作流YAML配置
export const exportWorkflowYaml = (workflow_id: string) => {
  // 获取API地址
  const url = `${import.meta.env.VITE_API_PREFIX}/workflows/${workflow_id}/export-yaml`
  // 不使用window.open直接下载，而是返回URL供fetch使用
  return url
}

// 下载工作流YAML
export const downloadWorkflowYaml = async (id: string) => {
  try {
    // 获取API URL
    const url = exportWorkflowYaml(id)

    // 获取凭证信息
    const credential = JSON.parse(localStorage.getItem('credential') || '{}')
    const headers = new Headers({
      'Content-Type': 'application/json',
    })

    if (credential.access_token) {
      headers.append('Authorization', `Bearer ${credential.access_token}`)
    }

    const response = await fetch(url, {
      method: 'GET',
      headers,
      credentials: 'include',
    })

    if (!response.ok) {
      const errorData = await response.json()
      throw new Error(errorData.message || '下载工作流失败')
    }

    // 获取并记录Content-Disposition头部值，用于调试
    const contentDisposition = response.headers.get('Content-Disposition')

    // 设置包含ID的回退文件名
    let filename = `workflow_${id}.yaml`

    if (contentDisposition) {
      // 1. 优先尝试 filename* (RFC 5987 标准，处理非ASCII字符)
      // Regex: filename*=UTF-8''<encoded_name> (允许后面有分号或结束)
      const filenameStarRegex = /filename\*=UTF-8''([^;]+)/i
      const filenameStarMatch = contentDisposition.match(filenameStarRegex)

      if (filenameStarMatch && filenameStarMatch[1]) {
        try {
          filename = decodeURIComponent(filenameStarMatch[1])
        } catch (e) {
          console.error('解码 filename* 失败:', filenameStarMatch[1], e)
        }
      }
    }

    const blob = await response.blob()

    // 创建下载链接并触发下载
    const downloadUrl = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = downloadUrl
    link.setAttribute('download', filename)

    document.body.appendChild(link)
    link.click()

    // 清理创建的对象
    link.parentNode?.removeChild(link)
    window.URL.revokeObjectURL(downloadUrl)

    return true
  } catch (error) {
    console.error('下载工作流YAML失败:', error)
    throw error
  }
}

// 导入工作流YAML
export const importWorkflowYaml = async (file: File) => {
  const formData = new FormData()
  formData.append('file', file)

  try {
    // 获取认证信息
    const credential = JSON.parse(localStorage.getItem('credential') || '{}')
    const token = credential.access_token || ''

    const response = await fetch(`${import.meta.env.VITE_API_PREFIX}/workflows/import-yaml`, {
      method: 'POST',
      body: formData,
      headers: {
        // 不设置Content-Type，让浏览器自动处理multipart/form-data边界
        Authorization: `Bearer ${token}`,
      },
      credentials: 'include',
    })

    const payload = await response.json()

    if (!response.ok) {
      // 尝试解析详细错误信息
      console.error('导入失败:', payload)
      throw new Error(payload.message || payload.data?.file || '导入失败')
    }

    if (payload.code !== httpCode.success) {
      console.error('导入失败:', payload)
      throw new Error(payload.message || payload.data?.file || '导入失败')
    }

    return payload
  } catch (error) {
    console.error('导入出错:', error)
    throw error
  }
}

// 工作流调试，该接口为流式事件输出
export const debugWorkflow = (
  workflow_id: string,
  inputs: Record<string, any>,
  onData: (event_response: Record<string, any>) => void,
) => {
  return ssePost(`/workflows/${workflow_id}/debug`, { body: inputs }, onData)
}

// 提交 Workflow 人工确认节点的批准/取消决定，并恢复该运行轨迹。
export const resolveWorkflowHumanDecision = (
  workflow_id: string,
  trace_id: string,
  node_id: string,
  approved: boolean,
  onData: (event_response: Record<string, any>) => void,
) => {
  return ssePost(
    `/workflows/${workflow_id}/run-traces/${trace_id}/human-decision`,
    { body: { node_id, approved } },
    onData,
  )
}

export const debugWorkflowNode = (
  workflow_id: string,
  node_id: string,
  inputs: Record<string, any>,
) => {
  return post<BaseResponse<WorkflowNodeDebugRecord>>(
    `/workflows/${workflow_id}/debug-nodes/${node_id}/run`,
    { body: inputs },
  )
}

export const getWorkflowNodeDebugHistories = (
  workflow_id: string,
  node_id: string,
  limit: number = 10,
) => {
  return get<BaseResponse<WorkflowNodeDebugRecord[]>>(
    `/workflows/${workflow_id}/debug-nodes/${node_id}/histories`,
    { params: { limit } },
  )
}

export const getWorkflowPinnedNodeDebugRecords = (workflow_id: string) => {
  return get<BaseResponse<WorkflowNodeDebugRecord[]>>(`/workflows/${workflow_id}/debug-nodes/pins`)
}

export const getWorkflowRunTraces = (workflow_id: string, limit: number = 20) => {
  return get<BaseResponse<WorkflowRunTrace[]>>(`/workflows/${workflow_id}/run-traces`, {
    params: { limit },
  })
}

export const getWorkflowRunTraceDetail = (workflow_id: string, trace_id: string) => {
  return get<BaseResponse<WorkflowRunTraceDetail>>(
    `/workflows/${workflow_id}/run-traces/${trace_id}`,
  )
}

export const pinWorkflowNodeDebugRecord = (
  workflow_id: string,
  node_id: string,
  debug_record_id?: string,
) => {
  return post<BaseResponse<WorkflowNodeDebugRecord>>(
    `/workflows/${workflow_id}/debug-nodes/${node_id}/pin`,
    { body: { debug_record_id } },
  )
}

export const unpinWorkflowNodeDebugRecord = (workflow_id: string, node_id: string) => {
  return post<BaseResponse<any>>(`/workflows/${workflow_id}/debug-nodes/${node_id}/unpin`)
}

export const runWorkflowModelComparison = (
  workflow_id: string,
  node_id: string,
  req: RunWorkflowModelComparisonRequest,
) => {
  return post<BaseResponse<WorkflowModelComparison>>(
    `/workflows/${workflow_id}/model-comparisons/nodes/${node_id}/run`,
    { body: req },
  )
}

export const getWorkflowModelComparisons = (
  workflow_id: string,
  params: { node_id?: string; pinned_only?: boolean; limit?: number } = {},
) => {
  return get<BaseResponse<WorkflowModelComparison[]>>(`/workflows/${workflow_id}/model-comparisons`, {
    params,
  })
}

export const pinWorkflowModelComparison = (workflow_id: string, comparison_id: string) => {
  return post<BaseResponse<WorkflowModelComparison>>(
    `/workflows/${workflow_id}/model-comparisons/${comparison_id}/pin`,
  )
}

export const applyWorkflowModelComparisonDefault = (
  workflow_id: string,
  comparison_id: string,
  runtime_config_id: string,
) => {
  return post<BaseResponse<any>>(
    `/workflows/${workflow_id}/model-comparisons/${comparison_id}/default-model`,
    { body: { runtime_config_id, confirm: true } },
  )
}

export const getMultiAgentTemplates = () => {
  return get<BaseResponse<MultiAgentTemplate[]>>('/agentos/multi-agent/templates')
}

export const getMultiAgentOrchestrations = (
  params: GetWorkflowsWithPageRequest = { current_page: 1, page_size: 20 },
) => {
  return get<BasePaginatorResponse<MultiAgentOrchestration>>(
    '/agentos/multi-agent/orchestrations',
    {
      params,
    },
  )
}

export const getMultiAgentOrchestration = (orchestration_id: string) => {
  return get<BaseResponse<MultiAgentOrchestration>>(
    `/agentos/multi-agent/orchestrations/${orchestration_id}`,
  )
}

export const getMultiAgentGraphVersions = (
  orchestration_id: string,
  params: BasePaginatorRequest = { current_page: 1, page_size: 20 },
) => {
  return get<BasePaginatorResponse<MultiAgentGraphVersion>>(
    `/agentos/multi-agent/orchestrations/${orchestration_id}/versions`,
    { params },
  )
}

export const getMultiAgentGraphVersion = (
  orchestration_id: string,
  version_id: string,
) => {
  return get<BaseResponse<MultiAgentGraphVersion>>(
    `/agentos/multi-agent/orchestrations/${orchestration_id}/versions/${version_id}`,
  )
}

export const rollbackMultiAgentGraphVersion = (
  orchestration_id: string,
  version_id: string,
  commit_message: string = '',
) => {
  return post<BaseResponse<MultiAgentGraphVersion>>(
    `/agentos/multi-agent/orchestrations/${orchestration_id}/versions/${version_id}/rollback`,
    { body: { commit_message } },
  )
}

export const deleteMultiAgentOrchestration = (orchestration_id: string) => {
  return post<BaseResponse<any>>(`/agentos/multi-agent/orchestrations/${orchestration_id}/delete`)
}

export const updateMultiAgentOrchestrationDraftGraph = (
  orchestration_id: string,
  graph: Record<string, any>,
  confirm_binding_replacement: boolean = false,
) => {
  return post<BaseResponse<{
    id: string
    graph_version_id?: string
    version_number?: number
    diff: Record<string, any>
    change_summary: string[]
    binding_changes: Record<string, any>[]
  }>>(
    `/agentos/multi-agent/orchestrations/${orchestration_id}/draft-graph`,
    { body: { graph, confirm_binding_replacement } },
  )
}

export const previewMultiAgentOrchestrationDraftGraph = (
  orchestration_id: string,
  graph: Record<string, any>,
) => {
  return post<BaseResponse<MultiAgentDraftGraphPreview>>(
    `/agentos/multi-agent/orchestrations/${orchestration_id}/draft-graph/preview`,
    { body: { graph } },
  )
}

export const runMultiAgentOrchestration = (
  orchestration_id: string,
  req: RunMultiAgentOrchestrationRequest,
) => {
  return post<BaseResponse<MultiAgentRunTrace>>(
    `/agentos/multi-agent/orchestrations/${orchestration_id}/run`,
    { body: req },
  )
}

export const streamMultiAgentOrchestration = (
  orchestration_id: string,
  req: RunMultiAgentOrchestrationRequest,
  onData: (event: MultiAgentStreamEvent) => void,
) => {
  return ssePost(
    `/agentos/multi-agent/orchestrations/${orchestration_id}/run/stream`,
    { body: req },
    ({ data }) => onData(data as MultiAgentStreamEvent),
  )
}

export const createMultiAgentOrchestrationFromTemplate = (
  mode: string,
  req: { name?: string } = {},
) => {
  return post<BaseResponse<{ id: string }>>(
    `/agentos/multi-agent/templates/${mode}/create-orchestration`,
    { body: req },
  )
}

export const getMultiAgentRunTrace = (workflow_id: string) => {
  return get<BaseResponse<MultiAgentRunTrace>>(
    `/agentos/multi-agent/orchestrations/${workflow_id}/trace`,
  )
}
