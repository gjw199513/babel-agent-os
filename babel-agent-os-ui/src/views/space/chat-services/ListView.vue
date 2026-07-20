<script setup lang="ts">
import moment from 'moment/moment'
import { useCopyChatService, useDeleteChatService, useGetChatServicesWithPage } from '@/hooks/use-chat-service'
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAccountStore } from '@/stores/account'
import CreateOrUpdateChatServiceModal from './components/CreateOrUpdateChatServiceModal.vue'
import { useRoute, useRouter } from 'vue-router'
import { computed } from 'vue'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'
import { openRouteInNewTab } from '@/utils/open-in-new-tab'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'

// 1.定义页面所需数据
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const props = defineProps({
  createType: { type: String, default: '' },
})
const emits = defineEmits(['update:create-type'])
const createOrUpdateChatServiceModalVisible = ref(false)
const updateChatServiceId = ref('')
const accountStore = useAccountStore()
const { handleCopyChatService } = useCopyChatService()
const { loading: getChatServicesWithPageLoading, chatServices, paginator, loadChatServices } = useGetChatServicesWithPage()
const { handleDeleteChatService } = useDeleteChatService()
const selectedCategoryId = ref('')
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const categoryAssetIds = ref<string[] | null>(null)
const visibleChatServices = computed(() => categoryAssetIds.value === null ? chatServices.value : chatServices.value.filter((item) => categoryAssetIds.value?.includes(item.id)))
const setCategoryFilter = (assetIds: string[] | null) => { categoryAssetIds.value = assetIds }

const openChatServiceDetail = (id: string) => {
  openRouteInNewTab(router, {
    name: 'space-chat-services-detail',
    params: { chat_service_id: id },
  })
}

// 2.定义滚动数据分页处理器
const handleScroll = async (event: UIEvent) => {
  // 1.获取滚动距离、可滚动的最大距离、客户端/浏览器窗口的高度
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement

  // 2.判断是否滑动到底部
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (getChatServicesWithPageLoading.value) return
    await loadChatServices(false, String(route.query?.search_word ?? ''))
  }
}

// 页面DOM加载完毕后执行
onMounted(async () => {
  // 初始化chatServices数据
  await Promise.all([
    loadChatServices(true, String(route.query?.search_word ?? '')),
  ])
})

watch(
  () => props.createType,
  (newValue) => {
    if (newValue === 'app') {
      updateChatServiceId.value = ''
      createOrUpdateChatServiceModalVisible.value = true
      emits('update:create-type', '')
    }
  },
)

watch(
  () => route.query?.search_word,
  (newValue) => loadChatServices(true, String(newValue)),
)

watch(
  () => route.query?.create_type,
  (newValue) => {
    if (newValue === 'app') {
      updateChatServiceId.value = ''
      createOrUpdateChatServiceModalVisible.value = true
    }
  },
  { immediate: true },
)
</script>

<template>
  <a-spin
    :loading="getChatServicesWithPageLoading"
    class="workbench-list-content scrollbar-w-none"
    @scroll="handleScroll"
  >
    <WorkbenchListToolbar
      ref="toolbarRef"
      v-model="selectedCategoryId"
      asset-type="chat_service"
      :assets="chatServices.map((item) => ({ id: item.id, name: item.name }))"
      route-search
      :empty="visibleChatServices.length === 0"
      @filter="setCategoryFilter"
    />
    <!-- 底部对话式服务列表 -->
    <a-row class="workbench-list-grid flex-1" :gutter="[20, 20]">
      <!-- 有数据的UI状态 -->
      <a-col v-for="app in visibleChatServices" :key="app.id" :span="6">
        <WorkbenchAssetCard
          :name="app.name"
          :image="app.icon"
          :description="app.description.trim() === '' ? app.preset_prompt : app.description"
          :meta="app.model_config.runtime_config_id ? `${app.model_config.display_name || '运行配置'} · ${app.model_config.model || '未填写模型 ID'}` : `${app.model_config.provider || '模型'} · ${app.model_config.model || '-'}`"
          :status="app.status === 'published' ? '已发布' : '草稿'"
          :status-color="app.status === 'published' ? 'green' : 'blue'"
          open-mode="new-tab"
          @open="openChatServiceDetail(app.id)"
        >
          <template #actions>
              <a-dropdown position="br">
                <a-button type="text" size="small" class="rounded-lg !text-gray-700" @click.stop>
                  <template #icon><icon-more /></template>
                </a-button>
                <template #content>
                  <a-doption @click.stop="async () => await handleCopyChatService(app.id)">{{ t('space.copyChatService') }}</a-doption>
                  <a-doption class="text-red-700" @click.stop="() => handleDeleteChatService(app.id, async () => await loadChatServices(true, String(route.query?.search_word ?? '')))" >
                    {{ t('common.delete') }}
                  </a-doption>
                </template>
              </a-dropdown>
          </template>
          <template #footer>
            <a-avatar :size="18" class="bg-blue-700"><icon-user /></a-avatar>
            <div class="text-xs text-gray-400">
              {{ accountStore.account.name }} · {{ t('space.recentEdit') }}
              {{ moment(app.created_at * 1000).format('MM-DD HH:mm') }}
            </div>
          </template>
        </WorkbenchAssetCard>
      </a-col>
      <a-col v-if="selectedCategoryId" :span="6">
        <WorkbenchAddCard title="添加对话式服务" @click="toolbarRef?.openCategoryContentPicker()" />
      </a-col>
      <!-- 没数据的UI状态 -->
      <a-col v-if="visibleChatServices.length === 0 && !selectedCategoryId" :span="24">
        <a-empty
          :description="t('space.emptyChatServices')"
          class="h-[400px] flex flex-col items-center justify-center"
        />
      </a-col>
    </a-row>
    <!-- 加载器 -->
    <a-row v-if="paginator.total_page >= 2 && (getChatServicesWithPageLoading || paginator.current_page > paginator.total_page)">
      <!-- 加载数据中 -->
      <a-col v-if="getChatServicesWithPageLoading" :span="24" align="center">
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
    <!-- 新建/修改模态窗 -->
    <create-or-update-chat-service-modal
      v-model:visible="createOrUpdateChatServiceModalVisible"
      v-model:chat_service_id="updateChatServiceId"
      :callback="() => loadChatServices(true, String(route.query?.search_word ?? ''))"
    />
  </a-spin>
</template>

<style scoped></style>
