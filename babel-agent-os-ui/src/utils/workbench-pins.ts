import { getWorkbenchFavorites, setWorkbenchFavorite } from '@/services/workbench'

export type WorkbenchPinType = string

export interface WorkbenchPin {
  type: WorkbenchPinType
  id: string
  name: string
  description?: string
  icon?: string
  status?: string
  href: string
  meta?: string
  pinnedAt: number
  updatedAt?: number
}

const toPin = (asset: any): WorkbenchPin => ({
  type: asset.asset_type,
  id: asset.asset_id,
  name: asset.name,
  description: asset.description,
  icon: asset.icon,
  status: asset.status,
  href: asset.href,
  meta: asset.type_label,
  pinnedAt: (asset.created_at || asset.updated_at || 0) * 1000,
  updatedAt: asset.updated_at ? asset.updated_at * 1000 : undefined,
})

/** 收藏唯一以服务端 workbench_favorite 表为准，不再使用浏览器本地缓存。 */
export const getWorkbenchPins = async (): Promise<WorkbenchPin[]> => {
  const response = await getWorkbenchFavorites()
  return (response.data || []).map(toPin).sort((a, b) => b.pinnedAt - a.pinnedAt)
}

export const isWorkbenchPinned = async (type: WorkbenchPinType, id: string) => {
  const pins = await getWorkbenchPins()
  return pins.some((pin) => pin.type === type && pin.id === id)
}

export const pinWorkbenchItem = async (pin: Omit<WorkbenchPin, 'pinnedAt'>) => {
  await setWorkbenchFavorite(pin.type, pin.id, true)
}

export const unpinWorkbenchItem = async (type: WorkbenchPinType, id: string) => {
  await setWorkbenchFavorite(type, id, false)
}

export const toggleWorkbenchPin = async (pin: Omit<WorkbenchPin, 'pinnedAt'>) => {
  const pinned = await isWorkbenchPinned(pin.type, pin.id)
  await setWorkbenchFavorite(pin.type, pin.id, !pinned)
  return !pinned
}
