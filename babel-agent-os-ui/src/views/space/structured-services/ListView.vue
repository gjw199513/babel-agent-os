<template>
  <a-spin :loading="loading" class="workbench-list-content scrollbar-w-none" @scroll="handleScroll">
    <WorkbenchListToolbar
      ref="toolbarRef"
      v-model="selectedCategoryId"
      asset-type="structured_service"
      :assets="structuredServices.map((item) => ({ id: item.id, name: item.name }))"
      route-search
      :empty="visibleStructuredServices.length === 0"
      @filter="setCategoryFilter"
    />
    <!-- 底部结构化服务列表 -->
    <a-row class="workbench-list-grid flex-1" :gutter="[20, 20]">
      <!-- 有数据的UI状态 -->
      <a-col v-for="assistant in visibleStructuredServices" :key="assistant.id" :span="6">
        <WorkbenchAssetCard
          :name="assistant.name"
          :image="assistant.icon"
          :description="assistant.description || t('space.noDescription')"
          :meta="`${t('space.linkedWorkflow')} · ${getWorkflowName(assistant.workflow_id)}`"
          :status="assistant.status === 'active' ? '启用' : assistant.status"
          :status-color="assistant.status === 'active' ? 'green' : 'blue'"
          open-mode="new-tab"
          @open="openStructuredServiceInNewTab(assistant.id)"
        >
          <template #actions>
            <a-dropdown position="br">
              <a-button type="text" size="small" class="rounded-lg !text-gray-700" @click.stop>
                <template #icon><icon-more /></template>
              </a-button>
              <template #content>
                <a-doption @click="openStructuredAnalysisInNewTab(assistant.id)">{{ t('space.analysis') }}</a-doption>
                <a-doption @click="() => { updateStructuredServiceId = assistant.id; createOrUpdateStructuredServiceModalVisible = true }">
                  {{ t('space.editStructuredService') }}
                </a-doption>
                <a-doption class="text-red-700" @click="() => handleDeleteStructuredServiceWithConfirm(assistant.id)">
                  {{ t('common.delete') }}
                </a-doption>
              </template>
            </a-dropdown>
          </template>
          <template #footer>
            <div class="flex min-w-0 items-center gap-1.5">
              <a-avatar :size="18" class="bg-blue-700"><icon-user /></a-avatar>
              <span class="truncate">
                {{ accountStore.account.name }} · {{ t('space.recentEdit') }}
                {{ moment(Number(assistant.created_at) * 1000).format('MM-DD HH:mm') }}
              </span>
            </div>
          </template>
        </WorkbenchAssetCard>
      </a-col>
      <a-col v-if="selectedCategoryId" :span="6">
        <WorkbenchAddCard title="添加结构化服务" @click="toolbarRef?.openCategoryContentPicker()" />
      </a-col>
      <!-- 没数据的UI状态 -->
      <a-col v-if="visibleStructuredServices.length === 0 && !selectedCategoryId" :span="24">
        <a-empty :description="t('space.emptyStructuredServices')" class="h-[400px] flex flex-col items-center justify-center" />
      </a-col>
    </a-row>
    <!-- 加载器 -->
    <a-row v-if="pagination && pagination.total > pagination.size && (loading || pagination.page * pagination.size >= pagination.total)">
      <!-- 加载数据中 -->
      <a-col v-if="loading" :span="24" align="center">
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
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'
import { openRouteInNewTab } from '@/utils/open-in-new-tab'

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
const selectedCategoryId = ref('')
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const categoryAssetIds = ref<string[] | null>(null)
const visibleStructuredServices = computed(() => categoryAssetIds.value === null ? structuredServices.value : structuredServices.value.filter((item) => categoryAssetIds.value?.includes(item.id)))
const setCategoryFilter = (assetIds: string[] | null) => { categoryAssetIds.value = assetIds }
const openStructuredServiceInNewTab = (id: string) => openRouteInNewTab(router, {
  name: 'space-structuredServices-detail',
  params: { structured_service_id: id },
})
const openStructuredAnalysisInNewTab = (id: string) => openRouteInNewTab(router, {
  name: 'space-structuredServices-analysis',
  params: { structured_service_id: id },
})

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
    if (loading.value || pagination.value.page * pagination.value.size >= pagination.value.total) return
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
