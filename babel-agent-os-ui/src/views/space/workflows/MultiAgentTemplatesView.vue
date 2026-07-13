<script setup lang="ts">
import moment from 'moment/moment'
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAccountStore } from '@/stores/account'
import { useRoute, useRouter } from 'vue-router'
import { Message, Modal } from '@arco-design/web-vue'
import { deleteMultiAgentOrchestration, getMultiAgentOrchestrations } from '@/services/workflow'
import type { MultiAgentOrchestration } from '@/models/workflow'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const accountStore = useAccountStore()
const loading = ref(false)
const orchestrations = ref<MultiAgentOrchestration[]>([])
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

const openOrchestration = async (orchestration: MultiAgentOrchestration) => {
  await router.push({
    name: 'space-agent-orchestration-detail',
    params: { orchestration_id: orchestration.id },
  })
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
    <a-row :gutter="[20, 20]" class="flex-1">
      <a-col v-for="orchestration in orchestrations" :key="orchestration.id" :span="6">
        <a-card
          hoverable
          class="cursor-pointer rounded-lg"
          @click="() => openOrchestration(orchestration)"
        >
          <div class="flex items-center gap-3 mb-3">
            <a-avatar
              :size="40"
              shape="square"
              :image-url="orchestration.icon"
              :class="modeMeta[orchestration.mode]?.iconClass || 'bg-gray-700'"
            >
              <icon-mind-mapping :size="24" />
            </a-avatar>
            <div class="flex flex-1 justify-between">
              <div class="flex min-w-0 flex-col">
                <div class="text-base text-gray-900 font-bold line-clamp-1">
                  {{ orchestration.name }}
                  <icon-check-circle-fill
                    v-if="orchestration.status === 'published'"
                    class="text-green-700"
                  />
                </div>
                <div class="text-xs text-gray-500 line-clamp-1">
                  {{ modeMeta[orchestration.mode]?.label || orchestration.mode }} ·
                  {{ orchestration.agent_count }} 个 Agent
                </div>
              </div>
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
            </div>
          </div>
          <div class="leading-[18px] text-gray-500 h-[72px] line-clamp-4 mb-2 break-all">
            {{ orchestration.description }}
          </div>
          <div class="flex items-center gap-1.5">
            <a-avatar :size="18" class="bg-blue-700">
              <icon-user />
            </a-avatar>
            <div class="text-xs text-gray-400">
              {{ accountStore.account.name }} · {{ t('space.recentEdit') }}
              {{ moment(orchestration.updated_at * 1000).format('MM-DD HH:mm') }}
            </div>
          </div>
        </a-card>
      </a-col>

      <a-col v-if="orchestrations.length === 0" :span="24">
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

    <a-row v-if="paginator.total_page >= 2">
      <a-col v-if="paginator.current_page <= paginator.total_page" :span="24" align="center">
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
