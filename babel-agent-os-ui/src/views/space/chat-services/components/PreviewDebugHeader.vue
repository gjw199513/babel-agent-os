<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
</script>

<template>
  <div class="flex h-[64px] items-center border-b px-4">
    <div class="text-lg text-gray-700">{{ t('chatServiceFiles.previewDebug') }}</div>
  </div>
</template>

<style scoped></style>
