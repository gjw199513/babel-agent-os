<script setup lang="ts">
import moment from 'moment'
import { useRoute } from 'vue-router'
import { useCancelPublish, useCopyChatService, useGetChatService, usePublish } from '@/hooks/use-chat-service'
import { computed, ref, watch } from 'vue'
import PublishHistoryDrawer from '@/views/space/chat-services/components/PublishHistoryDrawer.vue'
import { downloadChatServiceYaml } from '@/services/chat-service'
import { Message, Modal } from '@arco-design/web-vue'
import { useI18n } from 'vue-i18n'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'

const route = useRoute()
const { t } = useI18n()
const publishHistoryDrawerVisible = ref(false)
const { loading, app, loadChatService } = useGetChatService()
const { loading: publishLoading, handlePublish } = usePublish()
const { handleCancelPublish } = useCancelPublish()
const { handleCopyChatService } = useCopyChatService()
const isEditorRoute = computed(() => route.name === 'space-chat-services-detail')
const chatServiceId = computed(() => String(route.params?.chat_service_id || ''))

const showReferenceLockModal = () => {
  const references = (app.value.agent_orchestration_references || [])
    .map((reference: Record<string, any>) => `${reference.orchestration_name} / ${reference.agent_title || reference.agent_key}`)
    .join('、')
  Modal.warning({
    title: t('chatServiceLock.title'),
    content: t('chatServiceLock.content', { references }),
    okText: t('chatServiceLock.copy'),
    cancelText: t('common.cancel'),
    hideCancel: false,
    onOk: async () => {
      await handleCopyChatService(String(route.params?.chat_service_id))
    },
  })
}

const handleGuardedPublish = async () => {
  if (app.value.is_agent_orchestration_locked) {
    showReferenceLockModal()
    return
  }
  const chatServiceId = String(route.params?.chat_service_id)
  await handlePublish(chatServiceId)
  await loadChatService(chatServiceId)
}

const handleGuardedCancelPublish = () => {
  if (app.value.is_agent_orchestration_locked) {
    showReferenceLockModal()
    return
  }
  const chatServiceId = String(route.params?.chat_service_id)
  handleCancelPublish(chatServiceId, async () => await loadChatService(chatServiceId))
}

// 处理导出对话式服务YAML
const handleExportChatServiceYaml = async (chat_service_id: string) => {
  try {
    // 使用下载函数
    await downloadChatServiceYaml(chat_service_id)
  } catch (error) {
    console.error('导出对话式服务YAML失败', error)
    Message.error('导出对话式服务YAML失败')
  }
}

watch(chatServiceId, (id) => {
  if (id) void loadChatService(id)
}, { immediate: true })
</script>

