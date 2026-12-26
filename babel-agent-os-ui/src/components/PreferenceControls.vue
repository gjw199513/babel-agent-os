<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { localeOptions, type LocaleCode } from '@/i18n'
import { usePreferenceStore } from '@/stores/preference'
import { themeRegistry, type ThemeId } from '@/theme/registry'

const props = defineProps({
  compact: { type: Boolean, default: false },
  stacked: { type: Boolean, default: false },
  surface: { type: Boolean, default: false },
})

const { t } = useI18n()
const preferenceStore = usePreferenceStore()
const compactLocaleOptions: { label: string; value: LocaleCode }[] = [
  { label: '中文', value: 'zh-CN' },
  { label: 'EN', value: 'en-US' },
]
const controlClasses = computed(() => ({
  'preference-controls': true,
  compact: props.compact,
  stacked: props.stacked,
  surface: props.surface,
}))
const themeSelectStyle = computed(() => ({
  width: props.stacked ? '100%' : props.compact ? '176px' : '260px',
}))
const visibleLocaleOptions = computed(() => (props.compact ? compactLocaleOptions : localeOptions))

const currentLocale = computed({
  get: () => preferenceStore.locale,
  set: (value: LocaleCode) => preferenceStore.setLocale(value),
})

const currentTheme = computed({
  get: () => preferenceStore.themeId,
  set: (value: ThemeId) => preferenceStore.setTheme(value),
})
</script>

<template>
  <div :class="controlClasses">
    <div class="preference-field">
      <div class="preference-label">{{ t('common.language') }}</div>
      <a-radio-group v-model:model-value="currentLocale" type="button" size="small">
        <a-radio v-for="option in visibleLocaleOptions" :key="option.value" :value="option.value">
          {{ option.label }}
        </a-radio>
      </a-radio-group>
    </div>

    <div class="preference-field">
      <div class="preference-label">{{ t('common.theme') }}</div>
      <a-select v-model:model-value="currentTheme" size="small" :style="themeSelectStyle">
        <a-option v-for="theme in themeRegistry" :key="theme.id" :value="theme.id">
          <div class="theme-option">
            <div class="theme-option-swatches">
              <span
                v-for="swatch in theme.swatches"
                :key="swatch"
                class="theme-option-swatch"
                :style="{ background: swatch }"
              />
            </div>
            <span>{{ t(theme.nameKey) }}</span>
          </div>
        </a-option>
      </a-select>
    </div>
  </div>
</template>

<style scoped>
.preference-controls {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
}

.preference-controls.compact {
  justify-content: flex-end;
}

.preference-controls.stacked {
  flex-direction: column;
  align-items: stretch;
  gap: 10px;
}

.preference-controls.surface {
  padding: 10px;
  background: var(--app-surface-elevated);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-md);
  box-shadow: var(--app-shadow-whisper);
}

.preference-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.compact .preference-field {
  gap: 4px;
}

.stacked .preference-field {
  width: 100%;
}

.preference-label {
  color: var(--app-text-secondary);
  font-size: var(--text-xs);
  font-weight: 600;
  line-height: 16px;
  white-space: nowrap;
}

.preference-field :deep(.arco-radio-group) {
  background: var(--app-surface-muted);
  border: 1px solid var(--app-border);
}

.preference-field :deep(.arco-radio-button),
.preference-field :deep(.arco-radio-button-content),
.preference-field :deep(.arco-radio-button-inner) {
  color: var(--app-text-muted);
}

.preference-field :deep(.arco-radio-button-checked .arco-radio-button-content),
.preference-field :deep(.arco-radio-button-checked .arco-radio-button-inner) {
  color: var(--app-text);
}

.theme-option {
  display: flex;
  align-items: center;
  gap: 8px;
}

.theme-option-swatches {
  display: flex;
  overflow: hidden;
  width: 34px;
  height: 14px;
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
}

.theme-option-swatch {
  flex: 1;
}
</style>
