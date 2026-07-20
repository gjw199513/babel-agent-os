import { get, post } from '@/utils/request'
import type { BaseResponse } from '@/models/base'
import type { ChatServiceSkill, ChatServiceSkillsResponse } from '@/models/chat-service-skill'

export const getChatServiceSkills = (chatServiceId: string) => get<ChatServiceSkillsResponse>(`/chat-services/${chatServiceId}/skills`)
export const addChatServiceSkillFromAsset = (chatServiceId: string, skillId: string) => post<BaseResponse<ChatServiceSkill>>(`/chat-services/${chatServiceId}/skills/from-asset`, { body: { skill_id: skillId } })
export const uploadChatServiceSkill = (chatServiceId: string, file: File, files: File[] = [], saveToAssets = false) => {
  const body = new FormData()
  body.append('file', file, (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name)
  files.forEach((item) => body.append('files', item, (item as File & { webkitRelativePath?: string }).webkitRelativePath || item.name))
  body.append('save_to_assets', String(saveToAssets))
  return post<BaseResponse<ChatServiceSkill>>(`/chat-services/${chatServiceId}/skills/upload`, { body })
}
export const deleteChatServiceSkill = (chatServiceId: string, bindingId: string) => post<BaseResponse<any>>(`/chat-services/${chatServiceId}/skills/${bindingId}/delete`)
export const syncChatServiceSkill = (chatServiceId: string, bindingId: string) => post<BaseResponse<ChatServiceSkill>>(`/chat-services/${chatServiceId}/skills/${bindingId}/sync`)
