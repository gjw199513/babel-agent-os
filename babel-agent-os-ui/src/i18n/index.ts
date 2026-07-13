import { createI18n } from 'vue-i18n'
import enUS from './locales/en-US'
import zhCN from './locales/zh-CN'

export const locales = ['zh-CN', 'en-US'] as const
export type LocaleCode = (typeof locales)[number]

export const localeOptions: { label: string; value: LocaleCode }[] = [
  { label: '简体中文', value: 'zh-CN' },
  { label: 'English', value: 'en-US' },
]

export const defaultLocale: LocaleCode = 'zh-CN'

export const isLocaleCode = (value: string): value is LocaleCode =>
  locales.includes(value as LocaleCode)

const messages = {
  'zh-CN': zhCN,
  'en-US': enUS,
}

export const i18n = createI18n({
  legacy: false,
  locale: defaultLocale,
  fallbackLocale: defaultLocale,
  messages,
  missingWarn: false,
  fallbackWarn: false,
})
