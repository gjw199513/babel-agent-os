import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { i18n, isLocaleCode, type LocaleCode, defaultLocale } from '@/i18n'
import { applyTheme } from '@/theme/apply-theme'
import { defaultThemeId, isThemeId, type ThemeId } from '@/theme/registry'
import storage from '@/utils/storage'

export type RuntimeProfile = 'local' | 'enterprise'

const localeKey = 'babel-agent-os.locale'
const themeKey = 'babel-agent-os.theme'
const runtimeProfileKey = 'babel-agent-os.runtimeProfile'

const normalizeLocale = (value: unknown): LocaleCode => {
  return typeof value === 'string' && isLocaleCode(value) ? value : defaultLocale
}

const normalizeTheme = (value: unknown): ThemeId => {
  return typeof value === 'string' && isThemeId(value) ? value : defaultThemeId
}

const normalizeRuntimeProfile = (value: unknown): RuntimeProfile => {
  return value === 'local' ? 'local' : 'enterprise'
}

const getInitialRuntimeProfile = () => {
  return normalizeRuntimeProfile(storage.get(runtimeProfileKey, import.meta.env.VITE_RUNTIME_PROFILE || 'local'))
}

export const usePreferenceStore = defineStore('preference', () => {
  const locale = ref<LocaleCode>(normalizeLocale(storage.get(localeKey, defaultLocale)))
  const themeId = ref<ThemeId>(normalizeTheme(storage.get(themeKey, defaultThemeId)))
  const runtimeProfile = ref<RuntimeProfile>(getInitialRuntimeProfile())
  const isLocalProfile = computed(() => runtimeProfile.value === 'local')

  const setLocale = (value: LocaleCode) => {
    locale.value = normalizeLocale(value)
    i18n.global.locale.value = locale.value
    storage.set(localeKey, locale.value)
    document.documentElement.lang = locale.value
  }

  const setTheme = (value: ThemeId) => {
    themeId.value = normalizeTheme(value)
    storage.set(themeKey, themeId.value)
    applyTheme(themeId.value)
  }

  const setRuntimeProfile = (value: RuntimeProfile) => {
    runtimeProfile.value = normalizeRuntimeProfile(value)
    storage.set(runtimeProfileKey, runtimeProfile.value)
  }

  const initializePreferences = () => {
    setLocale(locale.value)
    setTheme(themeId.value)
    setRuntimeProfile(runtimeProfile.value)
  }

  return {
    locale,
    themeId,
    runtimeProfile,
    isLocalProfile,
    setLocale,
    setTheme,
    setRuntimeProfile,
    initializePreferences,
  }
})
