import { get, post } from '@/utils/request'
import type {
  GetUserConfigurationProfilesResponse,
  GetUserConfigurationTemplatesResponse,
  UserConfigurationProfileRequest,
  UserConfigurationProfileResponse,
} from '@/models/user-configuration'

/**
 * The server intentionally omits hidden/system-only fields from this endpoint.
 * This page must never infer or render those values on the client.
 */
export const getUserConfigurationTemplates = () => {
  return get<GetUserConfigurationTemplatesResponse>('/configurations/templates')
}

export const getUserConfigurationProfiles = (namespace = '') => {
  return get<GetUserConfigurationProfilesResponse>('/configurations/profiles', {
    params: namespace ? { namespace } : {},
  })
}

export const createUserConfigurationProfile = (data: UserConfigurationProfileRequest & { namespace: string }) => {
  return post<UserConfigurationProfileResponse>('/configurations/profiles', { body: data })
}

export const updateUserConfigurationProfile = (profileId: string, data: UserConfigurationProfileRequest) => {
  return post<UserConfigurationProfileResponse>(`/configurations/profiles/${profileId}`, { body: data })
}

export const deleteUserConfigurationProfile = (profileId: string) => {
  return post(`/configurations/profiles/${profileId}/delete`)
}
