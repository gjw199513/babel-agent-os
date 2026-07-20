import { get, post, ssePost } from '@/utils/request'
import type {
  CreateChatServiceRequest,
  GetChatServiceResponse,
  GetChatServicesWithPageRequest,
  GetChatServicesWithPageResponse,
  GetDebugConversationMessagesWithPageRequest,
  GetDebugConversationMessagesWithPageResponse,
  GetDraftChatServiceConfigResponse,
  GetPublishedConfigResponse,
  GetPublishHistoriesWithPageResponse,
  RegenerateWebChatServiceTokenResponse,
  UpdateChatServiceRequest,
  UpdateDraftChatServiceConfigRequest,
} from '@/models/chat-service'
import type { BasePaginatorRequest, BaseResponse } from '@/models/base' // 获取对话式服务基础信息

// 获取对话式服务基础信息
export const getChatService = (chat_service_id: string) => {
  return get<GetChatServiceResponse>(`/chat-services/${chat_service_id}`)
}

// 在个人空间下新增对话式服务
export const createChatService = (req: CreateChatServiceRequest) => {
  return post<BaseResponse<{ id: string }>>(`/chat-services`, { body: req })
}

// 修改指定对话式服务
export const updateChatService = (chat_service_id: string, req: UpdateChatServiceRequest) => {
  return post<BaseResponse<any>>(`/chat-services/${chat_service_id}`, { body: req })
}

// 删除指定对话式服务
export const deleteChatService = (chat_service_id: string) => {
  return post<BaseResponse<any>>(`/chat-services/${chat_service_id}/delete`)
}

// 拷贝指定的对话式服务
export const copyChatService = (chat_service_id: string) => {
  return post<BaseResponse<{ id: string }>>(`/chat-services/${chat_service_id}/copy`)
}

// 获取对话式服务分页列表数据
export const getChatServicesWithPage = (req: GetChatServicesWithPageRequest) => {
  return get<GetChatServicesWithPageResponse>(`/chat-services`, { params: req })
}

// 获取特定对话式服务的草稿配置信息
export const getDraftChatServiceConfig = (chat_service_id: string) => {
  return get<GetDraftChatServiceConfigResponse>(`/chat-services/${chat_service_id}/draft-chat-service-config`)
}

export const getAgentsMarkdown = (chat_service_id: string) =>
  get<BaseResponse<{ filename: string; content: string }>>(`/chat-services/${chat_service_id}/agent-files/agents`)

export const updateAgentsMarkdown = (chat_service_id: string, content: string) =>
  post<BaseResponse<{ content: string; content_hash: string; requires_publish: boolean }>>(
    `/chat-services/${chat_service_id}/agent-files/agents`,
    { body: { content } },
  )

export const getMemoryMarkdown = (chat_service_id: string) =>
  get<BaseResponse<{ filename: string; content: string; content_hash: string; version: number }>>(
    `/chat-services/${chat_service_id}/agent-files/memory`,
  )

export const updateMemoryMarkdown = (chat_service_id: string, content: string) =>
  post<BaseResponse<{ content: string; content_hash: string; version: number }>>(
    `/chat-services/${chat_service_id}/agent-files/memory`,
    { body: { content } },
  )

export const clearMemoryMarkdown = (chat_service_id: string) =>
  post<BaseResponse<{ content: string; content_hash: string; version: number }>>(
    `/chat-services/${chat_service_id}/agent-files/memory/clear`,
  )

// 更新特定对话式服务的草稿配置信息
export const updateDraftChatServiceConfig = (chat_service_id: string, req: UpdateDraftChatServiceConfigRequest) => {
  return post<BaseResponse<any>>(`/chat-services/${chat_service_id}/draft-chat-service-config`, { body: req })
}

// 获取对话式服务的调试长记忆
export const getDebugConversationSummary = (chat_service_id: string) => {
  return get<BaseResponse<{ summary: string }>>(`/chat-services/${chat_service_id}/summary`)
}

// 更新对话式服务的调试长记忆
export const updateDebugConversationSummary = (chat_service_id: string, summary: string) => {
  return post<BaseResponse<any>>(`/chat-services/${chat_service_id}/summary`, { body: { summary } })
}

// 对话式服务调试对话，该接口为流式事件输出
export const debugChat = (
  chat_service_id: string,
  query: string,
  image_urls: string[] = [],
  file_urls: string[] = [],
  onData: (event_response: Record<string, any>) => void,
) => {
  return ssePost(`/chat-services/${chat_service_id}/conversations`, {
    body: {
      query,
      image_urls,
      file_urls
    }
  }, onData)
}

// 停止某次对话式服务的调试会话
export const stopDebugChat = (chat_service_id: string, task_id: string) => {
  return post<BaseResponse<any>>(`/chat-services/${chat_service_id}/conversations/tasks/${task_id}/stop`)
}

// 获取对话式服务的调试会话消息列表
export const getDebugConversationMessagesWithPage = (
  chat_service_id: string,
  req?: GetDebugConversationMessagesWithPageRequest,
) => {
  return get<GetDebugConversationMessagesWithPageResponse>(
    `/chat-services/${chat_service_id}/conversations/messages`,
    { params: req },
  )
}

