<template>
  <a-spin :loading="loading" class="block h-full w-full scrollbar-w-none overflow-scroll" @scroll="handleScroll">
    <!-- 底部结构化服务列表 -->
    <a-row :gutter="[20, 20]" class="flex-1">
      <!-- 有数据的UI状态 -->
      <a-col v-for="assistant in structuredServices" :key="assistant.id" :span="6">
        <a-card hoverable class="cursor-pointer rounded-lg"
          @click="() => router.push({ name: 'space-structuredServices-detail', params: { structured_service_id: assistant.id } })">
          <!-- 顶部结构化服务名称 -->
          <div class="flex items-center gap-3 mb-3">
            <!-- 左侧图标 -->
            <a-avatar :size="40" shape="square" :image-url="assistant.icon">
              <icon-robot />
            </a-avatar>
            <!-- 右侧结构化服务信息 -->
            <div class="flex flex-1 justify-between">
              <div class="flex flex-col">
                <div class="text-base text-gray-900 font-bold cursor-pointer">
                  {{ assistant.name }}
                  <icon-check-circle-fill v-if="assistant.status === 'active'" class="text-green-700" />
                </div>
                <div class="text-xs text-gray-500 line-clamp-1">
                  {{ t('space.linkedWorkflow') }} · {{ getWorkflowName(assistant.workflow_id) }}
                </div>
              </div>
              <a-button
                type="text"
                size="small"
                class="rounded-lg !text-gray-700"
                @click.stop="handleTogglePin(assistant)"
              >
                <template #icon>
                  <icon-star-fill v-if="isPinned(assistant.id)" />
                  <icon-star v-else />
                </template>
              </a-button>
              <!-- 操作按钮 -->
              <a-dropdown position="br">
                <a-button type="text" size="small" class="rounded-lg !text-gray-700" @click.stop>
                  <template #icon>
                    <icon-more />
                  </template>
                </a-button>
                <template #content>
                  <a-doption
                    @click="() => router.push({ name: 'space-structuredServices-analysis', params: { structured_service_id: assistant.id } })">
                    {{ t('space.analysis') }}
                  </a-doption>
                  <a-doption @click="
                    () => {
                      updateStructuredServiceId = assistant.id
                      createOrUpdateStructuredServiceModalVisible = true
                    }
                  ">
                    {{ t('space.editStructuredService') }}
                  </a-doption>
                  <a-doption class="text-red-700" @click="() => handleDeleteStructuredServiceWithConfirm(assistant.id)">
                    {{ t('common.delete') }}
                  </a-doption>
                </template>
              </a-dropdown>
            </div>
          </div>
          <!-- 结构化服务的描述信息 -->
          <div class="leading-[18px] text-gray-500 h-[72px] line-clamp-4 mb-2 break-all">
            {{ assistant.description || t('space.noDescription') }}
          </div>
          <!-- 结构化服务的归属者信息 -->
          <div class="flex items-center gap-1.5">
            <a-avatar :size="18" class="bg-blue-700">
              <icon-user />
            </a-avatar>
            <div class="text-xs text-gray-400">
              {{ accountStore.account.name }} · {{ t('space.recentEdit') }}
              {{ moment(Number(assistant.created_at) * 1000).format('MM-DD HH:mm') }}
            </div>
          </div>
        </a-card>
      </a-col>
      <!-- 没数据的UI状态 -->
      <a-col v-if="structuredServices.length === 0" :span="24">
        <a-empty :description="t('space.emptyStructuredServices')" class="h-[400px] flex flex-col items-center justify-center" />
      </a-col>
    </a-row>
    <!-- 加载器 -->
    <a-row v-if="pagination && pagination.total > pagination.size">
      <!-- 加载数据中 -->
      <a-col v-if="pagination && pagination.page * pagination.size < pagination.total" :span="24" align="center">
        <a-space class="my-4">
          <a-spin />
          <div class="text-gray-400">{{ t('common.loading') }}</div>
        </a-space>
      </a-col>
      <!-- 数据加载完成 -->
      <a-col v-else :span="24" align="center">
        <div class="text-gray-400 my-4">{{ t('common.loadedAll') }}</div>
      </a-col>
    </a-row>

    <!-- 创建/编辑结构化服务弹窗 -->
    <create-or-update-structured-service-modal v-model:visible="createOrUpdateStructuredServiceModalVisible"
      v-model:structured_service_id="updateStructuredServiceId" :callback="() => fetchStructuredServices({
        page: 1,
        size: pagination.size,
        search_word: String(route.query?.search_word ?? '')
      })" />
  </a-spin>
