import type { BaseResponse } from '@/models/base'

export type UserConfigurationField = {
  key: string
  display_name: string
  description: string
  value_type: string
  input_type: string
  required: boolean
  sensitive: boolean
  visibility: 'user' | 'hidden'
  editable_scope: 'account' | 'system'
  default_value: Record<string, unknown>
  validation: Record<string, unknown>
  placeholder: string
}

export type UserConfigurationTemplate = {
  id: string
  namespace: string
  version: number
  display_name: string
  description: string
  documentation_url: string
  owner_type: string
  owner_key: string
  fields: UserConfigurationField[]
}

export type GetUserConfigurationTemplatesResponse = BaseResponse<UserConfigurationTemplate[]>

export type UserConfigurationProfile = {
  id: string
  namespace: string
  template_id: string
  template_version: number
  display_name: string
  enabled: boolean
  values: Record<string, unknown>
}

export type UserConfigurationProfileRequest = {
  namespace?: string
  display_name: string
  enabled?: boolean
  values: Record<string, unknown>
}

export type GetUserConfigurationProfilesResponse = BaseResponse<UserConfigurationProfile[]>
export type UserConfigurationProfileResponse = BaseResponse<UserConfigurationProfile>
