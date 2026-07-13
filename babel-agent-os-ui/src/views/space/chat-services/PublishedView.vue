<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Message } from '@arco-design/web-vue'
import { useGetPublishedConfig, useRegenerateWebChatServiceToken } from '@/hooks/use-chat-service'
import { usePublishChannelConfig, usePublishChannels } from '@/hooks/use-platform'
import type { PublishChannel } from '@/models/platform'

const route = useRoute()
const router = useRouter()
const channelConfigModalVisible = ref(false)
const channelConfigForm = ref<Record<string, any>>({})
const selectedChannel = ref<PublishChannel | null>(null)

const {
  loading: getPublishedConfigLoading,
  published_config,
  loadPublishedConfig,
} = useGetPublishedConfig()
const {
  loading: regenerateWebChatServiceTokenLoading,
  token,
  handleRegenerateWebChatServiceToken,
} = useRegenerateWebChatServiceToken()
const { loading: publishChannelsLoading, channels, loadPublishChannels } = usePublishChannels()
const {
  loading: getChannelConfigLoading,
  saving: saveChannelConfigLoading,
  testing: testChannelConfigLoading,
  channel,
  loadPublishChannelConfig,
  handleUpdatePublishChannelConfig,
  handleTogglePublishChannel,
  handleTestPublishChannel,
} = usePublishChannelConfig()

const chatServiceId = computed(() => String(route.params?.chat_service_id))
const webChatServiceUrl = computed(() => {
  if (published_config.value?.web_chat_service?.status === 'published') {
    return getFullPath('web-chat-services-index', {
      token: published_config.value?.web_chat_service?.token,
    })
  }
  return ''
})

const visibleChannels = computed(() => channels.value)

const getFullPath = (name: string, params = {}, query = {}) => {
  const { href } = router.resolve({ name, params, query })
  return window.location.origin + href
}

const getStatusMeta = (status: string, enabled?: boolean) => {
  if (enabled || status === 'enabled') return { color: 'blue', text: '已启用', icon: 'check' }
  if (status === 'configured') return { color: 'green', text: '已配置', icon: 'check' }
  if (status === 'disabled') return { color: 'gray', text: '已停用', icon: 'minus' }
  if (status === 'error') return { color: 'red', text: '异常', icon: 'error' }
  return { color: 'gray', text: '未配置', icon: 'minus' }
}

const getChannelAvatarClass = (color: string) => {
  const classes: Record<string, string> = {
    blue: 'bg-blue-100',
    green: 'bg-green-100',
    cyan: 'bg-cyan-100',
    orange: 'bg-orange-100',
    purple: 'bg-purple-100',
    magenta: 'bg-pink-100',
  }
  return classes[color] || 'bg-gray-100'
}

const updateChannelInList = (nextChannel: PublishChannel) => {
  const index = channels.value.findIndex((item) => item.channel_key === nextChannel.channel_key)
  if (index >= 0) channels.value[index] = { ...channels.value[index], ...nextChannel }
}

const handleCopy = async (text: string, message = '已复制') => {
  if (!text) return
  await navigator.clipboard.writeText(text)
  Message.success(message)
}

const handleShowChannelConfigModal = async (target: PublishChannel) => {
  await loadPublishChannelConfig(chatServiceId.value, target.channel_key)
  selectedChannel.value = channel.value
  channelConfigForm.value = { ...(channel.value?.config || {}) }
  channelConfigModalVisible.value = true
}

const handleCancelChannelConfigModal = () => {
  channelConfigModalVisible.value = false
}

const handleSubmitChannelConfigModal = async () => {
  if (!selectedChannel.value) return
  await handleUpdatePublishChannelConfig(chatServiceId.value, selectedChannel.value.channel_key, {
    config: channelConfigForm.value,
    enabled: selectedChannel.value.enabled,
  })
  if (channel.value) updateChannelInList(channel.value)
  handleCancelChannelConfigModal()
}

const handleToggleChannel = async (target: PublishChannel) => {
  await handleTogglePublishChannel(chatServiceId.value, target.channel_key, !target.enabled)
  if (channel.value) updateChannelInList(channel.value)
}

const handleTestChannel = async () => {
  if (!selectedChannel.value) return
  await handleTestPublishChannel(chatServiceId.value, selectedChannel.value.channel_key)
}

const handleRegenerateToken = async () => {
  await handleRegenerateWebChatServiceToken(chatServiceId.value)
  published_config.value.web_chat_service.token = token.value
}

