import { del, get, patch, post } from '@/utils/request'
import type { BaseResponse } from '@/models/base'
import type { DataAsset, DataAssetField, DataAssetRowsResponse } from '@/models/data-asset'

export const getDataAssets = () => get<BaseResponse<DataAsset[]>>('/data-assets')
export const getDataAssetRows = (assetId: string, params: { current_page: number; page_size: number }) =>
  get<BaseResponse<DataAssetRowsResponse>>(`/data-assets/${assetId}/rows`, { params })
export const getDataAssetReferences = (assetId: string, fieldName?: string) =>
  get<BaseResponse<Array<{ id: string; name: string; status: string }>>>(`/data-assets/${assetId}/references`, { params: fieldName ? { field_name: fieldName } : {} })
export const createDataAssetRow = (assetId: string, data: Record<string, unknown>) =>
  post<BaseResponse<Record<string, unknown>>>(`/data-assets/${assetId}/rows`, { body: data })
export const updateDataAssetRow = (assetId: string, rowId: string, data: Record<string, unknown>, version?: number) =>
  patch<BaseResponse<Record<string, unknown>>>(`/data-assets/${assetId}/rows/${rowId}`, { body: { data, version } })
export const deleteDataAssetRow = (assetId: string, rowId: string, version?: number) =>
  del<BaseResponse<Record<string, unknown>>>(`/data-assets/${assetId}/rows/${rowId}`, { body: { version } })
export const addDataAssetField = (assetId: string, field: DataAssetField) =>
  post<BaseResponse<DataAssetField>>(`/data-assets/${assetId}/schema/fields`, { body: field })
export const renameDataAssetField = (assetId: string, name: string, nextName: string) =>
  patch<BaseResponse<DataAssetField[]>>(`/data-assets/${assetId}/schema/fields/${name}`, { body: { name: nextName } })
export const deleteDataAssetField = (assetId: string, name: string) =>
  del<BaseResponse<DataAssetField[]>>(`/data-assets/${assetId}/schema/fields/${name}`)
