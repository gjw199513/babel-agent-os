import { get, post } from '@/utils/request'
import type { BaseResponse } from '@/models/base'

export type CliPolicy = {
  version: number
  chat_service_id: string
  mode: 'workspace_only' | 'selected_roots' | 'global'
  selected_roots: string[]
  grants: Array<Record<string, any>>
}

export const getCliPolicy = (chatServiceId: string) =>
  get<BaseResponse<CliPolicy>>(`/chat-services/${chatServiceId}/cli-policy`)

export const updateCliPolicy = (
  chatServiceId: string,
  body: Partial<CliPolicy> & { reset?: boolean },
) => post<BaseResponse<CliPolicy>>(`/chat-services/${chatServiceId}/cli-policy`, { body })

export const chooseCliPolicyFolders = (chatServiceId: string) =>
  post<BaseResponse<{ selected_roots: string[] }>>(
    `/chat-services/${chatServiceId}/cli-policy/select-folders`,
  )
