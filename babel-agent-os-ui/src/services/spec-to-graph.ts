import { get, post } from '@/utils/request'
import type { BaseResponse } from '@/models/base'
import type {
  GetSolutionAssetsRequest,
  GetSolutionAssetsResponse,
  SolutionAssetResponse,
  SolutionAssetVersionsResponse,
  SpecToGraphConfirmRequest,
  SpecToGraphConfirmResponse,
  SpecToGraphPreflightResponse,
  SpecToGraphPreviewResponse,
  SpecToGraphPreviewTaskResponse,
  SpecToGraphRequest,
  SopImportExperienceResponse,
  SopImportPreviewResponse,
  SopImportSessionResponse,
  CodeFirstConfirmResponse,
  CodeFirstDemoRunResponse,
  CodeFirstProjectResponse,
} from '@/models/spec-to-graph'

export const createCodeFirstProject = (payload: { name?: string; requirement: string }) => {
  return post<CodeFirstProjectResponse>('/agentos/code-projects', { body: payload })
}

export const getCodeFirstProject = (projectId: string) => {
  return get<CodeFirstProjectResponse>(`/agentos/code-projects/${projectId}`)
}

export const sendCodeFirstProjectMessage = (projectId: string, message: string) => {
  return post<CodeFirstProjectResponse>(`/agentos/code-projects/${projectId}/messages`, { body: { message } })
}

export const executeCodeFirstProjectDemo = (projectId: string, token: string, inputs: Record<string, any>) => {
  return post<CodeFirstDemoRunResponse>(`/agentos/code-projects/${projectId}/demo/execute?token=${encodeURIComponent(token)}`, {
    body: { inputs },
  })
}

export const submitCodeFirstProjectFeedback = (projectId: string, token: string, feedback: string) => {
  return post<CodeFirstProjectResponse>(`/agentos/code-projects/${projectId}/demo/feedback?token=${encodeURIComponent(token)}`, {
    body: { feedback },
  })
}

export const confirmCodeFirstProject = (projectId: string, name?: string) => {
  return post<CodeFirstConfirmResponse>(`/agentos/code-projects/${projectId}/confirm`, {
    body: name ? { name } : {},
  })
}

export const createSopImportSession = (payload: SpecToGraphRequest) => {
  return post<SopImportSessionResponse>('/agentos/sop-import/sessions', { body: payload })
}

export const importSopMaterial = (fileKey: string, kind: 'document' | 'skill') => {
  return post<BaseResponse<{ source_text: string; input_type: SpecToGraphRequest['input_type'] }>>(
    '/agentos/sop-import/materials',
    { body: { file_key: fileKey, kind } },
  )
}

export const getSopImportSession = (sessionId: string) => {
  return get<SopImportSessionResponse>(`/agentos/sop-import/sessions/${sessionId}`)
}

export const chatSopImportSession = (
  sessionId: string,
  payload: Pick<SpecToGraphRequest, 'source_text' | 'supplement_text' | 'input_type' | 'model_config'> & {
    message: string
  },
) => {
  return post<SopImportSessionResponse>(`/agentos/sop-import/sessions/${sessionId}/chat`, {
    body: payload,
  })
}

export const createSopImportPreview = (sessionId: string) => {
  return post<SopImportPreviewResponse>(`/agentos/sop-import/sessions/${sessionId}/preview`)
}

export const runSopImportExperience = (sessionId: string, inputs: Record<string, any>) => {
  return post<SopImportExperienceResponse>(`/agentos/sop-import/sessions/${sessionId}/experience`, {
    body: { inputs },
  })
}

export const confirmSopImportSession = (sessionId: string, payload: Record<string, any>) => {
  return post<SpecToGraphConfirmResponse>(`/agentos/sop-import/sessions/${sessionId}/confirm`, {
    body: payload,
  })
}

export const preflightSpecToGraph = (payload: SpecToGraphRequest) => {
  return post<SpecToGraphPreflightResponse>('/agentos/spec-to-graph/preflight', { body: payload })
}

export const previewSpecToGraph = (payload: SpecToGraphRequest) => {
  return post<SpecToGraphPreviewResponse>('/agentos/spec-to-graph/preview', { body: payload })
}

export const createSpecToGraphPreviewTask = (
  payload: SpecToGraphRequest & { model_config?: Record<string, any> },
) => {
  return post<SpecToGraphPreviewTaskResponse>('/agentos/spec-to-graph/preview-tasks', {
    body: payload,
  })
}

export const getSpecToGraphPreviewTask = (taskId: string) => {
  return get<SpecToGraphPreviewTaskResponse>(`/agentos/spec-to-graph/preview-tasks/${taskId}`)
}

export const resumeSpecToGraphPreviewTask = (taskId: string) => {
  return post<SpecToGraphPreviewTaskResponse>(
    `/agentos/spec-to-graph/preview-tasks/${taskId}/resume`,
  )
}

export const reviseSpecToGraphPreviewTask = (taskId: string, instruction: string) => {
  return post<SpecToGraphPreviewTaskResponse>(
    `/agentos/spec-to-graph/preview-tasks/${taskId}/revise`,
    { body: { instruction } },
  )
}

export const regenerateSpecToGraphPreviewNode = (
  taskId: string,
  nodeId: string,
  modelConfig?: Record<string, any>,
) => {
  return post<SpecToGraphPreviewTaskResponse>(
    `/agentos/spec-to-graph/preview-tasks/${taskId}/nodes/${encodeURIComponent(nodeId)}/regenerate`,
    { body: modelConfig ? { model_config: modelConfig } : {} },
  )
}

export const confirmSpecToGraph = (payload: SpecToGraphConfirmRequest) => {
  return post<SpecToGraphConfirmResponse>('/agentos/spec-to-graph/confirm', { body: payload })
}

export const getSolutionAsset = (assetId: string) => {
  return get<SolutionAssetResponse>(`/agentos/solution-assets/${assetId}`)
}

export const getSolutionAssetVersions = (assetId: string) => {
  return get<SolutionAssetVersionsResponse>(`/agentos/solution-assets/${assetId}/versions`)
}

export const getSolutionAssets = (req: GetSolutionAssetsRequest) => {
  return get<GetSolutionAssetsResponse>('/agentos/solution-assets', { params: req })
}

export const getWorkflowSolutionAsset = (workflowId: string) => {
  return get<SolutionAssetResponse>(`/workflows/${workflowId}/solution-asset`)
}
