import { get, post } from '@/utils/request'
import type { GetBuiltinChatServiceCategoriesResponse, GetBuiltinChatServicesResponse } from '@/models/builtin-chat-service'
import type { BaseResponse } from '@/models/base'

// 获取内置对话式服务分类列表
export const getBuiltinChatServiceCategories = () => {
  return get<GetBuiltinChatServiceCategoriesResponse>(`/builtin-chat-services/categories`)
}

// 获取内置对话式服务列表信息
export const getBuiltinChatServices = () => {
  return get<GetBuiltinChatServicesResponse>(`/builtin-chat-services`)
}

// 将指定 Agent 模板添加到工作区
export const addBuiltinChatServiceToSpace = (builtin_chat_service_id: string) => {
  return post<BaseResponse<{ id: string }>>(`/builtin-chat-services/add-builtin-chat-service-to-space`, {
    body: { builtin_chat_service_id },
  })
}
