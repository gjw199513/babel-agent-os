import type { BaseResponse } from './base'

export type ChatServiceSkill = {
  id: string
  chat_service_id: string
  source_type: 'asset' | 'local'
  source_asset_id?: string | null
  source_asset_name: string
  original_name: string
  display_name: string
  description: string
  source_package_hash: string
  local_package_hash: string
  source_status: 'synced' | 'update_available' | 'source_deleted' | 'local_only'
  enabled: boolean
  created_at: number
  updated_at: number
}

export type ChatServiceSkillsResponse = BaseResponse<ChatServiceSkill[]>
