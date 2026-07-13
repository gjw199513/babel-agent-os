<script setup lang="ts">
import moment from 'moment/moment'
import { useCopyChatService, useDeleteChatService, useGetChatServicesWithPage } from '@/hooks/use-chat-service'
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAccountStore } from '@/stores/account'
import CreateOrUpdateChatServiceModal from './components/CreateOrUpdateChatServiceModal.vue'
import { useRoute, useRouter } from 'vue-router'
import { Message } from '@arco-design/web-vue'
import { getWorkbenchPins, toggleWorkbenchPin } from '@/utils/workbench-pins'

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
const pinnedChatServiceIds = ref<string[]>([])

const refreshPinnedState = async () => {
  pinnedChatServiceIds.value = (await getWorkbenchPins())
    .filter((pin) => pin.type === 'chat_service')
    .map((pin) => pin.id)
}

const isPinned = (id: string) => pinnedChatServiceIds.value.includes(id)

const openChatServiceDetail = (id: string) => {
  router.push({
    name: 'space-chat-services-detail',
    params: { chat_service_id: id },
  })
}

const handleTogglePin = async (app: (typeof chatServices.value)[number]) => {
  const pinned = await toggleWorkbenchPin({
    type: 'chat_service',
    id: app.id,
    name: app.name,
    description: app.description.trim() === '' ? app.preset_prompt : app.description,
    icon: app.icon,
    status: app.status,
    href: `/space/chat-services/${app.id}`,
    meta: app.status === 'published' ? '已发布' : '草稿',
    updatedAt: app.updated_at,
  })
  await refreshPinnedState()
  Message.success(pinned ? '已钉到首页' : '已从首页取消钉选')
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
    refreshPinnedState(),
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
    class="block h-full w-full scrollbar-w-none overflow-scroll"
    @scroll="handleScroll"
  >
    <!-- 底部对话式服务列表 -->
    <a-row :gutter="[20, 20]" class="flex-1">
      <!-- 有数据的UI状态 -->
      <a-col v-for="app in chatServices" :key="app.id" :span="6">
        <a-card hoverable class="cursor-pointer rounded-lg" @click="openChatServiceDetail(app.id)">
          <!-- 顶部对话式服务名称 -->
          <div class="flex items-center gap-3 mb-3">
            <!-- 左侧图标 -->
            <a-avatar :size="40" shape="square" :image-url="app.icon" />
            <!-- 右侧ChatService信息 -->
            <div class="flex flex-1 justify-between">
              <div class="flex flex-col">
                <router-link
                  :to="{
                    name: 'space-chat-services-detail',
                    params: { chat_service_id: app.id },
                  }"
                  class="text-base text-gray-900 font-bold"
                  @click.stop
                >
                  {{ app.name }}
                  <icon-check-circle-fill
                    v-if="app.status === 'published'"
                    class="text-green-700"
                  />
                </router-link>
                <div class="text-xs text-gray-500 line-clamp-1">
                  {{
                    app.model_config.runtime_config_id
                      ? `${app.model_config.display_name || '运行配置'} · ${app.model_config.model || '未填写模型 ID'}`
                      : `${app.model_config.provider || '模型'} · ${app.model_config.model || '-'}`
                  }}
                </div>
              </div>
              <a-button
                type="text"
                size="small"
                class="rounded-lg !text-gray-700"
                @click.stop="handleTogglePin(app)"
              >
                <template #icon>
                  <icon-star-fill v-if="isPinned(app.id)" />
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
                  <a-doption @click.stop="async () => await handleCopyChatService(app.id)">{{ t('space.copyChatService') }}</a-doption>
                  <a-doption
                    class="text-red-700"
                    @click.stop="
                      () =>
                        handleDeleteChatService(
                          app.id,
                          async () => await loadChatServices(true, String(route.query?.search_word ?? '')),
                        )
                    "
                  >
                    {{ t('common.delete') }}
                  </a-doption>
                </template>
              </a-dropdown>
            </div>
          </div>
          <!-- ChatService的描述信息 -->
          <div class="leading-[18px] text-gray-500 h-[72px] line-clamp-4 mb-2 break-all">
            {{ app.description.trim() === '' ? app.preset_prompt : app.description }}
          </div>
          <!-- 对话式服务的归属者信息 -->
          <div class="flex items-center gap-1.5">
            <a-avatar :size="18" class="bg-blue-700">
              <icon-user />
            </a-avatar>
            <div class="text-xs text-gray-400">
              {{ accountStore.account.name }} · {{ t('space.recentEdit') }}
              {{ moment(app.created_at * 1000).format('MM-DD HH:mm') }}
            </div>
          </div>
        </a-card>
      </a-col>
      <!-- 没数据的UI状态 -->
      <a-col v-if="chatServices.length === 0" :span="24">
        <a-empty
          :description="t('space.emptyChatServices')"
          class="h-[400px] flex flex-col items-center justify-center"
        />
      </a-col>
    </a-row>
    <!-- 加载器 -->
    <a-row v-if="paginator.total_page >= 2">
      <!-- 加载数据中 -->
      <a-col v-if="paginator.current_page <= paginator.total_page" :span="24" align="center">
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
