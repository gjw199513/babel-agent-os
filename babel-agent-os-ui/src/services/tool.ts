import { get, post } from '@/utils/request'
import type {
  CreateToolProviderRequest,
  GetToolProviderResponse,
  GetToolProvidersResponse,
} from '@/models/tool'
import type { BaseResponse } from '@/models/base'

export const getToolProvidersWithPage = (
  current_page = 1,
  page_size = 20,
  search_word = '',
  source_type = '',
) => get<GetToolProvidersResponse>('/tools', {
  params: { current_page, page_size, search_word, source_type },
})

export const getToolProvider = (providerId: string) =>
  get<GetToolProviderResponse>(`/tools/${providerId}`)

export const validateToolSchema = (source_type: string, schema: string) =>
  post<BaseResponse<any>>('/tools/validate', {
    body: source_type === 'api'
      ? { source_type, openapi_schema: schema }
      : source_type === 'cli'
        ? { source_type, cli_manifest: schema }
        : { source_type, mcp_schema: schema },
  })

export const discoverCliTools = () =>
  get<BaseResponse<{ items: Array<{ name: string; path: string; version: string }> }>>('/cli-tools/discover')

export const createToolProvider = (request: CreateToolProviderRequest) =>
  post<BaseResponse<any>>('/tools', { body: request })

export const updateToolProvider = (providerId: string, request: CreateToolProviderRequest) =>
  post<BaseResponse<any>>(`/tools/${providerId}`, { body: request })

export const deleteToolProvider = (providerId: string) =>
  post<BaseResponse<any>>(`/tools/${providerId}/delete`)
