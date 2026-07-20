import type { BasePaginatorResponse, BaseResponse } from '@/models/base'

export type ProtocolTool = {
  id: string
  tool_key: string
  name: string
  description: string
  source_type: 'api' | 'mcp' | 'cli' | string
  status: string
  enabled: boolean
  inputs?: Array<Record<string, any>>
  input_schema?: Record<string, any>
  parameters?: Array<Record<string, any>>
  metadata?: Record<string, any>
}

export type ToolProvider = {
  id: string
  source_type: 'api' | 'mcp' | 'cli' | string
  name: string
  description: string
  status: string
  url?: string
  headers?: any
  config?: Record<string, any>
  openapi_schema?: string
  mcp_schema?: string
  tools: ProtocolTool[]
  updated_at: number
  created_at: number
}

export type GetToolProvidersResponse = BasePaginatorResponse<ToolProvider>
export type GetToolProviderResponse = BaseResponse<ToolProvider>

export type CreateToolProviderRequest = {
  source_type: 'api' | 'mcp' | 'cli'
  name?: string
  description?: string
  openapi_schema?: string
  mcp_schema?: string
  cli_manifest?: Record<string, any> | string
  headers?: any
}
