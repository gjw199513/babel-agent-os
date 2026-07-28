import { get, post } from '@/utils/request'
import type { InstalledPackageResponse, InstalledPackagesResponse } from '@/models/official-package'

export const importOfficialPackage = (file: File) => {
  const body = new FormData()
  body.append('file', file, file.name)
  return post<InstalledPackageResponse>('/packages/import', { body })
}

export const redeemOfficialPackage = (redeem_code: string) => {
  return post<InstalledPackageResponse>('/packages/redeem', { body: { redeem_code } })
}

export const getInstalledOfficialPackages = () => get<InstalledPackagesResponse>('/packages/installed')
