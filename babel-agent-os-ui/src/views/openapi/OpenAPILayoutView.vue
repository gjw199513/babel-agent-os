<script setup lang="ts">
import { useRoute } from 'vue-router'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'

const route = useRoute()
const { t } = useI18n()
const create_api_key = ref(false)
</script>

<template>
  <div class="workbench-list-layout">
    <div class="workbench-list-layout__header">
      <WorkbenchListHeader
        :title="t('openapi.title')"
        :description="t('openapi.subtitle')"
        :eyebrow="t('nav.integrations')"
        icon="icon-user"
      >
        <template #actions>
          <a-button
            v-if="route.path.startsWith('/openapi/api-keys')"
            type="primary"
            class="rounded-lg"
            @click="create_api_key = true"
          >
            {{ t('openapi.addApiKey') }}
          </a-button>
        </template>
      </WorkbenchListHeader>
    </div>
    <div class="workbench-list-layout__content">
      <div class="workbench-list-toolbar">
        <div class="flex items-center gap-2">
          <router-link
            to="/openapi"
            class="rounded-lg text-gray-700 px-3 h-8 leading-8 hover:bg-gray-200 transition-all"
            exact-active-class="bg-gray-100"
          >
            {{ t('openapi.quickStart') }}
          </router-link>
          <router-link
            to="/openapi/api-keys"
            class="rounded-lg text-gray-700 px-3 h-8 leading-8 hover:bg-gray-200 transition-all"
            active-class="bg-gray-100"
          >
            {{ t('openapi.apiKeys') }}
          </router-link>
        </div>
      </div>
      <router-view v-model:create_api_key="create_api_key" />
    </div>
  </div>
</template>

<style scoped></style>
