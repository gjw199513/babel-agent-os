import { ref } from 'vue'
import type { GetBuiltinWorkflowCategoriesResponse, GetBuiltinWorkflowsResponse } from '@/models/builtin-workflow'
import {
  addBuiltinWorkflowToSpace,
  getBuiltinWorkflowCategories,
  getBuiltinWorkflows
} from '@/services/builtin-workflow'
import { useRouter } from 'vue-router'
import { Message } from '@arco-design/web-vue'

/**
 * 获取内置工作流分类列表的hooks
 */
export const useGetBuiltinWorkflowCategories = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const categories = ref<GetBuiltinWorkflowCategoriesResponse['data']>([])

  // 2.定义加载数据函数
  const loadBuiltinWorkflowCategories = async () => {
    try {
      loading.value = true
      const resp = await getBuiltinWorkflowCategories()

      // 确保categories.value始终是一个数组
      if (resp && resp.data && Array.isArray(resp.data)) {
        categories.value = resp.data
      } else {
        console.warn('API返回的工作流分类数据不是一个数组:', resp)
        categories.value = []
      }
    } catch (error) {
      console.error('获取工作流分类失败:', error)
      categories.value = []
    } finally {
      loading.value = false
    }
  }

  return { loading, categories, loadBuiltinWorkflowCategories }
}

/**
 * 获取内置工作流列表的hooks
 */
export const useGetBuiltinWorkflows = () => {
  // 1.定义hooks所需数据
  const loading = ref(false)
  const workflows = ref<GetBuiltinWorkflowsResponse['data']>([])

  // 2.定义加载数据函数
  const loadBuiltinWorkflows = async () => {
    try {
      loading.value = true
      const resp = await getBuiltinWorkflows()
      workflows.value = resp.data
    } finally {
      loading.value = false
    }
  }

  return { loading, workflows, loadBuiltinWorkflows }
}

/**
 * 添加内置工作流到工作区的hooks
 */
export const useAddBuiltinWorkflowToSpace = () => {
  // 1.定义hooks所需数据
  const router = useRouter()
  const loading = ref(false)

  // 2.定义处理器函数
  const handleAddBuiltinWorkflowToSpace = async (builtin_chat_service_id: string) => {
    try {
      loading.value = true
      const resp = await addBuiltinWorkflowToSpace(builtin_chat_service_id)
      Message.success('将工作流模板添加到工作区成功')
      await router.push({
        name: 'space-workflows-detail',
        params: { workflow_id: resp.data.id },
      })
    } finally {
      loading.value = false
    }
  }

  return { loading, handleAddBuiltinWorkflowToSpace }
}
