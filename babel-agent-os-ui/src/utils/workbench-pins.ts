import { localCache, LocalCacheNamespace } from '@/utils/local-cache'

export type WorkbenchPinType = 'chat_service' | 'structured_service' | 'workflow'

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

const pinKey = (type: WorkbenchPinType, id: string) => `${type}:${id}`

export const getWorkbenchPins = async () => {
  const records = await localCache.list<WorkbenchPin>(LocalCacheNamespace.workbenchPins)
  return records.map((record) => record.value).sort((a, b) => b.pinnedAt - a.pinnedAt)
}

export const isWorkbenchPinned = async (type: WorkbenchPinType, id: string) => {
  return Boolean(await localCache.get<WorkbenchPin>(LocalCacheNamespace.workbenchPins, pinKey(type, id)))
}

export const pinWorkbenchItem = async (pin: Omit<WorkbenchPin, 'pinnedAt'>) => {
  const timestamp = Date.now()
  await localCache.set<WorkbenchPin>(
    LocalCacheNamespace.workbenchPins,
    pinKey(pin.type, pin.id),
    { ...pin, pinnedAt: timestamp },
    { scope: pin.type, schemaVersion: 1 },
  )
}

export const unpinWorkbenchItem = async (type: WorkbenchPinType, id: string) => {
  await localCache.remove(LocalCacheNamespace.workbenchPins, pinKey(type, id))
}

export const toggleWorkbenchPin = async (pin: Omit<WorkbenchPin, 'pinnedAt'>) => {
  if (await isWorkbenchPinned(pin.type, pin.id)) {
    await unpinWorkbenchItem(pin.type, pin.id)
    return false
  }
  await pinWorkbenchItem(pin)
  return true
}
