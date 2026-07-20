import {
  type BasePaginatorRequest,
  type BasePaginatorResponse,
  type BaseResponse,
} from '@/models/base' // 获取对话式服务信息响应结构
import type { PromptReference } from '@/models/prompt'

// 获取对话式服务信息响应结构
export type GetChatServiceResponse = BaseResponse<{
  id: string
  debug_conversation_id: string
  name: string
  icon: string
  description: string
  status: string
  is_agent_orchestration_locked: boolean
  agent_orchestration_reference_count: number
  agent_orchestration_references: {
    orchestration_id: string
    orchestration_name: string
    mode: string
    agent_key: string
    agent_title: string
    graph_version_id: string
    chat_service_config_id: string
    config_fingerprint: string
  }[]
  draft_updated_at: number
  updated_at: number
  created_at: number
}>

// 新增对话式服务请求结构
export type CreateChatServiceRequest = { name: string; icon: string; description: string }

// 更新对话式服务请求结构
export type UpdateChatServiceRequest = { name: string; icon: string; description: string }

// 获取对话式服务分页列表数据请求
export type GetChatServicesWithPageRequest = BasePaginatorRequest & {
  search_word: string
  status?: 'draft' | 'published'
}

// 获取对话式服务分页列表数据响应
export type GetChatServicesWithPageResponse = BasePaginatorResponse<{
  id: string
  name: string
  icon: string
  description: string
  preset_prompt: string
  model_config: {
    provider?: string
    model?: string
    runtime_config_id?: string
    display_name?: string
    provider_style?: string
  }
  status: string
  updated_at: number
  created_at: number
}>

// 获取特定对话式服务的草稿配置响应结构
export type GetDraftChatServiceConfigResponse = BaseResponse<{
  id: string
  model_config: {
    provider?: string
    model?: string
    runtime_config_id?: string
    account_id?: string
    display_name?: string
    provider_style?: string
    parameters: Record<string, any>
  }
  dialog_round: number
  preset_prompt: string
  agents_markdown?: string
  prompt_reference: PromptReference
  tools: {
    type: string
    provider: {
      id: string
      name: string
      label: string
      icon: string
      description: string
      source_type?: 'api' | 'mcp' | 'cli'
    }
    tool: {
      id: string
      name: string
      label: string
      description: string
      params: Record<string, any>
    }
  }[]
  workflows: { id: string; name: string; tool_call_name?: string; icon: string; description: string }[]
  datasets: { id: string; name: string; icon: string; description: string }[]
  retrieval_config: { retrieval_strategy: string; k: number; score: number }
  long_term_memory: { enable: boolean }
  opening_statement: string
  opening_questions: string[]
  speech_to_text: { enable: boolean }
  text_to_speech: { enable: boolean; voice: string; auto_play: boolean }
  suggested_after_answer: { enable: boolean }
  review_config: {
    enable: boolean
    keywords: string[]
    inputs_config: { enable: boolean; preset_response: string }
    outputs_config: { enable: boolean }
  }
  skill_reference_mode: 'auto' | 'explicit'
  skill_references: string[]
  updated_at: number
  created_at: number
}>

// 更新特定对话式服务的草稿配置请求结构
export type UpdateDraftChatServiceConfigRequest = {
  model_config?: {
    provider?: string
    model?: string
    runtime_config_id?: string
    parameters: Record<string, any>
  }
  dialog_round?: number
  preset_prompt?: string
  prompt_reference?: PromptReference
  tools?: { type: string; provider_id: string; tool_id: string; params: Record<string, any> }[]
  workflows?: string[]
  datasets?: string[]
  retrieval_config?: { retrieval_strategy: string; k: number; score: number }
  long_term_memory?: { enable: boolean }
  opening_statement?: string
  opening_questions?: string[]
  speech_to_text?: { enable: boolean }
  text_to_speech?: { enable: boolean; voice: string; auto_play: boolean }
  suggested_after_answer?: { enable: boolean }
  review_config?: {
    enable: boolean
    keywords: string[]
    inputs_config: { enable: boolean; preset_response: string }
    outputs_config: { enable: boolean }
  }
  skill_reference_mode?: 'auto' | 'explicit'
  skill_references?: string[]
}

// 获取对话式服务的调试会话消息列表响应结构
export type GetDebugConversationMessagesWithPageResponse = BasePaginatorResponse<{
  id: string
  conversation_id: string
  query: string
  image_urls: string[]
  answer: string
  total_token_count: number
  latency: number
  agent_thoughts: {
    id: string
    position: number
    event: string
    thought: string
    observation: string
    tool: string
    tool_input: Record<string, any>
    skill_usage?: {
      status: 'used' | 'error' | 'empty'
      skill_id?: string
      path?: string
    }
    latency: number
    created_at: number
  }[]
  created_at: number
}>

// 获取对话式服务的发布历史配置列表分页响应结构
export type GetPublishHistoriesWithPageResponse = BasePaginatorResponse<{
  id: string
  version: number
  model_config: {
    provider?: string
    model?: string
    runtime_config_id?: string
    account_id?: string
    display_name?: string
    provider_style?: string
    parameters?: Record<string, any>
  }
  dialog_round: number
  preset_prompt: string
  prompt_reference: PromptReference
  tools: ({
    type?: string
    provider?: { id?: string; name?: string; label?: string; icon?: string; description?: string }
    tool?: {
      id?: string
      name?: string
      label?: string
      description?: string
      params?: Record<string, any>
    }
  } | string)[]
  workflows: ({ id?: string; name?: string; icon?: string; description?: string } | string)[]
  datasets: ({ id?: string; name?: string; icon?: string; description?: string } | string)[]
  retrieval_config: { retrieval_strategy?: string; k?: number; score?: number }
  long_term_memory: { enable?: boolean }
  opening_statement: string
  opening_questions: string[]
  speech_to_text: { enable?: boolean }
  text_to_speech: { enable?: boolean; voice?: string; auto_play?: boolean }
  suggested_after_answer: { enable?: boolean }
  review_config: {
    enable?: boolean
    keywords?: string[]
    inputs_config?: { enable?: boolean; preset_response?: string }
    outputs_config?: { enable?: boolean }
  }
  resource_details?: {
    datasets?: {
      id: string
      name: string
      description?: string
      icon?: string
      status?: string
      route_name?: string
      route_params?: Record<string, string>
      route_query?: Record<string, string>
    }[]
    tools?: {
      id: string
      name: string
      description?: string
      type?: string
      provider_id?: string
      provider_name?: string
      tool_id?: string
      params?: Record<string, any>
      status?: string
      route_name?: string
      route_params?: Record<string, string>
      route_query?: Record<string, string>
    }[]
    workflows?: {
      id: string
      name: string
      description?: string
      icon?: string
      status?: string
      route_name?: string
      route_params?: Record<string, string>
      route_query?: Record<string, string>
    }[]
  }
  updated_at: number
  created_at: number
}>

// 获取对话式服务的调试会话消息列表请求结构
export type GetDebugConversationMessagesWithPageRequest = BasePaginatorRequest & {
  created_at?: number
}

// 获取对话式服务发布配置响应结构
export type GetPublishedConfigResponse = BaseResponse<{
  web_chat_service: {
    token: string
    status: string
  }
}>

// 重新生成WebChatService凭证标识响应结构
export type RegenerateWebChatServiceTokenResponse = BaseResponse<{
  token: string
}>
