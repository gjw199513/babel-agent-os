import {
  type BasePaginatorRequest,
  type BasePaginatorResponse,
  type BaseResponse,
} from '@/models/base'

// 获取工作流分页列表请求
export type GetWorkflowsWithPageRequest = BasePaginatorRequest & {
  search_word?: string
  status?: string
}

// 获取工作流分页列表响应
export type GetWorkflowsWithPageResponse = BasePaginatorResponse<{
  id: string
  name: string
  tool_call_name: string
  icon: string
  description: string
  status: string
  is_debug_passed: boolean
  node_count: number
  published_at: number
  updated_at: number
  created_at: number
}>

// 新增工作流请求
export type CreateWorkflowRequest = {
  name: string
  tool_call_name: string
  icon: string
  description: string
}

// 修改工作流基础信息请求
export type UpdateWorkflowRequest = {
  name: string
  tool_call_name: string
  icon: string
  description: string
}

// 获取工作流基础信息响应
export type GetWorkflowResponse = BaseResponse<{
  id: string
  name: string
  tool_call_name: string
  icon: string
  description: string
  status: string
  is_debug_passed: boolean
  node_count: number
  published_at: number
  updated_at: number
  created_at: number
}>

// 获取指定工作流图草稿配置
export type GetDraftGraphResponse = BaseResponse<{
  nodes: Record<string, any>[]
  edges: Record<string, any>[]
}>

// 更新指定工作流图草稿配置
export type UpdateDraftGraphRequest = {
  nodes: Record<string, any>[]
  edges: Record<string, any>[]
}

export type WorkflowNodeDebugRecord = {
  id: string
  workflow_id: string
  workflow_result_id?: string | null
  node_id: string
  node_type: string
  node_title: string
  inputs: Record<string, any>
  outputs: Record<string, any>
  status: string
  error: string
  latency: number
  run_scope: string
  run_inputs: Record<string, any>
  is_pinned: boolean
  updated_at: number
  created_at: number
}

export type WorkflowRunTraceUsage = {
  id: string
  event_id?: string | null
  node_id: string
  provider: string
  model: string
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  total_price: number
  usage_metadata: Record<string, any>
}

export type WorkflowRunTraceNode = {
  id: string
  trace_id: string
  workflow_result_id?: string | null
  debug_record_id?: string | null
  position: number
  event_type: string
  node_id: string
  node_type: string
  node_title: string
  status: string
  latency: number
  summary: string
  usages: WorkflowRunTraceUsage[]
  payload?: Record<string, any>
  created_at: number
}

export type WorkflowRunTrace = {
  id: string
  workflow_id: string
  workflow_result_id?: string | null
  chat_service_id?: string | null
  graph_version_id?: string | null
  run_scope: string
  collector: string
  source: string
  status: string
  inputs: Record<string, any>
  outputs: Record<string, any>
  summary: string
  error: string
  node_count: number
  failed_node_count: number
  total_latency: number
  slowest_node: Record<string, any>
  metadata: Record<string, any>
  started_at: number
  finished_at: number
  updated_at: number
  created_at: number
}

export type WorkflowRunTraceUsageSummary = {
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  total_price: number
}

export type WorkflowRunTraceDetail = WorkflowRunTrace & {
  nodes: WorkflowRunTraceNode[]
  usage_summary: WorkflowRunTraceUsageSummary
}

export type WorkflowModelComparisonResult = {
  runtime_config_id: string
  display_name: string
  model_name: string
  provider_style: string
  parameters: Record<string, any>
  prompt: string
  output: string
  status: string
  error: string
  latency: number
  usage: Record<string, any>
}

export type WorkflowModelComparison = {
  id: string
  workflow_id: string
  chat_service_id?: string | null
  graph_version_id?: string | null
  node_id: string
  node_title: string
  prompt: string
  prompt_reference: Record<string, any>
  input_context: Record<string, any>
  model_configs: Record<string, any>[]
  results: WorkflowModelComparisonResult[]
  condition_hash: string
  status: string
  condition_changed: boolean
  change_warning: string
  is_pinned: boolean
  updated_at: number
  created_at: number
}

export type RunWorkflowModelComparisonRequest = {
  input_context: Record<string, any>
  runtime_config_ids: string[]
  parameters?: Record<string, any>
  baseline_comparison_id?: string
  chat_service_id?: string
}

export type MultiAgentTemplate = {
  mode: string
  name: string
  description: string
  agent_count: number
}

export type MultiAgentOrchestration = {
  id: string
  name: string
  mode: string
  icon: string
  description: string
  status: string
  agent_count: number
  graph?: {
    input_config?: MultiAgentInputConfig
    nodes?: Record<string, any>[]
    edges?: Record<string, any>[]
  }
  draft_graph?: {
    input_config?: MultiAgentInputConfig
    nodes?: Record<string, any>[]
    edges?: Record<string, any>[]
  }
  published_at: number
  updated_at: number
  created_at: number
}

export type MultiAgentInputConfig = {
  title: string
  description: string
  placeholder: string
  instruction: string
  task_required: boolean
  document_enabled: boolean
  document_required: boolean
  intent_enabled: boolean
  intent_description: string
  intent_rejection_message: string
}

export type MultiAgentRunAttachment = {
  file_key: string
}

export type MultiAgentRunTraceAgent = {
  agent_id: string
  title: string
  status: string
  calls: number
  latency: number
  cost: number
  tool_calls: number
  error: string
  final_output: Record<string, any>
}

export type MultiAgentRunTrace = {
  workflow_id: string
  workflow_result_id?: string
  mode: string
  graph_version_id?: string | null
  graph_version_number?: number | null
  executed_at?: number | null
  status: string
  termination_reason?: string
  latency?: number
  run_inputs?: {
    task?: string
    attachments?: {
      id?: string
      file_key: string
      name: string
      extension?: string
      mime_type?: string
      text?: string
    }[]
    input_config?: MultiAgentInputConfig
  }
  data_flow: Record<string, any>[]
  agents: MultiAgentRunTraceAgent[]
  events?: Record<string, any>[]
  final_result: Record<string, any>
}

export type RunMultiAgentOrchestrationRequest = {
  task?: string
  attachments?: MultiAgentRunAttachment[]
}

export type MultiAgentStreamEvent = {
  event: 'run_started' | 'intent_check_started' | 'intent_checked' | 'node_started' | 'agent_progress' | 'node_completed' | 'run_completed' | 'run_failed'
  collector: string
  source: string
  workflow_result_id?: string
  mode?: string
  graph_version_id?: string | null
  graph_version_number?: number | null
  node_id?: string
  node_title?: string
  node_type?: string
  status: string
  stage?: string
  raw_event?: string
  latency?: number
  summary?: string
  error?: string
  output?: Record<string, any>
  trace?: MultiAgentRunTrace
  timestamp: number
}

export type MultiAgentBindingChange = {
  agent_key: string
  agent_title: string
  previous_chat_service_id: string
  previous_chat_service_name: string
  next_chat_service_id: string
  next_chat_service_name: string
}

export type MultiAgentDraftGraphPreview = {
  proposed_graph: Record<string, any>
  diff: Record<string, any>
  change_summary: string[]
  binding_changes: MultiAgentBindingChange[]
  requires_confirmation: boolean
}

export type MultiAgentGraphVersion = {
  id: string
  workflow_id: string
  version_number: number
  source: string
  commit_message: string
  change_summary: string[]
  diff: Record<string, any>
  graph?: Record<string, any>
  tags: string[]
  related_context: Record<string, any>
  created_by: string
  created_at: number
}
