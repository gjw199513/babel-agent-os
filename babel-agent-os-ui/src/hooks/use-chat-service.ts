import { ref } from 'vue'
import {
  cancelPublish,
  copyChatService,
  createChatService,
  debugChat,
  deleteChatService,
  deleteDebugConversation,
  fallbackHistoryToDraft,
  getChatService,
  getChatServicesWithPage,
  getDebugConversationMessagesWithPage,
  getDebugConversationSummary,
  getMemoryMarkdown,
  getDraftChatServiceConfig,
  getPublishedConfig,
  getPublishHistoriesWithPage,
  publish,
  regenerateWebChatServiceToken,
  stopDebugChat,
  updateChatService,
  updateDebugConversationSummary,
  updateDraftChatServiceConfig,
} from '@/services/chat-service'
import { Message, Modal } from '@arco-design/web-vue'
import type {
  CreateChatServiceRequest,
  GetChatServicesWithPageResponse,
  GetDebugConversationMessagesWithPageResponse,
  UpdateChatServiceRequest,
  UpdateDraftChatServiceConfigRequest,
} from '@/models/chat-service'
import { useRouter } from 'vue-router'

export const useGetChatService = () => {
  // 1.定义hooks所需的基础数据
  const loading = ref(false)
  const app = ref<Record<string, any>>({})
  let requestVersion = 0

  // 2.定义加载数据所需的函数
  const loadChatService = async (chat_service_id: string) => {
    const version = ++requestVersion
    app.value = {}
    try {
      loading.value = true
      const resp = await getChatService(chat_service_id)
      if (version === requestVersion) app.value = resp.data
    } finally {
      if (version === requestVersion) loading.value = false
    }
  }

  return { loading, app, loadChatService }
}

export const useGetChatServicesWithPage = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const chatServices = ref<GetChatServicesWithPageResponse['data']['list']>([])
  const defaultPaginator = {
    current_page: 1,
    page_size: 20,
    total_page: 0,
    total_record: 0,
  }
  const paginator = ref({ ...defaultPaginator })

  // 2.定义加载数据函数
  const loadChatServices = async (init: boolean = false, search_word: string = '') => {
    // 2.1 判断是否是初始化，如果是的话则先初始化分页器
    if (init) {
      paginator.value = defaultPaginator
    } else if (paginator.value.current_page > paginator.value.total_page) {
      return
    }

    // 2.2 加载数据并更新
    try {
      // 2.3 将loading值改为true并调用api接口获取数据
      loading.value = true
      const resp = await getChatServicesWithPage({
        current_page: paginator.value.current_page,
        page_size: paginator.value.page_size,
        search_word: search_word,
      })
      const data = resp.data

      // 2.4 更新分页器
      paginator.value = data.paginator

      // 2.5 判断是否存在更多数据
      if (paginator.value.current_page <= paginator.value.total_page) {
        paginator.value.current_page += 1
      }

      // 2.6 追加或者是覆盖数据
      if (init) {
        chatServices.value = data.list
      } else {
        chatServices.value.push(...data.list)
      }
    } finally {
      loading.value = false
    }
  }

  return { loading, chatServices, paginator, loadChatServices }
}

export const useCreateChatService = () => {
  // 1.定义hooks所需数据
  const router = useRouter()
  const loading = ref(false)

  // 2.定义新增对话式服务处理器
  const handleCreateChatService = async (req: CreateChatServiceRequest) => {
    try {
      loading.value = true
      const resp = await createChatService(req)
      Message.success('新增Agent对话式服务成功')
      await router.push({
        name: 'space-chat-services-detail',
        params: { chat_service_id: resp.data.id },
      })
    } finally {
      loading.value = false
    }
  }

  return { loading, handleCreateChatService }
}

export const useUpdateChatService = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义更新数据处理器
  const handleUpdateChatService = async (chat_service_id: string, req: UpdateChatServiceRequest) => {
    try {
      loading.value = true
      const resp = await updateChatService(chat_service_id, req)
      Message.success(resp.message)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleUpdateChatService }
}

export const useCopyChatService = () => {
  // 1.定义hooks所需数据
  const router = useRouter()
  const loading = ref(false)

  // 2.定义拷贝对话式服务副本处理器
  const handleCopyChatService = async (chat_service_id: string) => {
    try {
      // 2.1 修改loading并发起请求
      loading.value = true
      const resp = await copyChatService(chat_service_id)

      // 2.2 成功修改则进行提示并跳转页面
      Message.success('创建对话式服务副本成功')
      await router.push({ name: 'space-chat-services-detail', params: { chat_service_id: resp.data.id } })
    } finally {
      loading.value = false
    }
  }

  return { loading, handleCopyChatService }
}

