import { type BaseResponse } from '@/models/base'

export type BootstrapStatus = {
  profile: 'local' | 'enterprise'
  local: boolean
  registration_available: boolean
  registration_locked: boolean
  registered_account: {
    id?: string
    name?: string
    email?: string
  }
}

export type GetBootstrapStatusResponse = BaseResponse<BootstrapStatus>

export type UserRuntimeConfig = {
  id: string
  config_type: string
  display_name: string
  url: string
  api_key: string
  api_key_masked: boolean
  model_name: string
  extra: Record<string, any>
  updated_at: number
  created_at: number
}

export type UserRuntimeConfigRequest = {
  config_type: string
  display_name: string
  url?: string
  api_key?: string
  model_name?: string
  extra?: Record<string, any>
}

export type GetUserRuntimeConfigsResponse = BaseResponse<UserRuntimeConfig[]>
export type UserRuntimeConfigResponse = BaseResponse<UserRuntimeConfig>
