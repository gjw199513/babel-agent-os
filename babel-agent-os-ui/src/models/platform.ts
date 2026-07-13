import type { BaseResponse } from '@/models/base'

export type ChannelField = {
  key: string
  label: string
  placeholder: string
  type: 'text' | 'password' | 'switch'
  required: boolean
  sensitive: boolean
  help_text: string
}

export type PublishChannel = {
  channel_key: string
  name: string
  description: string
  setup_mode: string
  docs_url: string
  fields: ChannelField[]
  capabilities: string[]
  color: string
  callback_required: boolean
  callback_url: string
  ip?: string
  status: 'unconfigured' | 'configured' | 'enabled' | 'disabled' | 'error'
  enabled: boolean
  last_error: string
  updated_at: number
  created_at: number
  config?: Record<string, any>
}

export type GetPublishChannelsResponse = BaseResponse<PublishChannel[]>

export type GetPublishChannelResponse = BaseResponse<PublishChannel>

export type UpdatePublishChannelRequest = {
  enabled?: boolean
  config: Record<string, any>
}

export type TestPublishChannelResponse = BaseResponse<{
  status: 'success' | 'warning' | 'error'
  message: string
}>

// 获取微信配置响应结构
export type GetWechatConfigResponse = BaseResponse<{
  chat_service_id: string
  ip: string
  url: string
  wechat_app_id: string
  wechat_app_secret: string
  wechat_app_token: string
  status: string
  updated_at: number
  created_at: number
}>

// 更新微信配置请求结构
export type UpdateWechatConfigRequest = {
  wechat_app_id?: string
  wechat_app_secret?: string
  wechat_token?: string
}
