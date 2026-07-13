<script setup lang="ts">
import CodeHighLight from '@/components/CodeHighLight.vue'
import {
  blockApiOutput,
  blockApiShell,
  streamApiOutput,
  streamApiShell,
} from '@/views/openapi/quick-start'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <div class="pb-6">
    <div class="bg-white p-6 rounded-lg h-[calc(100vh-160px)] overflow-scroll scrollbar-w-none">
      <h2 class="text-base text-gray-700 font-bold mb-4">{{ t('openapi.overview') }}</h2>
      <p class="text-gray-700 mb-4">
        {{ t('openapi.overviewBody') }}
      </p>
      <h2 class="text-base text-gray-900 font-bold mb-4">{{ t('openapi.preparation') }}</h2>
      <p class="text-gray-700 mb-4">
        {{ t('openapi.preparationBody') }}
      </p>
      <h2 class="text-base text-gray-900 font-bold mb-4">{{ t('openapi.basicUsage') }}</h2>
      <a-tabs type="text">
        <a-tab-pane key="block" :title="t('openapi.blockChat')">
          <p class="text-gray-700 mb-4">{{ t('openapi.requestCurl') }}</p>
          <code-high-light language="shell">{{ blockApiShell }}</code-high-light>
          <p class="text-gray-700 mb-4">{{ t('openapi.responseExample') }}</p>
          <code-high-light language="json">{{ blockApiOutput }}</code-high-light>
        </a-tab-pane>
        <a-tab-pane key="stream" :title="t('openapi.streamChat')">
          <p class="text-gray-700 mb-4">{{ t('openapi.requestCurl') }}</p>
          <code-high-light language="shell">{{ streamApiShell }}</code-high-light>
          <p class="text-gray-700 mb-4">{{ t('openapi.responseExample') }}</p>
          <code-high-light language="json">{{ streamApiOutput }}</code-high-light>
        </a-tab-pane>
      </a-tabs>
    </div>
  </div>
</template>

<style scoped></style>