onMounted(() => {
  loadPublishedConfig(chatServiceId.value)
  loadPublishChannels(chatServiceId.value)
})
</script>

<template>
  <div class="bg-white flex-1 w-full min-h-0 px-6 py-5">
    <a-alert class="mb-5">
      如对话式服务访问链接、回调地址或渠道密钥意外泄露，请及时重新生成或停用对应发布渠道，避免资源异常消耗。
    </a-alert>

    <a-spin :loading="getPublishedConfigLoading || publishChannelsLoading" class="w-full">
      <table class="w-full">
        <thead>
          <tr class="h-10 bg-gray-100">
            <th class="font-normal text-left px-4 text-gray-700 border-r border-white">发布渠道</th>
            <th class="font-normal text-left px-4 text-gray-700 border-r border-white">状态</th>
            <th class="font-normal text-left px-4 text-gray-700">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr class="border-b">
            <td class="py-3 px-4 w-2/3">
              <div class="flex items-center gap-2">
                <a-avatar :size="36" shape="square" class="bg-blue-100">
                  <icon-compass :size="18" class="text-blue-700" />
                </a-avatar>
                <div class="flex flex-col">
                  <div class="text-gray-700 font-semibold">网页版</div>
                  <div class="text-gray-500">可通过访问 PC 网页立即开始对话。</div>
                </div>
              </div>
            </td>
            <td class="py-3 px-4 w-1/12">
              <a-tag v-if="published_config?.web_chat_service?.status !== 'published'" color="gray" bordered>
                <template #icon>
                  <icon-minus-circle />
                </template>
                未发布
              </a-tag>
              <a-tag v-else color="blue" bordered>
                <template #icon>
                  <icon-check-circle-fill />
                </template>
                已发布
              </a-tag>
            </td>
            <td class="py-3 px-4">
              <div class="flex items-center gap-3">
                <div class="flex items-center">
                  <div
                    class="bg-gray-100 h-8 leading-8 px-3 rounded-tl-lg rounded-bl-lg text-gray-700 w-[300px] max-w-[360px] line-clamp-1 break-all"
                  >
                    <template v-if="published_config?.web_chat_service?.status === 'published'">
                      {{ webChatServiceUrl }}
                    </template>
                    <template v-else>对话式服务未发布，无可访问链接</template>
                  </div>
                  <a-button
                    :loading="regenerateWebChatServiceTokenLoading"
                    :disabled="published_config?.web_chat_service?.status !== 'published'"
                    type="primary"
                    class="rounded-tr-lg rounded-br-lg px-2"
                    @click="handleRegenerateToken"
                  >
                    重新生成
                  </a-button>
                </div>
                <a-button
                  class="rounded-lg px-2"
                  :disabled="published_config?.web_chat_service?.status !== 'published'"
                  @click="handleCopy(webChatServiceUrl, 'Web ChatService 地址已复制')"
                >
                  <template #icon>
                    <icon-copy />
                  </template>
                </a-button>
                <a-button class="rounded-lg px-2">
                  <template v-if="published_config?.web_chat_service?.status !== 'published'">
                    立即访问
                  </template>
                  <template v-else>
                    <a :href="webChatServiceUrl" target="_blank">立即访问</a>
                  </template>
                </a-button>
              </div>
            </td>
          </tr>

          <tr v-for="item in visibleChannels" :key="item.channel_key" class="border-b">
            <td class="py-3 px-4 w-2/3">
              <div class="flex items-center gap-2">
                <a-avatar :size="36" shape="square" :class="getChannelAvatarClass(item.color)">
                  <span class="text-sm font-bold text-gray-700">{{ item.name.slice(0, 1) }}</span>
                </a-avatar>
                <div class="flex flex-col">
                  <div class="text-gray-700 font-semibold">{{ item.name }}</div>
                  <div class="text-gray-500">
                    {{ item.description }} · {{ item.setup_mode }}
                  </div>
                </div>
              </div>
            </td>
            <td class="py-3 px-4 w-1/12">
              <a-tag :color="getStatusMeta(item.status, item.enabled).color" bordered>
                <template #icon>
                  <icon-check-circle-fill
                    v-if="getStatusMeta(item.status, item.enabled).icon === 'check'"
                  />
                  <icon-close-circle
                    v-else-if="getStatusMeta(item.status, item.enabled).icon === 'error'"
                  />
                  <icon-minus-circle v-else />
                </template>
                {{ getStatusMeta(item.status, item.enabled).text }}
              </a-tag>
            </td>
            <td class="py-3 px-4">
              <div class="flex items-center gap-3">
                <a-button
                  :loading="getChannelConfigLoading && selectedChannel?.channel_key === item.channel_key"
                  type="primary"
                  class="rounded-lg px-2"
                  @click="handleShowChannelConfigModal(item)"
                >
                  <template #icon>
                    <icon-settings />
                  </template>
                  配置
                </a-button>
                <a-button
                  class="rounded-lg px-2"
                  :disabled="item.status === 'unconfigured'"
                  @click="handleToggleChannel(item)"
                >
                  <template #icon>
                    <icon-poweroff />
                  </template>
                  {{ item.enabled ? '停用' : '启用' }}
                </a-button>
                <a-button
                  class="rounded-lg px-2"
                  :disabled="!item.callback_url"
                  @click="handleCopy(item.callback_url, '回调地址已复制')"
                >
                  <template #icon>
                    <icon-link />
                  </template>
                  回调地址
                </a-button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </a-spin>

    <a-modal
      :visible="channelConfigModalVisible"
      hide-title
      :footer="false"
      modal-class="rounded-xl w-[680px]"
      @cancel="handleCancelChannelConfigModal"
    >
      <div class="flex items-center justify-between">
        <div class="text-lg font-bold text-gray-700">{{ selectedChannel?.name }}配置</div>
        <a-button
          type="text"
          class="!text-gray-700"
          size="small"
          @click="handleCancelChannelConfigModal"
        >
          <template #icon>
            <icon-close />
          </template>
        </a-button>
      </div>

      <div class="py-4">
        <div class="flex flex-col gap-5">
          <div v-if="selectedChannel?.ip" class="flex flex-col gap-2">
            <div class="flex items-center gap-1 text-gray-700">服务器 IP</div>
            <div class="text-gray-500 break-all">{{ selectedChannel.ip }}</div>
          </div>

          <div v-if="selectedChannel?.callback_url" class="flex flex-col gap-2">
            <div class="flex items-center gap-1 text-gray-700">回调地址</div>
            <div class="flex items-center">
              <div
                class="bg-gray-100 h-8 leading-8 px-3 rounded-tl-lg rounded-bl-lg text-gray-700 flex-1 line-clamp-1 break-all"
              >
                {{ selectedChannel.callback_url }}
              </div>
              <a-button
                type="primary"
                class="rounded-tr-lg rounded-br-lg px-2"
                @click="handleCopy(selectedChannel.callback_url, '回调地址已复制')"
              >
                复制
              </a-button>
            </div>
          </div>

          <template v-for="field in selectedChannel?.fields || []" :key="field.key">
            <div class="flex flex-col gap-2">
              <div class="flex items-center gap-1 text-gray-700">
                {{ field.label }}
                <div v-if="field.required" class="text-red-700">*</div>
              </div>
              <a-switch
                v-if="field.type === 'switch'"
                v-model:model-value="channelConfigForm[field.key]"
              />
              <a-input-password
                v-else-if="field.type === 'password'"
                v-model:model-value="channelConfigForm[field.key]"
                :placeholder="field.placeholder || `请填写${field.label}`"
              />
              <a-input
                v-else
                v-model:model-value="channelConfigForm[field.key]"
                :placeholder="field.placeholder || `请填写${field.label}`"
              />
              <div v-if="field.help_text" class="text-xs text-gray-500">{{ field.help_text }}</div>
            </div>
          </template>

          <div class="flex flex-col gap-2">
            <div class="flex items-center gap-1 text-gray-700">官方配置文档</div>
            <a-link :href="selectedChannel?.docs_url" target="_blank">{{ selectedChannel?.docs_url }}</a-link>
          </div>
        </div>
      </div>

      <div class="flex items-center justify-between">
        <a-button
          class="rounded-lg"
          :loading="testChannelConfigLoading"
          :disabled="!selectedChannel || selectedChannel.status === 'unconfigured'"
          @click="handleTestChannel"
        >
          <template #icon>
            <icon-play-circle />
          </template>
          测试
        </a-button>
        <a-space :size="16">
          <a-button class="rounded-lg" @click="handleCancelChannelConfigModal">取消</a-button>
          <a-button
            :loading="saveChannelConfigLoading"
            type="primary"
            class="rounded-lg"
            @click="handleSubmitChannelConfigModal"
          >
            保存
          </a-button>
        </a-space>
      </div>
    </a-modal>
  </div>
</template>

<style scoped></style>
