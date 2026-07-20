/**
 * 内置工作流相关模型定义
 */

export interface Category {
  category: string
  name: string
}

export interface BuiltinWorkflow {
  id: string
  category: string
  name: string
  icon: string
  description: string
  created_at: number
  source_kind?: string
  source_repo?: string
  source_commit?: string
  source_note_id?: string
  workflow_role?: string
  github_tool_id?: string
}

export interface BuiltinWorkflowDetail extends BuiltinWorkflow {
  yaml_content: string
}

export interface WorkspaceWorkflow {
  id: string
  name: string
  description: string
  created_at: number
  updated_at: number
}

export interface GetBuiltinWorkflowsResponse {
  data: BuiltinWorkflow[]
}

export interface GetBuiltinWorkflowCategoriesResponse {
  data: Category[]
}

export interface GetBuiltinWorkflowDetailResponse {
  data: BuiltinWorkflowDetail
}

export interface AddBuiltinWorkflowToWorkspaceResponse {
  data: WorkspaceWorkflow
}
