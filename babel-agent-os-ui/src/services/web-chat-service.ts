import { get, post, ssePost } from '@/utils/request'
import type {
  GetWebChatServiceConversationsResponse,
  GetWebChatServiceResponse,
  WebChatServiceChatRequest,
} from '@/models/web-chat-service'
import type { BaseResponse } from '@/models/base'

// 根据标识获取指定 WebChatService 基础信息
export const getWebChatService = (token: string) => {
  return get<GetWebChatServiceResponse>(`/web-chat-services/${token}`)
}

// 与指定 WebChatService 进行对话
export const webChatServiceChat = (
  token: string,
  req: WebChatServiceChatRequest,
  onData: (event_response: Record<string, any>) => void,
) => {
  return ssePost(`/web-chat-services/${token}/chat`, { body: req }, onData)
}

// 停止与指定 WebChatService 进行对话
export const stopWebChatServiceChat = (token: string, task_id: string) => {
  return post<BaseResponse<any>>(`/web-chat-services/${token}/chat/${task_id}/stop`)
}

// 获取指定对话式服务的会话列表
export const getWebChatServiceConversations = (token: string, is_pinned: boolean = false) => {
  return get<GetWebChatServiceConversationsResponse>(`/web-chat-services/${token}/conversations`, {
    params: { is_pinned },
  })
}
