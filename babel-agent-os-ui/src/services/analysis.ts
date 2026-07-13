import { get } from '@/utils/request'
import type { GetChatServiceAnalysisResponse } from '@/models/analysis'

// 获取对话式服务统计分析服务
export const getChatServiceAnalysis = (chat_service_id: string) => {
  return get<GetChatServiceAnalysisResponse>(`/analysis/${chat_service_id}`)
}
