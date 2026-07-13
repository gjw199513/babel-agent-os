import { get, post } from '@/utils/request'
import type {
  AddBuiltinWorkflowToWorkspaceResponse,
  GetBuiltinWorkflowCategoriesResponse,
  GetBuiltinWorkflowsResponse
} from '@/models/builtin-workflow'

/**
 * 获取内置工作流列表
 */
export const getBuiltinWorkflows = () => {
  return get<GetBuiltinWorkflowsResponse>('/builtin-workflow')
}

/**
 * 获取内置工作流分类列表
 */
export const getBuiltinWorkflowCategories = () => {
  return get<GetBuiltinWorkflowCategoriesResponse>('/builtin-workflows/categories')
}

/**
 * 添加内置工作流到工作区
 */
export const addBuiltinWorkflowToSpace = (builtin_workflow_id: string) => {
  return post<AddBuiltinWorkflowToWorkspaceResponse>('/builtin-workflows/add-to-space', {
    body: { builtin_workflow_id },
  })
}
