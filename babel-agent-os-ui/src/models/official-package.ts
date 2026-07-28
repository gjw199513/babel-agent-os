import type { BaseResponse } from '@/models/base'

export type InstalledPackage = {
  id: string
  publisher?: string
  package_id: string
  stable_coordinate?: string
  version: string
  digest: string
  state: 'installed' | 'needs_configuration' | 'expired' | 'superseded' | string
  install_status?: string
  entitlement_type: 'lead' | 'single' | 'member' | string
  claim_id: string
  expires_at: string | null
  protection_mode?: 'none' | 'sealed-trial' | string
  entrypoints?: Record<string, unknown>
  path: string
}

export type InstalledPackagesResponse = BaseResponse<InstalledPackage[]>
export type InstalledPackageResponse = BaseResponse<InstalledPackage>
