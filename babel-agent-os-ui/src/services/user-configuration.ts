import { get } from '@/utils/request'
import type { GetUserConfigurationTemplatesResponse } from '@/models/user-configuration'

/**
 * The server intentionally omits hidden/system-only fields from this endpoint.
 * This page must never infer or render those values on the client.
 */
export const getUserConfigurationTemplates = () => {
  return get<GetUserConfigurationTemplatesResponse>('/configurations/templates')
}
