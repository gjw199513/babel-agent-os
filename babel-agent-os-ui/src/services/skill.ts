import { get, post } from '@/utils/request'
import type { BaseResponse } from '@/models/base'
import type { SkillResponse, SkillVersionsResponse, SkillsResponse } from '@/models/skill'

export const getSkills = (params: { current_page?: number; page_size?: number; search_word?: string; status?: string }) => get<SkillsResponse>('/skills', { params })
export const getSkill = (id: string) => get<SkillResponse>(`/skills/${id}`)
export const uploadSkill = (file: File, files: File[], displayName = '', runLlmScan = false, language = 'zh-CN') => {
  const body = new FormData()
  const primaryPath = (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name
  body.append('file', file, primaryPath)
  files.filter((item) => item !== file).forEach((item) => body.append('files', item, (item as File & { webkitRelativePath?: string }).webkitRelativePath || item.name))
  body.append('display_name', displayName); body.append('run_llm_scan', String(runLlmScan)); body.append('confirm_token_usage', String(runLlmScan)); body.append('language', language)
  return post<SkillResponse>('/skills', { body })
}
export const updateSkill = (id: string, payload: { display_name: string }) => post<SkillResponse>(`/skills/${id}`, { body: payload })
export const openSkillFolder = (id: string) => post<BaseResponse<{ path: string; platform: string }>>(`/skills/${id}/open-folder`)
export const saveSkillDraft = (id: string, files: any[], confirmReferencedUpdate = false) => post<SkillResponse>(`/skills/${id}/draft`, { body: { files, confirm_referenced_update: confirmReferencedUpdate } })
export const commitSkillVersion = (id: string, commit_message: string, confirmReferencedUpdate = false) => post<any>(`/skills/${id}/versions`, { body: { commit_message, confirm_referenced_update: confirmReferencedUpdate } })
export const getSkillVersions = (id: string) => get<SkillVersionsResponse>(`/skills/${id}/versions`)
export const getSkillDiff = (id: string, fromVersionId: string, toVersionId: string) => get<BaseResponse<any>>(`/skills/${id}/diff`, { params: { from_version_id: fromVersionId, to_version_id: toVersionId } })
export const setDefaultSkillVersion = (id: string, versionId: string) => post<SkillResponse>(`/skills/${id}/versions/${versionId}/default`)
export const rollbackSkillVersion = (id: string, versionId: string) => post<SkillResponse>(`/skills/${id}/versions/${versionId}/rollback`, { body: { confirm_overwrite: true } })
export const archiveSkill = (id: string, confirmReferenced = false) => post<BaseResponse<any>>(`/skills/${id}/archive${confirmReferenced ? '?confirm_referenced=1' : ''}`)
export const scanSkillStatic = (id: string) => post<SkillResponse>(`/skills/${id}/scan/static`)
export const scanSkillLlm = (id: string, language: string) => post<SkillResponse>(`/skills/${id}/scan/llm`, { body: { language, confirm_token_usage: true } })
