<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Message } from '@arco-design/web-vue'
import { useRouter } from 'vue-router'
import {
  createMultiAgentOrchestrationFromTemplate,
  getMultiAgentTemplates,
} from '@/services/workflow'
import type { MultiAgentTemplate } from '@/models/workflow'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchListHeader from '@/components/workbench/WorkbenchListHeader.vue'
import WorkbenchListCategoryChips from '@/components/workbench/WorkbenchListCategoryChips.vue'

const { t } = useI18n()
const router = useRouter()
const loading = ref(false)
const creatingMode = ref('')
const category = ref('all')
const search_word = ref('')
const templates = ref<MultiAgentTemplate[]>([])

const modeMeta = computed<Record<string, { label: string; color: string; iconClass: string }>>(
  () => ({
    workflow: { label: '流水线', color: 'arcoblue', iconClass: 'bg-blue-600' },
    supervisor: { label: '主管调度', color: 'green', iconClass: 'bg-emerald-600' },
    hierarchical: { label: '分层协作', color: 'purple', iconClass: 'bg-violet-600' },
  }),
)

const categories = computed(() =>
  Object.entries(modeMeta.value).map(([mode, meta]) => ({
    category: mode,
    name: meta.label,
  })),
)

const filterTemplates = computed(() => {
  return templates.value.filter((item) => {
    const matchCategory = category.value === 'all' || item.mode === category.value
    const matchSearchWord =
      search_word.value === '' || item.name.toLowerCase().includes(search_word.value.toLowerCase())
    return matchCategory && matchSearchWord
  })
})

const loadTemplates = async () => {
  try {
    loading.value = true
    const resp = await getMultiAgentTemplates()
    templates.value = resp.data
  } finally {
    loading.value = false
  }
}

const createFromTemplate = async (template: MultiAgentTemplate) => {
  try {
    creatingMode.value = template.mode
    const response = await createMultiAgentOrchestrationFromTemplate(template.mode, { name: template.name })
    Message.success('多 Agent 编排已创建')
    const { href } = router.resolve({
      name: 'space-agent-orchestration-detail',
      params: { orchestration_id: response.data.id },
    })
    window.open(href, '_blank', 'noopener,noreferrer')
  } finally {
    creatingMode.value = ''
  }
}

onMounted(loadTemplates)
</script>

<template>
  <a-spin
    :loading="loading"
    class="workbench-list-content scrollbar-w-none"
  >
    <div class="workbench-list-layout">
      <div class="workbench-list-layout__header">
        <WorkbenchListHeader :title="t('store.multiAgentStore')" :eyebrow="t('nav.square')" icon="icon-mind-mapping" />
      </div>
      <div class="workbench-list-layout__content">
        <WorkbenchListToolbar
          asset-type="store-multi-agent"
          :assets="[]"
          :search-value="search_word"
          :search-placeholder="t('store.searchMultiAgentTemplate')"
          @update:search-value="search_word = $event"
        >
          <template #categories>
            <WorkbenchListCategoryChips
              :items="categories.map((item) => ({ id: item.category, name: item.name }))"
              :model-value="category"
              @update:model-value="category = $event"
            />
          </template>
        </WorkbenchListToolbar>

        <a-row class="workbench-list-grid" :gutter="[20, 20]">
        <a-col v-for="template in filterTemplates" :key="template.mode" :span="6">
          <WorkbenchAssetCard
            :name="template.name"
            :description="template.description"
            :meta="`${modeMeta[template.mode]?.label || template.mode} · ${template.agent_count} 个 Agent`"
          >
            <template #actions>
              <a-dropdown position="br">
                <a-button type="text" size="small" class="rounded-lg !text-gray-700" @click.stop>
                  <template #icon><icon-more /></template>
                </a-button>
                <template #content>
                  <a-doption @click="() => createFromTemplate(template)">
                    {{ t('store.createOrchestration') }}
                  </a-doption>
                </template>
              </a-dropdown>
            </template>
            <template #footer>
              <div class="flex min-w-0 items-center gap-1.5">
                <a-avatar :size="18" class="bg-teal-600"><icon-user /></a-avatar>
                <span class="truncate">{{ t('common.productName') }} · AgentOS · {{ template.agent_count }} 个 Agent</span>
              </div>
            </template>
            <template #footer-action>
              <a-button
                type="primary"
                size="small"
                class="shrink-0 rounded-lg"
                :loading="creatingMode === template.mode"
                @click.stop="() => createFromTemplate(template)"
              >
                <template #icon><icon-plus /></template>
                {{ t('store.createOrchestration') }}
              </a-button>
            </template>
          </WorkbenchAssetCard>
        </a-col>
        <a-col v-if="filterTemplates.length === 0" :span="24">
          <a-empty
            :description="t('store.emptyMultiAgentTemplates')"
            class="h-[400px] flex flex-col items-center justify-center"
          />
        </a-col>
        </a-row>
      </div>
    </div>
  </a-spin>
</template>

<style scoped></style>
