import type { StructuredService, StructuredServiceListResp, StructuredServiceExecution, StructuredServiceExecutionListResp, StructuredServiceDetailResp } from '@/models/structured-service'
import { get, post } from '@/utils/request'
import type { BaseResponse } from '@/models/base'

// 获取结构化服务列表
export const getStructuredServices = (params: { page?: number; size?: number; search_word?: string } = {}) => {
  return get<StructuredServiceListResp>('/structured-services', { params })
}

// 创建结构化服务
export const createStructuredService = (payload: Partial<StructuredService>) => {
  return post<BaseResponse<StructuredService>>('/structured-services', { body: payload })
}

// 获取结构化服务详情
export const getStructuredService = (id: string) => {
  return get<StructuredServiceDetailResp>(`/structured-services/${id}`)
}

// 更新结构化服务
export const updateStructuredService = (id: string, payload: Partial<StructuredService>) => {
  return post<BaseResponse<StructuredService>>(`/structured-services/${id}`, { body: payload })
}

// 删除结构化服务
export const deleteStructuredService = (id: string) => {
  return post<BaseResponse<{ success: boolean; id: string }>>(`/structured-services/${id}/delete`)
}

// 更新草稿配置
export const updateDraftConfig = (id: string, draftConfig: any) => {
  return post<BaseResponse<StructuredService>>(`/structured-services/${id}/draft-config`, { body: { draft_config: draftConfig } })
}

// 发布结构化服务
export const publishStructuredService = (id: string) => {
  return post<BaseResponse<StructuredService>>(`/structured-services/${id}/publish`)
}

// 取消发布结构化服务
export const cancelPublishStructuredService = (id: string) => {
  return post<BaseResponse<StructuredService>>(`/structured-services/${id}/cancel-publish`)
}

// 执行结构化服务
export const executeStructuredService = (id: string, formData: any) => {
  return post<BaseResponse<StructuredServiceExecution>>(`/structured-services/${id}/execute`, { body: { input_data: formData } })
}

// 获取执行记录列表
export const getExecutions = (structuredServiceId: string, params: { page?: number; size?: number } = {}) => {
  return get<StructuredServiceExecutionListResp>(`/structured-services/${structuredServiceId}/executions`, { params })
}

// 获取执行记录详情
export const getExecution = (structuredServiceId: string, executionId: string) => {
  return get<BaseResponse<StructuredServiceExecution>>(`/structured-services/${structuredServiceId}/executions/${executionId}`)
}

// 获取统计数据
export const getStatistics = (structuredServiceId: string) => {
  return get<BaseResponse<{ total_executions: number; success_rate: number; avg_execution_time: number }>>(`/structured-services/${structuredServiceId}/statistics`)
}
