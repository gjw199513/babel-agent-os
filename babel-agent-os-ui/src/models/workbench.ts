export type WorkbenchAssetType =
  | 'chat_service'
  | 'structured_service'
  | 'workflow'
  | 'multi_agent'
  | 'prompt'
  | 'skill'
  | 'dataset'
  | 'data_asset'
  | 'tool'
  | 'api_tool'
  | 'mcp_tool'
  | 'solution_asset'

export interface WorkbenchAsset {
  asset_type: WorkbenchAssetType | string
  asset_id: string
  name: string
  description?: string
  icon?: string
  type_label: string
  status?: string
  href: string
  updated_at?: number
  available?: boolean
  role?: string
  sort_order?: number
}

export interface WorkbenchProject {
  id: string
  name: string
  description?: string
  status: string
  icon: string
  color: string
  cover_file_id?: string | null
  asset_count: number
  assets?: WorkbenchAsset[]
  updated_at?: number
  created_at?: number
}

export interface WorkbenchCategory {
  id: string
  asset_type: string
  name: string
  sort_order: number
  asset_ids: string[]
  asset_refs?: Array<{ asset_type: string; asset_id: string }>
}
