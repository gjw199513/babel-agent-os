import type { BasePaginatorRequest, BasePaginatorResponse, BaseResponse } from '@/models/base'

export type SpecToGraphRequest = {
  source_text: string
  supplement_text?: string
  input_type?: 'text' | 'skill_text' | 'sop' | 'markdown'
  conversation?: SpecToGraphConversationTurn[]
  model_config?: Record<string, any>
  preflight_mode?: 'model'
  preflight_snapshot?: SpecToGraphPreflight
}

export type SpecToGraphConversationTurn = {
  round?: number
  stage?: string
  field: string
  label?: string
  question?: string
  answer: string
  status?: string
}

export type SpecToGraphConversationMemory = {
  type: string
  turn_count: number
  answered_count: number
  open_question_count: number
  confirmed_fields: string[]
  summary: string
  turns: SpecToGraphConversationTurn[]
  open_questions: SpecToGraphConversationTurn[]
}

export type SpecToGraphRecognized = {
  goal: string
  input_source: string
  expected_output: string
  key_steps: string[]
}

export type SpecToGraphPreflightQuestion = {
  field: string
  label: string
  question: string
  options?: Array<{
    label: string
    description: string
  }>
  stage?: string
}

export type SpecToGraphPreflight = {
  request_fingerprint?: string
  can_generate: boolean
  core_complete: boolean
  details_complete: boolean
  can_generate_graph: boolean
  missing_summary: string
  hard_gates: string[]
  missing_fields: string[]
  hard_missing_fields?: string[]
  execution_missing_fields?: string[]
  recognized: SpecToGraphRecognized
  requirement_runtime?: {
    mode?: 'model' | 'deterministic_fallback'
    subagent?: string
    runtime?: string
    runtime_config_id?: string
    display_name?: string
    model?: string
    duration_ms?: number
  }
  capability_plan?: {
    runtime?: string
    upgrade_path?: string
    required_capabilities?: Array<Record<string, any>>
    available_tools?: Array<Record<string, any>>
    missing_capabilities?: Array<Record<string, any>>
    execution_detail_fields?: string[]
    can_compile_executable_graph?: boolean
  }
  compiler_plan?: Record<string, any>
  questions: SpecToGraphPreflightQuestion[]
  conversation?: SpecToGraphConversationTurn[]
  memory?: SpecToGraphConversationMemory
  conversation_turn?: {
    stage: string
    round: number
    missing_fields: string[]
    questions: SpecToGraphPreflightQuestion[]
    memory_summary?: string
  }
  message: string
}

export type SpecToGraphNodeSummary = {
  node_id: string
  node_name: string
  node_type: string
  workflow_node_type: string
  responsibility: string
  inputs: string[]
  outputs: string[]
  upstream: string[]
  downstream: string[]
  status: string
  todo: string[]
  annotation: string
  implementation?: {
    errors?: string[]
    [key: string]: any
  }
  regeneration?: {
    attempt_count: number
    suggest_model_switch: boolean
    history?: Array<Record<string, any>>
  }
}

export type SpecToGraphPreview = {
  can_generate: boolean
  status?: string
  preflight: SpecToGraphPreflight
  spec: Record<string, any>
  mermaid: string
  node_summaries: SpecToGraphNodeSummary[]
  node_notes: Array<Record<string, any>>
  change_summary: string[]
  orchestration?: Record<string, any>
  validation_report?: Record<string, any>
  draft_graph?: {
    nodes: Record<string, any>[]
    edges: Record<string, any>[]
  }
  revisions?: Array<{
    instruction: string
    summary: string
    created_at: string
  }>
}

export type SpecToGraphTaskStep = {
  stage: string
  subagent: string
  status: 'pending' | 'running' | 'completed' | 'paused' | 'failed'
}

export type SpecToGraphPreviewTask = {
  task_id: string
  status:
    | 'queued'
    | 'running'
    | 'completed'
    | 'needs_repair'
    | 'paused'
    | 'interrupted'
    | 'waiting_for_user'
  current_step: string
  progress: {
    steps: SpecToGraphTaskStep[]
    completed_count: number
    total_count: number
  }
  result: Partial<SpecToGraphPreview> & { preflight?: SpecToGraphPreflight }
  request: SpecToGraphRequest & {
    model_config?: Record<string, any>
  }
  error: string
  attempt_count: number
  can_resume: boolean
  can_regenerate_failed_nodes?: boolean
  created_at: number
  updated_at: number
}

export type SpecToGraphConfirmRequest = SpecToGraphRequest & {
  name?: string
  description?: string
  icon?: string
  model_config?: Record<string, any>
  preview?: SpecToGraphPreview
  preview_task_id?: string
  graph_confirmed: boolean
}

export type SolutionAsset = {
  id: string
  workflow_id: string
  current_version_id: string
  name: string
  asset_type: string
  source_type: string
  status: string
  description: string
  metadata: Record<string, any>
  version?: Record<string, any> | null
  updated_at: number
  created_at: number
}

