import { ref } from 'vue'
import {
  getWebChatService,
  getWebChatServiceConversations,
  stopWebChatServiceChat,
  webChatServiceChat,
} from '@/services/web-chat-service'
import type { WebChatServiceChatRequest } from '@/models/web-chat-service'

export const useGetWebChatService = () => {
  // 1.定义自定义hooks所需数据
  const loading = ref(false)
  const web_chat_service = ref<Record<string, any>>({})

  // 2.定义加载数据处理器
  const loadWebChatService = async (token: string) => {
    try {
      loading.value = true
      const resp = await getWebChatService(token)
      web_chat_service.value = resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, web_chat_service, loadWebChatService }
}

export const useWebChatServiceChat = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义WebChatService对话处理器
  const handleWebChatServiceChat = async (
    token: string,
    req: WebChatServiceChatRequest,
    onData: (event_response: Record<string, any>) => void,
  ) => {
    try {
      loading.value = true
      return await webChatServiceChat(token, req, onData)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleWebChatServiceChat }
}

export const useStopWebChatServiceChat = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义停止WebChatService对话处理器
  const handleStopWebChatServiceChat = async (token: string, task_id: string) => {
    try {
      loading.value = true
      await stopWebChatServiceChat(token, task_id)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleStopWebChatServiceChat }
}

export const useGetChatServiceConversations = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const pinned_conversations = ref<Record<string, any>[]>([])
  const unpinned_conversations = ref<Record<string, any>[]>([])

  // 2.定义加载数据处理器
  const loadWebChatServiceConversations = async (token: string) => {
    try {
      loading.value = true
      const [pinned_resp, unpinned_resp] = await Promise.all([
        getWebChatServiceConversations(token, true),
        getWebChatServiceConversations(token, false),
      ])

      pinned_conversations.value = pinned_resp.data
      unpinned_conversations.value = unpinned_resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, pinned_conversations, unpinned_conversations, loadWebChatServiceConversations }
}