export const useDeleteChatService = () => {
  const handleDeleteChatService = async (chat_service_id: string, callback?: () => void) => {
    Modal.warning({
      title: '要删除该对话式服务吗?',
      content:
        '删除对话式服务后，发布的WebChatService、开放API以及关联的社交媒体平台均无法使用该Agent对话式服务，如果需要暂停对话式服务，可使用取消发布功能。',
      hideCancel: false,
      onOk: async () => {
        try {
          // 1.点击确定后向API接口发起请求
          const resp = await deleteChatService(chat_service_id)
          Message.success(resp.message)
        } finally {
          // 2.调用callback函数指定回调功能
          callback && callback()
        }
      },
    })
  }

  return { handleDeleteChatService }
}

export const usePublish = () => {
  // 1.定义hooks所需的数据
  const loading = ref(false)

  // 2.定义更新发布处理器
  const handlePublish = async (chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await publish(chat_service_id)
      Message.success(resp.message)
    } finally {
      loading.value = false
    }
  }

  return { loading, handlePublish }
}

export const useCancelPublish = () => {
  // 1.定义hooks所需的数据
  const loading = ref(false)

  // 2.定义取消发布处理器
  const handleCancelPublish = async (chat_service_id: string, callback?: () => void) => {
    // 2.1打开弹窗提示
    Modal.warning({
      title: '要取消发布该Agent对话式服务吗?',
      content:
        '取消发布后，WebChatService以及发布的社交平台均无法使用该Agent，如需更新WebChatService地址，请使用地址重新生成功能',
      hideCancel: false,
      onOk: async () => {
        try {
          // 2.2 点击确定后向API接口发起请求
          loading.value = true
          const resp = await cancelPublish(chat_service_id)
          Message.success(resp.message)
        } finally {
          // 2.3 调用callback函数指定回调功能
          loading.value = false
          callback && callback()
        }
      },
    })
  }

  return { loading, handleCancelPublish }
}

export const useGetPublishHistoriesWithPage = () => {
  // 1.定义hooks所需的数据
  const loading = ref(false)
  const defaultPaginator = {
    current_page: 1,
    page_size: 20,
    total_page: 0,
    total_record: 0,
  }
  const publishHistories = ref<Record<string, any>[]>([])
  const paginator = ref(defaultPaginator)

  // 2.定义加载数据函数
  const loadPublishHistories = async (chat_service_id: string, init: boolean = false) => {
    try {
      // 2.1 判断是否为初始化，如果是则先初始化分页器
      if (init) {
        paginator.value = defaultPaginator
      } else if (paginator.value.current_page > paginator.value.total_page) {
        return
      }

      // 2.2 调用API接口获取数据
      loading.value = true
      const resp = await getPublishHistoriesWithPage(chat_service_id, {
        current_page: paginator.value.current_page,
        page_size: paginator.value.page_size,
      })
      const data = resp.data

      // 2.3 更新分页器数据
      paginator.value = data.paginator

      // 2.4 是否存在更多数据
      if (paginator.value.current_page <= paginator.value.total_page) {
        paginator.value.current_page += 1
      }

      // 2.5 检测是追加数据还是覆盖数据
      if (init) {
        publishHistories.value = data.list
      } else {
        publishHistories.value.push(...data.list)
      }
    } finally {
      loading.value = false
    }
  }

  return { loading, publishHistories, paginator, loadPublishHistories }
}

export const useFallbackHistoryToDraft = () => {
  // 1.定义hooks所需的数据
  const loading = ref(false)

  // 2.定义回退处理器
  const handleFallbackHistoryToDraft = async (
    chat_service_id: string,
    chat_service_config_version_id: string,
    callback?: () => void,
  ) => {
    try {
      loading.value = true
      const resp = await fallbackHistoryToDraft(chat_service_id, chat_service_config_version_id)
      Message.success(resp.message)
    } finally {
      loading.value = false
      callback && callback()
    }
  }

  return { loading, handleFallbackHistoryToDraft }
}

export const useGetDraftChatServiceConfig = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const draftChatServiceConfigForm = ref<Record<string, any>>({})

  // 2.定义加载数据函数
  const loadDraftChatServiceConfig = async (chat_service_id: string) => {
    try {
      // 2.1 修改loading状态并获取数据
      loading.value = true
      const resp = await getDraftChatServiceConfig(chat_service_id)
      const data = resp.data

      // 2.2 将数据同步到表单中
      draftChatServiceConfigForm.value = {
        dialog_round: data.dialog_round,
        model_config: data.model_config,
        preset_prompt: data.preset_prompt,
        prompt_reference: data.prompt_reference || { enabled: false, prompt_id: '', version_id: '' },
        long_term_memory: data.long_term_memory,
        opening_statement: data.opening_statement,
        opening_questions: data.opening_questions,
        suggested_after_answer: data.suggested_after_answer,
        review_config: data.review_config,
        datasets: data.datasets,
        retrieval_config: data.retrieval_config,
        tools: data.tools,
        workflows: data.workflows,
        speech_to_text: data.speech_to_text,
        text_to_speech: data.text_to_speech,
        skill_reference_mode: data.skill_reference_mode || 'auto',
        skill_references: data.skill_references || [],
      }
    } finally {
      loading.value = false
    }
  }

  return { loading, draftChatServiceConfigForm, loadDraftChatServiceConfig }
}

