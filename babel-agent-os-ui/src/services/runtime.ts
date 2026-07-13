import { get, post } from '@/utils/request'
import {
  type GetBootstrapStatusResponse,
  type GetUserRuntimeConfigsResponse,
  type UserRuntimeConfigRequest,
  type UserRuntimeConfigResponse,
} from '@/models/runtime'
import { type BaseResponse } from '@/models/base'

export const getBootstrapStatus = () => {
  return get<GetBootstrapStatusResponse>('/runtime/bootstrap-status')
}

export const getUserRuntimeConfigs = (config_type = '') => {
  return get<GetUserRuntimeConfigsResponse>('/runtime/configs', {
    params: config_type ? { config_type } : {},
  })
}

export const createUserRuntimeConfig = (req: UserRuntimeConfigRequest) => {
  return post<UserRuntimeConfigResponse>('/runtime/configs', { body: req })
}

export const updateUserRuntimeConfig = (config_id: string, req: UserRuntimeConfigRequest) => {
  return post<UserRuntimeConfigResponse>(`/runtime/configs/${config_id}`, { body: req })
}

export const deleteUserRuntimeConfig = (config_id: string) => {
  return post<BaseResponse<any>>(`/runtime/configs/${config_id}/delete`)
}
