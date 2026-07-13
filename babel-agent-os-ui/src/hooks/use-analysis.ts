import { ref } from 'vue'
import { getChatServiceAnalysis } from '@/services/analysis'

export const useGetChatServiceAnalysis = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const chat_service_analysis = ref<Record<string, any>>({})

  // 2.定义加载数据处理器
  const loadChatServiceAnalysis = async (chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await getChatServiceAnalysis(chat_service_id)

      chat_service_analysis.value = resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, chat_service_analysis, loadChatServiceAnalysis }
}
