import { ref } from 'vue'
import type { GetBuiltinChatServiceCategoriesResponse, GetBuiltinChatServicesResponse } from '@/models/builtin-chat-service'
import {
  addBuiltinChatServiceToSpace,
  getBuiltinChatServiceCategories,
  getBuiltinChatServices,
} from '@/services/builtin-chat-service'
import { useRouter } from 'vue-router'
import { Message } from '@arco-design/web-vue'

export const useGetBuiltinChatServiceCategories = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const categories = ref<GetBuiltinChatServiceCategoriesResponse['data']>([])

  // 2.定义加载数据函数
  const loadBuiltinChatServiceCategories = async () => {
    try {
      loading.value = true
      const resp = await getBuiltinChatServiceCategories()
      categories.value = resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, categories, loadBuiltinChatServiceCategories }
}

export const useGetBuiltinChatServices = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const chatServices = ref<GetBuiltinChatServicesResponse['data']>([])

  // 2.定义加载数据函数
  const loadBuiltinChatServices = async () => {
    try {
      loading.value = true
      const resp = await getBuiltinChatServices()
      chatServices.value = resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, chatServices, loadBuiltinChatServices }
}

export const useAddBuiltinChatServiceToSpace = () => {
  // 1.定义hooks所需数据
  const router = useRouter()
  const loading = ref(false)

  // 2.定义处理器函数
  const handleAddBuiltinChatServiceToSpace = async (builtin_chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await addBuiltinChatServiceToSpace(builtin_chat_service_id)
      Message.success('将Agent模板添加到工作区成功')
      await router.push({
        name: 'space-chat-services-detail',
        params: { chat_service_id: resp.data.id },
      })
    } finally {
      loading.value = false
    }
  }

  return { loading, handleAddBuiltinChatServiceToSpace }
}