</template>

<script setup lang="ts">
import moment from 'moment/moment'
import { onMounted, ref, watch, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Message, Modal } from '@arco-design/web-vue'
import { useGetStructuredServices, useDeleteStructuredService } from '@/hooks/use-structured-service'
import { useWorkflow } from '@/hooks/use-workflow'
import { useAccountStore } from '@/stores/account'
import CreateOrUpdateStructuredServiceModal from './components/CreateOrUpdateStructuredServiceModal.vue'
import { getWorkbenchPins, toggleWorkbenchPin } from '@/utils/workbench-pins'

// 1.定义页面所需数据
const route = useRoute()
const router = useRouter()
const { t } = useI18n()
const props = defineProps({
  createType: { type: String, default: '' },
})
const emits = defineEmits(['update:create-type'])
const accountStore = useAccountStore()
const { structuredServices, loading, pagination, fetchStructuredServices } = useGetStructuredServices()
const { handleDeleteStructuredService } = useDeleteStructuredService()
const { workflows, fetchWorkflows } = useWorkflow()
const createOrUpdateStructuredServiceModalVisible = ref(false)
const updateStructuredServiceId = ref('')
const pinnedStructuredServiceIds = ref<string[]>([])

const refreshPinnedState = async () => {
  pinnedStructuredServiceIds.value = (await getWorkbenchPins())
    .filter((pin) => pin.type === 'structured_service')
    .map((pin) => pin.id)
}

const isPinned = (id: string) => pinnedStructuredServiceIds.value.includes(id)

const handleTogglePin = async (assistant: (typeof structuredServices.value)[number]) => {
  const pinned = await toggleWorkbenchPin({
    type: 'structured_service',
    id: assistant.id,
    name: assistant.name,
    description: assistant.description || '',
    icon: assistant.icon,
    status: assistant.status,
    href: `/space/structured-services/${assistant.id}`,
    meta: assistant.workflow_id ? `${t('space.linkedWorkflow')} · ${getWorkflowName(assistant.workflow_id)}` : t('space.unlinked'),
    updatedAt: Number(assistant.updated_at),
  })
  await refreshPinnedState()
  Message.success(pinned ? '已钉到首页' : '已从首页取消钉选')
}

// 处理删除结构化服务
const handleDeleteStructuredServiceWithConfirm = (id: string) => {
  Modal.confirm({
    title: t('space.deleteStructuredServiceTitle'),
    content: t('space.deleteStructuredServiceContent'),
    okButtonProps: { status: 'danger' },
    onOk: async () => {
      try {
        await handleDeleteStructuredService(id)
        // 重新加载结构化服务列表
        fetchStructuredServices({
          page: 1,
          size: pagination.value.size,
          search_word: String(route.query?.search_word ?? '')
        })
      } catch (error) {
        Message.error(t('space.deleteFailed'))
      }
    }
  })
}

// 获取工作流名称的方法
const getWorkflowName = (workflowId: string) => {
  if (!workflowId) return t('space.unlinked')
  const workflow = workflows.value.find((w) => w.id === workflowId)
  return workflow ? workflow.name : workflowId
}

// 2.定义滚动数据分页处理器
const handleScroll = async (event: UIEvent) => {
  // 1.获取滚动距离、可滚动的最大距离、客户端/浏览器窗口的高度
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement

  // 2.判断是否滑动到底部
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (loading.value) return
    await fetchStructuredServices({
      page: pagination.value.page + 1,
      size: pagination.value.size,
      search_word: String(route.query?.search_word ?? '')
    })
  }
}

// 页面DOM加载完毕后执行
onMounted(async () => {
  // 加载工作流列表
  await fetchWorkflows({ status: 'published' })

  // 初始化结构化服务数据
  await Promise.all([
    fetchStructuredServices({
      page: 1,
      size: 20,
      search_word: String(route.query?.search_word ?? '')
    }),
    refreshPinnedState(),
  ])
})

watch(
  () => props.createType,
  (newValue) => {
    if (newValue === 'assistant') {
      updateStructuredServiceId.value = ''
      createOrUpdateStructuredServiceModalVisible.value = true
      emits('update:create-type', '')
    }
  },
)

watch(
  () => route.query?.search_word,
  async (newValue) => {
    await fetchStructuredServices({
      page: 1,
      size: pagination.value.size,
      search_word: String(newValue ?? '')
    })
  },
)
</script>

<style scoped></style>