export type SolutionAssetVersion = {
  id: string
  asset_id: string
  workflow_id: string
  version_number: number
  source_text: string
  spec: Record<string, any>
  mermaid: string
  node_summaries: Array<Record<string, any>>
  change_summary: string[]
  draft_graph: Record<string, any>
  generation_source: string
  snapshot: Record<string, any>
}

export type GetSolutionAssetsRequest = BasePaginatorRequest & {
  search_word?: string
  status?: string
}

export type SpecToGraphConfirmResponse = BaseResponse<{
  workflow_id: string
  asset_id: string
  version_id: string
  version_number: number
  draft_graph: {
    nodes: Record<string, any>[]
    edges: Record<string, any>[]
  }
  asset: SolutionAsset
}>

export type SpecToGraphPreflightResponse = BaseResponse<SpecToGraphPreflight>
export type SpecToGraphPreviewResponse = BaseResponse<SpecToGraphPreview>
export type SpecToGraphPreviewTaskResponse = BaseResponse<SpecToGraphPreviewTask>
export type SolutionAssetResponse = BaseResponse<SolutionAsset>
export type SolutionAssetVersionsResponse = BaseResponse<SolutionAssetVersion[]>
export type GetSolutionAssetsResponse = BasePaginatorResponse<SolutionAsset>

export type SopImportSession = {
  session_id: string
  status: 'chatting' | 'previewing' | 'experience_failed' | 'ready_to_confirm' | 'confirmed'
  current_step: string
  request: SpecToGraphRequest
  preflight: SpecToGraphPreflight
  memory: SpecToGraphConversationMemory
  next_question: SpecToGraphPreflightQuestion | null
  assistant_message: string
  can_generate_preview: boolean
  preview_task_id?: string
  experience: SopImportExperience
  workflow: Partial<SpecToGraphConfirmResponse['data']>
  created_at: number
  updated_at: number
}

export type SopImportExperience = {
  status?: 'succeeded' | 'failed'
  inputs?: Record<string, any>
  node_results?: Array<Record<string, any>>
  output?: Record<string, any>
  error?: string
  latency_ms?: number
  preview_task_id?: string
  draft_graph_hash?: string
  ran_at?: string
}

export type SopImportSessionResponse = BaseResponse<SopImportSession>
export type SopImportPreviewResponse = BaseResponse<{
  session: SopImportSession
  preview_task: SpecToGraphPreviewTask
}>
export type SopImportExperienceResponse = BaseResponse<SopImportExperience>

export type CodeFirstProject = {
  project_id: string
  status: 'clarifying' | 'building_code' | 'html_ready' | 'ready_to_confirm' | 'needs_repair' | 'confirmed'
  current_step: string
  contract: {
    name: string
    requirement: string
    kind: string
    inputs: Array<Record<string, any>>
    example_input?: Record<string, any>
    output_description: string
  }
  quality_gate: {
    passed?: boolean
    compile?: string
    tests?: string
  }
  system_validation: {
    passed?: boolean
    input?: Record<string, any>
    output?: Record<string, any>
    error?: string
    quality_gate?: Record<string, any>
  }
  last_run: {
    status?: 'succeeded' | 'failed'
    inputs?: Record<string, any>
    output?: Record<string, any>
    error?: string
  }
  last_repair?: {
    status?: 'completed' | 'no_change'
    version_number?: number
    changed_files?: string[]
  }
  timeline: Array<{
    type: string
    created_at: string
    payload: Record<string, any>
  }>
  conversation: Array<{
    role: 'user' | 'assistant'
    type: string
    content: string
    data: Record<string, any>
    created_at: string
  }>
  clarification: {
    mode?: 'deepagent' | 'rule_based_fallback' | 'legacy_static'
    runtime?: {
      runtime?: string
      status?: string
      model?: string
      display_name?: string
      duration_ms?: number
      reason?: string
    }
    recognized?: Record<string, any>
    open_questions?: string[]
    complete?: boolean
    complexity?: string
    question_budget?: number
    questions: Array<{
      id: string
      field: string
      question: string
      reason: string
      options: string[]
      requirement_context?: string
    }>
    answers: Array<{
      question_id: string
      field: string
      question: string
      answer: string
    }>
    current_index: number
  }
  demo_url: string
  workflow_id?: string
  asset_id?: string
  files?: Record<string, string>
}

export type CodeFirstProjectResponse = BaseResponse<CodeFirstProject>
export type CodeFirstDemoRunResponse = BaseResponse<{
  status: 'succeeded' | 'failed'
  inputs: Record<string, any>
  output: Record<string, any>
  error: string
  ran_at: string
}>
export type CodeFirstConfirmResponse = BaseResponse<{
  workflow_id: string
  asset_id: string
  version_id: string
  project_id: string
  draft_graph: {
    nodes: Record<string, any>[]
    edges: Record<string, any>[]
  }
}>
