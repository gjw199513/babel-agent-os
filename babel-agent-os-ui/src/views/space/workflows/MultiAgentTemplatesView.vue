<script setup lang="ts">
import moment from 'moment/moment'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAccountStore } from '@/stores/account'
import { useRoute, useRouter } from 'vue-router'
import { Message, Modal } from '@arco-design/web-vue'
import { deleteMultiAgentOrchestration, getMultiAgentOrchestrations } from '@/services/workflow'
import type { MultiAgentOrchestration } from '@/models/workflow'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const accountStore = useAccountStore()
const loading = ref(false)
const orchestrations = ref<MultiAgentOrchestration[]>([])
const selectedCategoryId = ref('')
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const categoryAssetIds = ref<string[] | null>(null)
const paginator = ref({
  current_page: 1,
  page_size: 20,
  total_page: 0,
  total_record: 0,
})

const modeMeta: Record<string, { label: string; iconClass: string }> = {
  workflow: { label: '流水线', iconClass: 'bg-blue-600' },
  supervisor: { label: '主管调度', iconClass: 'bg-emerald-600' },
  hierarchical: { label: '分层协作', iconClass: 'bg-violet-600' },
}

const visibleOrchestrations = computed(() => {
  if (categoryAssetIds.value === null) return orchestrations.value
  return orchestrations.value.filter((item) => categoryAssetIds.value?.includes(item.id))
})

const setCategoryFilter = (assetIds: string[] | null) => {
  categoryAssetIds.value = assetIds
}

const loadOrchestrations = async (search_word = '', init = false) => {
  if (init) {
    paginator.value = {
      current_page: 1,
      page_size: 20,
      total_page: 0,
      total_record: 0,
    }
  } else if (paginator.value.current_page > paginator.value.total_page) {
    return
  }

  try {
    loading.value = true
    const resp = await getMultiAgentOrchestrations({
      current_page: paginator.value.current_page,
      page_size: paginator.value.page_size,
      search_word,
    })
    const data = resp.data
    paginator.value = data.paginator
    if (paginator.value.current_page <= paginator.value.total_page) {
      paginator.value.current_page += 1
    }
    if (init) {
      orchestrations.value = data.list
    } else {
      orchestrations.value.push(...data.list)
    }
  } finally {
    loading.value = false
  }
}

const handleScroll = async (event: UIEvent) => {
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (loading.value) return
    await loadOrchestrations(String(route.query?.search_word ?? ''))
  }
}

const openOrchestrationInNewTab = (orchestration: MultiAgentOrchestration) => {
  const { href } = router.resolve({
    name: 'space-agent-orchestration-detail',
    params: { orchestration_id: orchestration.id },
  })
  window.open(href, '_blank', 'noopener,noreferrer')
}

const handleDeleteOrchestration = (orchestration: MultiAgentOrchestration) => {
  Modal.warning({
    title: '要删除该多 Agent 编排吗?',
    content: '删除后该编排草稿会从列表移除，后续需要重新从模板创建。',
    hideCancel: false,
    onOk: async () => {
      const resp = await deleteMultiAgentOrchestration(orchestration.id)
      Message.success(resp.message)
      await loadOrchestrations(String(route.query?.search_word ?? ''), true)
    },
  })
}

onMounted(async () => {
  await loadOrchestrations(String(route.query?.search_word ?? ''), true)
})

watch(
  () => route.query?.search_word,
  async () => await loadOrchestrations(String(route.query?.search_word ?? ''), true),
)
</script>

<template>
  <a-spin
    :loading="loading"
    class="block h-full w-full scrollbar-w-none overflow-scroll"
    @scroll="handleScroll"
  >
    <WorkbenchListToolbar
      ref="toolbarRef"
      v-model="selectedCategoryId"
      asset-type="multi_agent"
      :assets="orchestrations.map((item) => ({ id: item.id, name: item.name }))"
      route-search
      :empty="visibleOrchestrations.length === 0"
      @filter="setCategoryFilter"
    />
    <a-row class="workbench-list-grid flex-1" :gutter="[20, 20]">
      <a-col v-for="orchestration in visibleOrchestrations" :key="orchestration.id" :span="6">
        <WorkbenchAssetCard
          :name="orchestration.name"
          :image="orchestration.icon"
          :description="orchestration.description"
          :meta="`${modeMeta[orchestration.mode]?.label || orchestration.mode} · ${orchestration.agent_count} 个 Agent`"
          :status="orchestration.status === 'published' ? '已发布' : '草稿'"
          :status-color="orchestration.status === 'published' ? 'green' : 'blue'"
          open-mode="new-tab"
          @open="openOrchestrationInNewTab(orchestration)"
        >
          <template #actions>
              <a-dropdown position="br">
                <a-button type="text" size="small" class="rounded-lg !text-gray-700" @click.stop>
                  <template #icon>
                    <icon-more />
                  </template>
                </a-button>
                <template #content>
                  <a-doption
                    class="text-red-700"
                    @click="() => handleDeleteOrchestration(orchestration)"
                  >
                    {{ t('common.delete') }}
                  </a-doption>
                </template>
              </a-dropdown>
          </template>
          <template #footer>
            <a-avatar :size="18" class="bg-blue-700">
              <icon-user />
            </a-avatar>
            <div class="text-xs text-gray-400">
              {{ accountStore.account.name }} · {{ t('space.recentEdit') }}
              {{ moment(orchestration.updated_at * 1000).format('MM-DD HH:mm') }}
            </div>
          </template>
        </WorkbenchAssetCard>
      </a-col>

      <a-col v-if="selectedCategoryId" :span="6">
        <WorkbenchAddCard title="添加多 Agent 编排" @click="toolbarRef?.openCategoryContentPicker()" />
      </a-col>

      <a-col v-if="visibleOrchestrations.length === 0 && !selectedCategoryId" :span="24">
        <a-empty
          description="没有可用的多 Agent 编排"
          class="h-[400px] flex flex-col items-center justify-center"
        >
          <template #extra>
            <a-button
              type="primary"
              class="rounded-lg"
              @click="router.push({ name: 'store-multi-agent-list' })"
            >
              <template #icon>
                <icon-plus />
              </template>
              从模板创建
            </a-button>
          </template>
        </a-empty>
      </a-col>
    </a-row>

    <a-row v-if="paginator.total_page >= 2 && (loading || paginator.current_page > paginator.total_page)">
      <a-col v-if="loading" :span="24" align="center">
        <a-space class="my-4">
          <a-spin />
          <div class="text-gray-400">{{ t('common.loading') }}</div>
        </a-space>
      </a-col>
      <a-col v-else :span="24" align="center">
        <div class="text-gray-400 my-4">{{ t('common.loadedAll') }}</div>
      </a-col>
    </a-row>
  </a-spin>
</template>

<style scoped></style>