// 清空对话式服务的调试会话记录
export const deleteDebugConversation = (chat_service_id: string) => {
  return post<BaseResponse<any>>(`/chat-services/${chat_service_id}/conversations/delete-debug-conversation`)
}

// 更新/发布对话式服务的配置信息
export const publish = (chat_service_id: string) => {
  return post<BaseResponse<any>>(`/chat-services/${chat_service_id}/publish`)
}

// 取消指定对话式服务的发布
export const cancelPublish = (chat_service_id: string) => {
  return post<BaseResponse<any>>(`/chat-services/${chat_service_id}/cancel-publish`)
}

// 获取对话式服务的发布历史列表信息
export const getPublishHistoriesWithPage = (chat_service_id: string, req: BasePaginatorRequest) => {
  return get<GetPublishHistoriesWithPageResponse>(`/chat-services/${chat_service_id}/publish-histories`, {
    params: req,
  })
}

// 回退指定的历史配置到草稿
export const fallbackHistoryToDraft = (chat_service_id: string, chat_service_config_version_id: string) => {
  return post<BaseResponse<any>>(`/chat-services/${chat_service_id}/fallback-history`, {
    body: { chat_service_config_version_id },
  })
}

// 获取指定对话式服务的发布配置信息
export const getPublishedConfig = (chat_service_id: string) => {
  return get<GetPublishedConfigResponse>(`/chat-services/${chat_service_id}/published-config`)
}

// 重新生成 WebChatService 的凭证标识
export const regenerateWebChatServiceToken = (chat_service_id: string) => {
  return post<RegenerateWebChatServiceTokenResponse>(
    `/chat-services/${chat_service_id}/published-config/regenerate-web-chat-service-token`,
  )
}

// 导出对话式服务YAML配置
export const exportChatServiceYaml = (chat_service_id: string) => {
  // 获取API地址
  const url = `${import.meta.env.VITE_API_PREFIX}/chat-services/${chat_service_id}/export-yaml`
  // 不使用window.open直接下载，而是返回URL供fetch使用
  return url
}

// 下载对话式服务YAML
export const downloadChatServiceYaml = async (id: string) => {
  try {
    // 获取API URL
    const url = exportChatServiceYaml(id)

    // 获取凭证信息
    const credential = JSON.parse(localStorage.getItem('credential') || '{}')
    const headers = new Headers({
      'Content-Type': 'application/json',
    })

    if (credential.access_token) {
      headers.append('Authorization', `Bearer ${credential.access_token}`)
    }

    const response = await fetch(url, {
      method: 'GET',
      headers,
      credentials: 'include',
    })

    if (!response.ok) {
      const errorData = await response.json()
      throw new Error(errorData.message || '下载对话式服务失败')
    }

    // 获取并记录Content-Disposition头部值，用于调试
    const contentDisposition = response.headers.get('Content-Disposition')

    // 设置包含ID的回退文件名
    let filename = `chat_service_${id}.yaml`

    if (contentDisposition) {
      // 1. 优先尝试 filename* (RFC 5987 标准，处理非ASCII字符)
      // Regex: filename*=UTF-8''<encoded_name> (允许后面有分号或结束)
      const filenameStarRegex = /filename\*=UTF-8''([^;]+)/i
      const filenameStarMatch = contentDisposition.match(filenameStarRegex)

      if (filenameStarMatch && filenameStarMatch[1]) {
        try {
          filename = decodeURIComponent(filenameStarMatch[1])
        } catch (e) {
          console.error('解码 filename* 失败:', filenameStarMatch[1], e)
        }
      }
    }

    const blob = await response.blob()

    // 创建下载链接并触发下载
    const downloadUrl = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = downloadUrl
    link.setAttribute('download', filename)

    document.body.appendChild(link)
    link.click()

    // 清理创建的对象
    link.parentNode?.removeChild(link)
    window.URL.revokeObjectURL(downloadUrl)

    return true
  } catch (error) {
    console.error('下载对话式服务YAML失败:', error)
    throw error
  }
}

// 导入对话式服务YAML
export const importChatServiceYaml = async (file: File) => {
  const formData = new FormData()
  formData.append('file', file)

  try {
    // 获取认证信息
    const credential = JSON.parse(localStorage.getItem('credential') || '{}')
    const token = credential.access_token || ''

    const response = await fetch(`${import.meta.env.VITE_API_PREFIX}/chat-services/import-yaml`, {
      method: 'POST',
      body: formData,
      headers: {
        // 不设置Content-Type，让浏览器自动处理multipart/form-data边界
        Authorization: `Bearer ${token}`,
      },
      credentials: 'include',
    })

    // The backend keeps the project's business response envelope and may
    // return HTTP 200 even when ``code`` is validate_error. Do not treat the
    // HTTP transport status as import success; inspect the envelope as well.
    const result = await response.json()
    if (!response.ok || result.code !== 'success') {
      console.error('导入失败:', result)
      const detail = result.message || result.data?.file || '导入失败'
      throw new Error(detail)
    }

    return result
  } catch (error) {
    console.error('导入出错:', error)
    throw error
  }
}
