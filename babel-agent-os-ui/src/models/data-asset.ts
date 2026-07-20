export type DataAssetField = {
  name: string
  type: string
  nullable: boolean
  default: unknown
  description: string
}

export type DataAsset = {
  id: string
  name: string
  physical_table_name: string
  schema: DataAssetField[]
  status: string
  created_at: number
  updated_at: number
}

export type DataAssetRowsResponse = {
  asset: DataAsset
  columns: DataAssetField[]
  rows: Record<string, unknown>[]
  paginator: { current_page: number; page_size: number; total_record: number; total_page: number }
}