export const useUpdateDraftChatServiceConfig = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义更新草稿配置处理器
  const handleUpdateDraftChatServiceConfig = async (
    chat_service_id: string,
    draft_chat_service_config: UpdateDraftChatServiceConfigRequest,
  ) => {
    try {
      loading.value = true
      const resp = await updateDraftChatServiceConfig(chat_service_id, {
        ...draft_chat_service_config,
        speech_to_text: { enable: false },
        text_to_speech: { enable: false, voice: 'echo', auto_play: false },
      })
      Message.success(resp.message)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleUpdateDraftChatServiceConfig }
}

export const useGetDebugConversationSummary = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const debug_conversation_summary = ref('')

  // 2.定义数据加载函数
  const loadDebugConversationSummary = async (chat_service_id: string) => {
    try {
      // 2.1 调用API获取记忆
      loading.value = true
      const resp = await getDebugConversationSummary(chat_service_id)
      const data = resp.data

      debug_conversation_summary.value = data.summary
    } finally {
      loading.value = false
    }
  }

  return { loading, debug_conversation_summary, loadDebugConversationSummary }
}

export const useGetMemoryMarkdown = () => {
  const loading = ref(false)
  const memory_markdown = ref('')

  const loadMemoryMarkdown = async (chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await getMemoryMarkdown(chat_service_id)
      memory_markdown.value = resp.data?.content || ''
    } finally {
      loading.value = false
    }
  }

  return { loading, memory_markdown, loadMemoryMarkdown }
}

export const useUpdateDebugConversationSummary = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义更新处理器
  const handleUpdateDebugConversationSummary = async (chat_service_id: string, summary: string) => {
    try {
      loading.value = true
      const resp = await updateDebugConversationSummary(chat_service_id, summary)
      Message.success(resp.message)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleUpdateDebugConversationSummary }
}

export const useDeleteDebugConversation = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义删除调试会话处理器
  const handleDeleteDebugConversation = async (chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await deleteDebugConversation(chat_service_id)
      Message.success(resp.message)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleDeleteDebugConversation }
}

export const useGetDebugConversationMessagesWithPage = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const messages = ref<GetDebugConversationMessagesWithPageResponse['data']['list']>([])
  const created_at = ref(0)
  const defaultPaginator = {
    current_page: 1,
    page_size: 5,
    total_page: 0,
    total_record: 0,
  }
  const paginator = ref({ ...defaultPaginator })

  // 2.定义加载数据函数
  const loadDebugConversationMessages = async (chat_service_id: string, init: boolean = false) => {
    // 2.1 判断是否是初始化，如果是则先初始化分页器
    if (init) {
      paginator.value = { ...defaultPaginator }
      created_at.value = 0
    } else if (paginator.value.current_page > paginator.value.total_page) {
      return
    }

    // 2.2 加载更多数据
    try {
      loading.value = true
      const resp = await getDebugConversationMessagesWithPage(chat_service_id, {
        current_page: paginator.value.current_page,
        page_size: paginator.value.page_size,
        created_at: created_at.value,
      })
      const data = resp.data

      // 2.3 更新分页器
      paginator.value = data.paginator

      // 2.4 判断是否存在更多数据
      if (paginator.value.current_page <= paginator.value.total_page) {
        paginator.value.current_page += 1
      }

      // 2.5 追加或者覆盖数据
      if (init) {
        messages.value = data.list
      } else {
        messages.value.push(...data.list)
        created_at.value = data.list[0]?.created_at ?? 0
      }
    } finally {
      loading.value = false
    }
  }

  return { loading, messages, paginator, loadDebugConversationMessages }
}

export const useDebugChat = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义调试会话处理器
  const handleDebugChat = async (
    chat_service_id: string,
    query: string,
    image_urls: string[] = [],
    file_urls: string[] = [],
    onData: (event_response: Record<string, any>) => void,
  ) => {
    try {
      loading.value = true
      await debugChat(chat_service_id, query, image_urls, file_urls, onData)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleDebugChat }
}

export const useStopDebugChat = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)

  // 2.定义停止调试会话处理器
  const handleStopDebugChat = async (chat_service_id: string, task_id: string) => {
    try {
      loading.value = true
      await stopDebugChat(chat_service_id, task_id)
    } finally {
      loading.value = false
    }
  }

  return { loading, handleStopDebugChat }
}

export const useGetPublishedConfig = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const published_config = ref<Record<string, any>>({})

  // 2.定义加载数据函数
  const loadPublishedConfig = async (chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await getPublishedConfig(chat_service_id)
      published_config.value = resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, published_config, loadPublishedConfig }
}

export const useRegenerateWebChatServiceToken = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const token = ref<string>('')

  // 2.定义重生成WebChatServiceToken函数
  const handleRegenerateWebChatServiceToken = async (chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await regenerateWebChatServiceToken(chat_service_id)
      Message.success('重新生成WebChatService访问链接成功')
      token.value = resp.data.token
    } finally {
      loading.value = false
    }
  }

  return { loading, token, handleRegenerateWebChatServiceToken }
}
