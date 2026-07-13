import { get, post } from '@/utils/request'
import type {
  CommitPromptVersionRequest,
  GetPromptsResponse,
  PromptDiffResponse,
  PromptRequest,
  PromptResponse,
  PromptVersionResponse,
  PromptVersionsResponse,
} from '@/models/prompt'
import type { BaseResponse } from '@/models/base'

export const getPrompts = (params: { current_page?: number; page_size?: number; search_word?: string; status?: string }) => {
  return get<GetPromptsResponse>('/prompts', { params })
}

export const createPrompt = (payload: PromptRequest) => {
  return post<PromptResponse>('/prompts', { body: payload })
}

export const updatePrompt = (promptId: string, payload: PromptRequest) => {
  return post<PromptResponse>(`/prompts/${promptId}`, { body: payload })
}

export const getPrompt = (promptId: string) => {
  return get<PromptResponse>(`/prompts/${promptId}`)
}

export const archivePrompt = (promptId: string) => {
  return post<BaseResponse<any>>(`/prompts/${promptId}/archive`)
}

export const savePromptDraft = (promptId: string, draft_content: string) => {
  return post<PromptResponse>(`/prompts/${promptId}/draft`, { body: { draft_content } })
}

export const commitPromptVersion = (promptId: string, payload: CommitPromptVersionRequest) => {
  return post<PromptVersionResponse>(`/prompts/${promptId}/versions`, { body: payload })
}

export const getPromptVersions = (promptId: string) => {
  return get<PromptVersionsResponse>(`/prompts/${promptId}/versions`)
}

export const setDefaultPromptVersion = (promptId: string, versionId: string) => {
  return post<PromptResponse>(`/prompts/${promptId}/versions/${versionId}/default`)
}

export const getPromptDiff = (promptId: string, fromVersionId: string, toVersionId: string) => {
  return get<PromptDiffResponse>(`/prompts/${promptId}/diff`, {
    params: {
      from_version_id: fromVersionId,
      to_version_id: toVersionId,
    },
  })
}