<template>
  <!-- 外层容器 -->
  <div class="min-h-screen flex flex-col h-full overflow-hidden">
    <!-- 顶部导航 -->
    <div
      class="h-[77px] flex-shrink-0 bg-gray-50 p-4 flex items-center justify-between relative border-b"
    >
      <!-- 左侧对话式服务信息 -->
      <div class="flex items-center gap-2">
        <!-- 对话式服务容器 -->
        <div class="flex items-center gap-3">
          <!-- 对话式服务图标 -->
          <WorkbenchAssetVisual :name="app.name" :image="app.icon" :size="40" />
          <!-- 对话式服务信息 -->
          <div class="flex flex-col justify-between h-[40px]">
            <a-skeleton-line v-if="loading" :widths="[100]" />
            <div v-else class="text-gray-700 font-bold">{{ app.name }}</div>
            <div v-if="loading" class="flex items-center gap-2">
              <a-skeleton-line :widths="[60]" :line-height="18" />
              <a-skeleton-line :widths="[60]" :line-height="18" />
              <a-skeleton-line :widths="[60]" :line-height="18" />
            </div>
            <div v-else class="flex items-center gap-2">
              <div class="flex items-center h-[18px] text-xs text-gray-500">
                <icon-user />
                个人空间
              </div>
              <div class="flex items-center h-[18px] text-xs text-gray-500">
                <icon-schedule />
                {{ app.status === 'draft' ? '草稿' : '已发布' }}
              </div>
              <a-tag size="small" class="rounded h-[18px] leading-[18px] bg-gray-200 text-gray-500">
                已自动保存 {{ moment(app.draft_updated_at * 1000).format('HH:mm:ss') }}
              </a-tag>
              <a-popover v-if="app.is_agent_orchestration_locked" position="bottom">
                <a-tag
                  color="orangered"
                  size="small"
                  class="cursor-pointer rounded h-[18px] leading-[18px]"
                  @click="showReferenceLockModal"
                >
                  {{ t('chatServiceLock.tag', { count: app.agent_orchestration_reference_count }) }}
                </a-tag>
                <template #content>
                  <div class="w-72 space-y-2">
                    <div class="text-sm font-semibold">{{ t('chatServiceLock.references') }}</div>
                    <router-link
                      v-for="reference in app.agent_orchestration_references"
                      :key="`${reference.orchestration_id}-${reference.agent_key}`"
                      :to="{ name: 'space-agent-orchestration-detail', params: { orchestration_id: reference.orchestration_id } }"
                      class="block rounded px-2 py-1 text-sm text-blue-600 hover:bg-blue-50"
                    >
                      {{ reference.orchestration_name }} · {{ reference.agent_title || reference.agent_key }}
                    </router-link>
                  </div>
                </template>
              </a-popover>
            </div>
          </div>
        </div>
      </div>
      <!-- 导航菜单 -->
      <div class="absolute left-1/2 -translate-x-1/2">
        <a-space :size="12">
          <router-link
            :to="{ name: 'space-chat-services-detail', params: { chat_service_id: String(route.params?.chat_service_id) } }"
            class="text-base font-bold text-gray-500"
            active-class="!text-blue-700"
          >
            编排
          </router-link>
          <router-link
            :to="{ name: 'space-chat-services-published', params: { chat_service_id: String(route.params?.chat_service_id) } }"
            class="text-base font-bold text-gray-500"
            active-class="!text-blue-700"
          >
            发布配置
          </router-link>
          <router-link
            :to="{ name: 'space-chat-services-analysis', params: { chat_service_id: String(route.params?.chat_service_id) } }"
            class="text-base font-bold text-gray-500"
            active-class="!text-blue-700"
          >
            统计分析
          </router-link>
        </a-space>
      </div>
      <!-- 右侧按钮信息 -->
      <div class="">
        <a-space :size="12">
          <a-button
            :disabled="loading"
            class="rounded-lg"
            @click="publishHistoryDrawerVisible = true"
          >
            <template #icon>
              <icon-schedule />
            </template>
          </a-button>
          <a-button-group>
            <a-button
              :disabled="loading"
              :loading="publishLoading"
              type="primary"
              class="!rounded-tl-lg !rounded-bl-lg"
              @click="handleGuardedPublish"
            >
              更新发布
            </a-button>
            <a-dropdown position="br">
              <a-button
                :disabled="loading"
                type="primary"
                class="!rounded-tr-lg !rounded-br-lg !w-5"
              >
                <template #icon>
                  <icon-down />
                </template>
              </a-button>
              <template #content>
                <a-doption
                  :disabled="app.status === 'draft'"
                  class="!text-red-700"
                  @click="handleGuardedCancelPublish"
                >
                  取消发布
                </a-doption>
                <a-doption
                  @click="() => handleExportChatServiceYaml(String(route.params?.chat_service_id))"
                >
                  导出YAML
                </a-doption>
              </template>
            </a-dropdown>
          </a-button-group>
        </a-space>
      </div>
    </div>
    <!-- 底部内容区 -->
    <div class="relative min-h-0 flex-1">
      <router-view v-slot="{ Component }">
        <component :is="Component" :key="route.fullPath" :app="app" />
      </router-view>
      <button
        v-if="app.is_agent_orchestration_locked && isEditorRoute"
        type="button"
        class="absolute inset-0 z-30 h-full w-full cursor-not-allowed bg-transparent"
        :aria-label="t('chatServiceLock.title')"
        @click="showReferenceLockModal"
      />
    </div>
    <!-- 发布历史抽屉组件 -->
    <publish-history-drawer
      :app="app"
      :disabled="app.is_agent_orchestration_locked"
      v-model:visible="publishHistoryDrawerVisible"
      @load-draft-chat-service-config="() => {}"
    />
  </div>
</template>

<style scoped></style>
