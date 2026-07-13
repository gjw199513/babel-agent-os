<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import zhCN from '@arco-design/web-vue/es/locale/lang/zh-cn'
import enUS from '@arco-design/web-vue/es/locale/lang/en-us'
import { usePreferenceStore } from '@/stores/preference'

const preferenceStore = usePreferenceStore()
const arcoLocale = computed(() => (preferenceStore.locale === 'en-US' ? enUS : zhCN))

onMounted(() => {
  preferenceStore.initializePreferences()
})

watch(
  () => preferenceStore.themeId,
  () => preferenceStore.setTheme(preferenceStore.themeId),
)
</script>

<template>
  <a-config-provider :locale="arcoLocale">
    <router-view />
  </a-config-provider>
</template>

<style></style>
