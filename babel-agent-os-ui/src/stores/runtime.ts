import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getBootstrapStatus } from '@/services/runtime'
import type { BootstrapStatus } from '@/models/runtime'

const defaultStatus: BootstrapStatus = {
  profile: (import.meta.env.VITE_RUNTIME_PROFILE || 'local') === 'enterprise' ? 'enterprise' : 'local',
  local: (import.meta.env.VITE_RUNTIME_PROFILE || 'local') !== 'enterprise',
  registration_available: false,
  registration_locked: true,
  registered_account: {},
}

export const useRuntimeStore = defineStore('runtime', () => {
  const bootstrapStatus = ref<BootstrapStatus>({ ...defaultStatus })
  const loaded = ref(false)
  const loading = ref(false)

  const isLocalProfile = computed(() => bootstrapStatus.value.local)
  const canRegister = computed(() => !bootstrapStatus.value.local || bootstrapStatus.value.registration_available)
  const registeredAccountName = computed(() => {
    const account = bootstrapStatus.value.registered_account || {}
    return account.name || account.email || ''
  })

  const loadBootstrapStatus = async (force = false) => {
    if (loaded.value && !force) return bootstrapStatus.value
    try {
      loading.value = true
      const resp = await getBootstrapStatus()
      bootstrapStatus.value = resp.data
    } catch (error) {
      console.warn('Failed to load runtime bootstrap status, falling back to local defaults.', error)
      bootstrapStatus.value = { ...defaultStatus }
    } finally {
      loaded.value = true
      loading.value = false
    }
    return bootstrapStatus.value
  }

  return {
    bootstrapStatus,
    loaded,
    loading,
    isLocalProfile,
    canRegister,
    registeredAccountName,
    loadBootstrapStatus,
  }
})
