import { ref } from 'vue'
import { Message, Modal, Notification } from '@arco-design/web-vue'
import type { UserRuntimeConfig, UserRuntimeConfigRequest } from '@/models/runtime'
import {
  createUserRuntimeConfig,
  deleteUserRuntimeConfig,
  getUserRuntimeConfigs,
  updateUserRuntimeConfig,
} from '@/services/runtime'

export const useGetUserRuntimeConfigs = () => {
  const loading = ref(false)
  const configs = ref<UserRuntimeConfig[]>([])

  const loadConfigs = async (config_type = '') => {
    try {
      loading.value = true
      const resp = await getUserRuntimeConfigs(config_type)
      configs.value = resp.data
    } catch (error) {
      configs.value = []
      Notification.error({
        title: '运行配置加载失败',
        content: error instanceof Error ? error.message : '请确认后端服务已启动',
        position: 'topRight',
        duration: 2000,
      })
    } finally {
      loading.value = false
    }
  }

  return { loading, configs, loadConfigs }
}

export const useSaveUserRuntimeConfig = () => {
  const loading = ref(false)

  const handleSaveConfig = async (config_id: string, req: UserRuntimeConfigRequest) => {
    try {
      loading.value = true
      if (config_id) {
        await updateUserRuntimeConfig(config_id, req)
        Message.success('运行配置已更新')
      } else {
        await createUserRuntimeConfig(req)
        Message.success('运行配置已创建')
      }
    } finally {
      loading.value = false
    }
  }

  return { loading, handleSaveConfig }
}

export const useDeleteUserRuntimeConfig = () => {
  const handleDeleteConfig = (config_id: string, callback?: () => void) => {
    Modal.warning({
      title: '要删除该运行配置吗?',
      content: '删除后，后续对话式服务或工作流将不能再选择该配置。',
      hideCancel: false,
      onOk: async () => {
        await deleteUserRuntimeConfig(config_id)
        Message.success('运行配置已删除')
        callback && callback()
      },
    })
  }

  return { handleDeleteConfig }
}
