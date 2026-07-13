import type { BaseResponse } from '@/models/base'

// 获取内置对话式服务分类响应结构体
export type GetBuiltinChatServiceCategoriesResponse = BaseResponse<
  {
    category: string
    name: string
  }[]
>

// 获取内置对话式服务列表响应结构体
export type GetBuiltinChatServicesResponse = BaseResponse<
  {
    id: string
    category: string
    name: string
    icon: string
    description: string
    model_config: {
      provider: string
      model: string
    }
    created_at: number
  }[]
>
