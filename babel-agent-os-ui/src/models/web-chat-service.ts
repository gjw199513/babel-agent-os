import type { BaseResponse } from '@/models/base'

// 获取WebChatService基础信息响应结构
export type GetWebChatServiceResponse = BaseResponse<{
  id: string
  icon: string
  name: string
  description: string
  chat_service_config: {
    opening_statement: string
    opening_questions: string[]
    suggested_after_answer: {
      enable: boolean
    }
    features: string[]
  }
}>

// 获取WebChatService会话消息列表响应结构
export type GetWebChatServiceConversationsResponse = BaseResponse<
  {
    id: string
    name: string
    summary: string
    created_at: number
  }[]
>

// 与WebChatService对话请求结构
export type WebChatServiceChatRequest = {
  conversation_id?: string
  query: string
  image_urls?: string[]
}
