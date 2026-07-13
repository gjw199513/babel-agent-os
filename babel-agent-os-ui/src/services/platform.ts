import { get, post } from '@/utils/request'
import type {
  GetPublishChannelResponse,
  GetPublishChannelsResponse,
  GetWechatConfigResponse,
  TestPublishChannelResponse,
  UpdatePublishChannelRequest,
  UpdateWechatConfigRequest,
} from '@/models/platform'
import type { BaseResponse } from '@/models/base'

// 获取指定 Agent 的微信公众号发布配置信息
export const getWechatConfig = (chat_service_id: string) => {
  return get<GetWechatConfigResponse>(`/platform/${chat_service_id}/wechat-config`)
}

// 更新指定 Agent 的微信公众号发布配置
export const updateWechatConfig = (chat_service_id: string, req: UpdateWechatConfigRequest) => {
  return post<BaseResponse<any>>(`/platform/${chat_service_id}/wechat-config`, { body: req })
}

export const getPublishChannels = (chat_service_id: string) => {
  return get<GetPublishChannelsResponse>(`/platform/${chat_service_id}/channels`)
}

export const getPublishChannelConfig = (chat_service_id: string, channel_key: string) => {
  return get<GetPublishChannelResponse>(`/platform/${chat_service_id}/channels/${channel_key}/config`)
}

export const updatePublishChannelConfig = (
  chat_service_id: string,
  channel_key: string,
  req: UpdatePublishChannelRequest,
) => {
  return post<GetPublishChannelResponse>(`/platform/${chat_service_id}/channels/${channel_key}/config`, {
    body: req,
  })
}

export const enablePublishChannel = (chat_service_id: string, channel_key: string) => {
  return post<GetPublishChannelResponse>(`/platform/${chat_service_id}/channels/${channel_key}/enable`)
}

export const disablePublishChannel = (chat_service_id: string, channel_key: string) => {
  return post<GetPublishChannelResponse>(`/platform/${chat_service_id}/channels/${channel_key}/disable`)
}

export const testPublishChannel = (chat_service_id: string, channel_key: string) => {
  return post<TestPublishChannelResponse>(`/platform/${chat_service_id}/channels/${channel_key}/test`)
}
