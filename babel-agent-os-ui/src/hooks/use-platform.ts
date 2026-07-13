import { ref } from 'vue'
import {
  disablePublishChannel,
  enablePublishChannel,
  getPublishChannelConfig,
  getPublishChannels,
  getWechatConfig,
  testPublishChannel,
  updatePublishChannelConfig,
  updateWechatConfig,
} from '@/services/platform'
import type { PublishChannel, UpdatePublishChannelRequest, UpdateWechatConfigRequest } from '@/models/platform'
import { Message } from '@arco-design/web-vue'

export const useGetWechatConfig = () => {
  // 1.定义自定义hooks所需数据
  const loading = ref(false)
  const wechat_config = ref<Record<string, any>>({})

  // 2.定义加载数据处理器
  const loadWechatConfig = async (chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await getWechatConfig(chat_service_id)
      wechat_config.value = resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, wechat_config, loadWechatConfig }
}

export const useUpdateWechatConfig = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义更新微信配置处理器
  const handleUpdateWechatConfig = async (chat_service_id: string, req: UpdateWechatConfigRequest) => {
    try {
      loading.value = true
      const resp = await updateWechatConfig(chat_service_id, req)
      Message.success(resp.message)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleUpdateWechatConfig }
}

export const usePublishChannels = () => {
  const loading = ref(false)
  const channels = ref<PublishChannel[]>([])

  const loadPublishChannels = async (chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await getPublishChannels(chat_service_id)
      channels.value = resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, channels, loadPublishChannels }
}

export const usePublishChannelConfig = () => {
  const loading = ref(false)
  const saving = ref(false)
  const testing = ref(false)
  const channel = ref<PublishChannel | null>(null)

  const loadPublishChannelConfig = async (chat_service_id: string, channel_key: string) => {
    try {
      loading.value = true
      const resp = await getPublishChannelConfig(chat_service_id, channel_key)
      channel.value = resp.data
    } finally {
      loading.value = false
    }
  }

  const handleUpdatePublishChannelConfig = async (
    chat_service_id: string,
    channel_key: string,
    req: UpdatePublishChannelRequest,
  ) => {
    try {
      saving.value = true
      const resp = await updatePublishChannelConfig(chat_service_id, channel_key, req)
      channel.value = resp.data
      Message.success('发布渠道配置已保存')
    } finally {
      saving.value = false
    }
  }

  const handleTogglePublishChannel = async (chat_service_id: string, channel_key: string, enabled: boolean) => {
    const resp = enabled
      ? await enablePublishChannel(chat_service_id, channel_key)
      : await disablePublishChannel(chat_service_id, channel_key)
    channel.value = resp.data
    Message.success(enabled ? '发布渠道已启用' : '发布渠道已停用')
  }

  const handleTestPublishChannel = async (chat_service_id: string, channel_key: string) => {
    try {
      testing.value = true
      const resp = await testPublishChannel(chat_service_id, channel_key)
      if (resp.data.status === 'warning') {
        Message.warning(resp.data.message)
      } else {
        Message.success(resp.data.message)
      }
    } finally {
      testing.value = false
    }
  }

  return {
    loading,
    saving,
    testing,
    channel,
    loadPublishChannelConfig,
    handleUpdatePublishChannelConfig,
    handleTogglePublishChannel,
    handleTestPublishChannel,
  }
}
