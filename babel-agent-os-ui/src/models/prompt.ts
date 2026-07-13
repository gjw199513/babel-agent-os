import type { BasePaginatorResponse, BaseResponse } from './base'

export type PromptStatus = 'draft' | 'published' | 'archived'

export type PromptReference = {
  enabled: boolean
  prompt_id: string
  version_id?: string
  prompt_name?: string
  version_number?: number
  is_latest_default?: boolean
  default_version_id?: string
}

export type PromptReferenceUsage = {
  type: 'app' | 'workflow'
  scope: 'draft' | 'published'
  id: string
  name: string
  status: string
  node_id?: string
  node_title?: string
  version_id?: string
  version_number?: number
  is_latest_default?: boolean
}

export type Prompt = {
  id: string
  name: string
  description: string
  tags: string[]
  draft_content: string
  default_version_id: string | null
  status: PromptStatus
  version_count: number
  reference_count: number
  references?: PromptReferenceUsage[]
  updated_at: number
  created_at: number
}

export type PromptVersion = {
  id: string
  prompt_id: string
  version_number: number
  content: string
  commit_message: string
  structure: Array<Record<string, any>>
  is_default: boolean
  created_at: number
}

export type PromptRequest = {
  name: string
  description?: string
  tags?: string[]
  draft_content?: string
  status?: PromptStatus
}

export type CommitPromptVersionRequest = {
  content?: string
  commit_message?: string
  set_default?: boolean
}

export type PromptDiffBlock = {
  title: string
  level: number
  status: 'added' | 'removed' | 'modified' | 'unchanged'
  before: string
  after: string
  diff: string
}

export type PromptDiff = {
  from_version: Record<string, any>
  to_version: Record<string, any>
  summary: Record<string, number>
  blocks: PromptDiffBlock[]
}

export type GetPromptsResponse = BasePaginatorResponse<Prompt>
export type PromptResponse = BaseResponse<Prompt>
export type PromptVersionsResponse = BaseResponse<PromptVersion[]>
export type PromptVersionResponse = BaseResponse<PromptVersion>
export type PromptDiffResponse = BaseResponse<PromptDiff>
