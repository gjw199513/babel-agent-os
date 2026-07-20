import { del, get, patch, post, put } from '@/utils/request'
import type { BaseResponse } from '@/models/base'
import type { WorkbenchAsset, WorkbenchAssetType, WorkbenchCategory, WorkbenchProject } from '@/models/workbench'

export const getWorkbenchProjects = () =>
  get<BaseResponse<WorkbenchProject[]>>('/workbench/projects')

export const createWorkbenchProject = (payload: Partial<WorkbenchProject> & { name: string }) =>
  post<BaseResponse<WorkbenchProject>>('/workbench/projects', { body: payload })

export const getWorkbenchProject = (projectId: string) =>
  get<BaseResponse<WorkbenchProject>>(`/workbench/projects/${projectId}`)

export const archiveWorkbenchProject = (projectId: string) =>
  post<BaseResponse<null>>(`/workbench/projects/${projectId}/archive`)

export const pinWorkbenchProject = (projectId: string) =>
  post<BaseResponse<WorkbenchProject>>(`/workbench/projects/${projectId}/pin`)

export const updateWorkbenchProject = (projectId: string, payload: Partial<WorkbenchProject>) =>
  patch<BaseResponse<WorkbenchProject>>(`/workbench/projects/${projectId}`, { body: payload })

export const replaceWorkbenchProjectAssets = (
  projectId: string,
  assets: Array<{ asset_type: string; asset_id: string; role?: string; sort_order?: number }>,
) => put<BaseResponse<WorkbenchProject>>(`/workbench/projects/${projectId}/assets`, { body: { assets } })

export const searchWorkbenchAssets = (params: { search_word?: string; asset_type?: string; limit?: number } = {}) =>
  get<BaseResponse<WorkbenchAsset[]>>('/workbench/assets/search', { params })

export const getWorkbenchFavorites = () =>
  get<BaseResponse<WorkbenchAsset[]>>('/workbench/favorites')

export const setWorkbenchFavorite = (assetType: WorkbenchAssetType | string, assetId: string, pinned: boolean) =>
  put<BaseResponse<WorkbenchAsset[]>>(`/workbench/favorites/${assetType}/${assetId}`, { body: { pinned } })

export const deleteWorkbenchFavorite = (assetType: WorkbenchAssetType | string, assetId: string) =>
  del<BaseResponse<WorkbenchAsset[]>>(`/workbench/favorites/${assetType}/${assetId}`)

export const getWorkbenchCategories = (assetType: WorkbenchAssetType | string) =>
  get<BaseResponse<WorkbenchCategory[]>>(`/workbench/categories/${assetType}`)

export const createWorkbenchCategory = (assetType: WorkbenchAssetType | string, name: string) =>
  post<BaseResponse<WorkbenchCategory>>(`/workbench/categories/${assetType}`, { body: { name } })

export const updateWorkbenchCategory = (categoryId: string, payload: Partial<WorkbenchCategory>) =>
  patch<BaseResponse<WorkbenchCategory>>(`/workbench/categories/${categoryId}`, { body: payload })

export const deleteWorkbenchCategory = (categoryId: string) =>
  del<BaseResponse<null>>(`/workbench/categories/${categoryId}/delete`)

export const replaceWorkbenchCategoryAssets = (
  categoryId: string,
  assets: Array<string | { asset_type: string; asset_id: string }>,
) => put<BaseResponse<WorkbenchCategory>>(`/workbench/categories/${categoryId}/assets`, { body: { assets } })
