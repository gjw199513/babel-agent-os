<script setup lang="ts">
// @ts-ignore
import { DynamicScroller, DynamicScrollerItem } from 'vue-virtual-scroller'
import 'vue-virtual-scroller/dist/vue-virtual-scroller.css'
import { computed, nextTick, onMounted, onUnmounted, type PropType, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import {
  useDebugChat,
  useDeleteDebugConversation,
  useGetDebugConversationMessagesWithPage,
  useStopDebugChat,
} from '@/hooks/use-chat-service'
import { useGenerateSuggestedQuestions } from '@/hooks/use-ai'
import { useAccountStore } from '@/stores/account'
import HumanMessage from '@/components/HumanMessage.vue'
import AiMessage from '@/components/AiMessage.vue'
import PreviewAttachment from '@/components/preview/PreviewAttachment.vue'
import { Message } from '@arco-design/web-vue'
import { QueueEvent } from '@/config'
import { getUserRuntimeConfigs } from '@/services/runtime'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import {
  checkImageText,
  extractDocumentText,
  recognizeImageText,
  uploadFile,
  uploadImage,
} from '@/services/upload-file'

const { t } = useI18n()

// 定义类型
interface ApiResponse<T> {
  data: T
  status: number
  statusText: string
}

interface CheckImageTextData {
  has_text: boolean
  file_name: string
}

interface RecognizeImageTextData {
  text: string
  file_name: string
}

interface ExtractDocumentTextData {
  text: string
  file_name: string
}

// 定义文档类型
interface Document {
  name: string
  type: string
  url?: string
}

// 定义消息类型
interface ChatMessage {
  id: string
  conversation_id: string
  query: string
  displayQuery?: string // 添加用于显示的查询属性
  image_urls: string[]
  documents?: Document[] // 添加文档属性
  answer: string
  total_token_count: number
  latency: number
  agent_thoughts: {
    id: string
    position: number
    event: string
    thought: string
    observation: string
    tool: string
    tool_input: Record<string, any>
    skill_usage?: {
      status: 'used' | 'error' | 'empty'
      skill_id?: string
      skill_name?: string
      path?: string
    }
    latency: number
    created_at: number
  }[]
  created_at: number
}

// 为Window对象添加自定义属性的类型声明
declare global {
  interface Window {
    _imageOcrResults: Record<string, { text: string; fileName: string }>
    _imageUrlToOriginalFileName: Record<string, string>
  }
}

// 1.定义自定义组件所需数据
const route = useRoute()
const props = defineProps({
  app: {
    type: Object,
    default: () => {
      return {}
    },
    required: true,
  },
  suggested_after_answer: {
    type: Object as PropType<{ enable: boolean }>,
    default: () => {
      return { enable: true }
    },
    required: true,
  },
  opening_statement: { type: String, default: '', required: true },
  opening_questions: { type: Array as PropType<string[]>, default: () => [], required: true },
  text_to_speech: {
    type: Object,
    default: () => {
      return {
        enable: false,
        auto_play: false,
        voice: 'echo',
      }
    },
    required: false,
  },
})
const query = ref('')
const image_urls = ref<string[]>([])
const file_urls = ref<string[]>([]) // 新增：文件URLs数组
const fileInput = ref<any>(null)
const uploadFileLoading = ref(false)
const isDraggingAttachment = ref(false)
let dragEnterDepth = 0
const message_id = ref('')
const task_id = ref('')
const scroller = ref<any>(null)
const scrollHeight = ref(0)
const accountStore = useAccountStore()
const {
  loading: deleteDebugConversationLoading, //
  handleDeleteDebugConversation,
} = useDeleteDebugConversation()
const {
  loading: getDebugConversationMessagesWithPageLoading,
  messages,
  loadDebugConversationMessages,
} = useGetDebugConversationMessagesWithPage()
const { loading: debugChatLoading, handleDebugChat } = useDebugChat()
const { loading: stopDebugChatLoading, handleStopDebugChat } = useStopDebugChat()
const { suggested_questions, handleGenerateSuggestedQuestions } = useGenerateSuggestedQuestions()
const extractedDocText = ref('') // 添加变量存储提取的文档文本内容
const docFiles = ref<Array<{ name: string; type: string; url?: string }>>([]) // 添加变量存储文档文件信息

// 添加文件处理状态跟踪
const processingFiles = ref<Record<string, { name: string; type: string }>>({}) // 记录正在处理中的文件
const getProcessingFileNames = computed(() =>
  Object.values(processingFiles.value).map((file) => file.name),
)
const isProcessingFiles = computed(() => Object.keys(processingFiles.value).length > 0)

// 添加文件名计数和UUID映射相关的状态
const fileNameCounter = ref<Record<string, number>>({}) // 记录文件名出现次数
const fileUUIDMap = ref<Record<string, string>>({}) // 文件名到UUID的映射
const hasNameConflict = ref(false) // 当前会话是否存在文件名冲突

// 添加模型特性状态
const modelFeatures = ref<string[]>([])

// 检查模型是否支持多模态输入
const hasImageInput = computed(() => {
  const hasFeature = modelFeatures.value.includes('image_input')
  return hasFeature
})

const runtimeModelSupportsImageInput = (config: Record<string, any>) => {
  const extra = config?.extra || {}
  if (Object.prototype.hasOwnProperty.call(extra, 'image_input')) return Boolean(extra.image_input)
  if (Object.prototype.hasOwnProperty.call(extra, 'vision')) return Boolean(extra.vision)
  if (Object.prototype.hasOwnProperty.call(extra, 'multimodal')) return Boolean(extra.multimodal)

  const modelName = String(config?.model_name || config?.model || '').toLowerCase()
  const providerStyle = String(config?.provider_style || extra?.provider_style || '').toLowerCase()
  if (providerStyle === 'gemini') return true

  return [
    'gpt-4o',
    'gpt-4.1',
    'gpt-5',
    'o3',
    'o4',
    'claude-3',
    'claude-4',
    'gemini',
    'moonshot-v1',
    'qwen-vl',
    'qwen2-vl',
    'qwen2.5-vl',
    'qwen-omni',
    'glm-4v',
    'glm-4.5v',
    'llava',
    'vision',
    'pixtral',
    'minicpm-v',
    'internvl',
  ].some((marker) => modelName.includes(marker))
}

const getRuntimeModelFeatures = (config: Record<string, any>) => {
  const features = ['agent_thought']
  const extra = config?.extra || {}
  if (extra.tool_call !== false) features.push('tool_call')
  if (runtimeModelSupportsImageInput(config)) features.push('image_input')
  return features
}

// 获取模型特性
const getModelFeatures = async () => {
  try {
    if (!props.app?.id) {
      return
    }

    // 获取chat_service_id
    const chatServiceId = props.app.id

    // 尝试从props.app获取model_config
    let provider = props.app?.model_config?.provider
    let model = props.app?.model_config?.model

    // 如果props.app中没有model_config，从draftChatServiceConfigForm中获取
    if (!provider || !model) {
      // 尝试从draft_chat_service_config API中获取模型配置
      try {
        const draftConfigResp = await fetch(
          `${import.meta.env.VITE_API_PREFIX}/chat-services/${chatServiceId}/draft-chat-service-config`,
        )
        if (draftConfigResp.ok) {
          const draftData = await draftConfigResp.json()
          if (draftData.code === 'success' && draftData.data?.model_config) {
            const runtimeConfigId = draftData.data.model_config.runtime_config_id
            if (runtimeConfigId) {
              const runtimeResp = await getUserRuntimeConfigs('chat_model')
              const runtimeConfig = runtimeResp.data.find((item) => item.id === runtimeConfigId)
              modelFeatures.value = getRuntimeModelFeatures({
                ...draftData.data.model_config,
                ...(runtimeConfig || {}),
              })
              return
            }
            provider = draftData.data.model_config.provider
            model = draftData.data.model_config.model
          }
        }
      } catch (error) {
        console.error('获取草稿配置失败:', error)
      }
    }

    if (!provider || !model) {
      return
    }

    // 获取模型配置信息
    const response = await fetch(
      `${import.meta.env.VITE_API_PREFIX}/language-models/${provider}/${model}`,
    )

    if (response.ok) {
      const data = await response.json()

      if (data.code === 'success' && data.data && Array.isArray(data.data.features)) {
        // 更新模型特性
        modelFeatures.value = [...data.data.features]
      }
    }
  } catch (error) {
    console.error('获取模型特性失败:', error)
  }
}

// 存储文件名计数的本地变量
const imageFileNameCounts = ref<Record<string, number>>({})
const docFileNameCounts = ref<Record<string, number>>({})

// 判断当前会话中是否存在同名文件
const checkFileNameConflicts = () => {
  // 图片文件名重复状态
  const imageFileNameMap: Record<string, number> = {}

  // 文档文件名重复状态
  const docFileNameMap: Record<string, number> = {}

  // 总文件名重复状态
  const allFileNameMap: Record<string, number> = { ...fileNameCounter.value }

  // 统计图片文件名重复情况
  image_urls.value.forEach((url) => {
    const urlParts = url.split('/')
    const fileName = urlParts[urlParts.length - 1]
    imageFileNameMap[fileName] = (imageFileNameMap[fileName] || 0) + 1
  })

  // 统计文档文件名重复情况
  docFiles.value.forEach((doc) => {
    docFileNameMap[doc.name] = (docFileNameMap[doc.name] || 0) + 1
  })

  // 将统计结果保存到本地变量
  imageFileNameCounts.value = imageFileNameMap
  docFileNameCounts.value = docFileNameMap

  // 总文件名是否有重复
  const hasDuplicate = Object.values(allFileNameMap).some((count) => count > 1)
  hasNameConflict.value = hasDuplicate

  return hasDuplicate
}

// 从文件URL中提取UUID
const extractUuidFromUrl = (url: string): string => {
  if (!url) return ''

  // 从URL中提取文件名（最后一个/之后的内容）
  const lastSlashIndex = url.lastIndexOf('/')
  if (lastSlashIndex === -1) return ''

  // 获取文件名（例如：507c9248-a89d-4d98-b088-263d3412fbe5.png）
  const filename = url.substring(lastSlashIndex + 1)

  // 去掉文件扩展名部分，保留UUID
  const lastDotIndex = filename.lastIndexOf('.')
  if (lastDotIndex === -1) return filename

  // 返回文件名中的UUID部分（不含扩展名）
  return filename.substring(0, lastDotIndex)
}

// 创建系统提示模板，只在有同名文件时使用
const getSystemPrompt = () => {
  // 如果没有文件名冲突，直接返回空
  if (!hasNameConflict.value) {
    return ''
  }

  // 如果模型支持多模态，检查是否只有图片文件重名
  if (hasImageInput.value) {
    // 检查是否有文档文件重名
    const hasDocNameConflict = Object.values(docFileNameCounts.value).some((count) => count > 1)

    // 如果只有图片文件重名（文档文件没有重名），且模型支持多模态，则不添加提示词
    if (!hasDocNameConflict) {
      return ''
    }
  }

  // 其他情况需要添加提示词
  return `注意：本次对话中有同名文件，为区分它们，文件名后会添加<UUID>标记（如"file.pdf<abc123>"）。回答时请只引用没有<UUID>部分的原始文件名。`
}

// 检查是否为系统提示内容
const isSystemPrompt = (text: string): boolean => {
  // 完全匹配系统提示
  const systemPromptText = getSystemPrompt()
  return !!systemPromptText && text === systemPromptText
}

// 从查询中移除系统提示
const removeSystemPromptFromQuery = (query: string): string => {
  const systemPromptText = getSystemPrompt()
  if (!systemPromptText) return query

  // 使用isSystemPrompt检查开头部分是否为完整的系统提示
  const lines = query.split('\n\n')
  if (lines.length >= 2 && isSystemPrompt(lines[0])) {
    // 只有完全匹配的系统提示才会被移除
    return lines.slice(1).join('\n\n')
  }

  return query
}

// 构建带UUID标识的文件名（仅用于同名文件）
const buildFileNameWithUUID = (fileName: string, uuid: string): string => {
  // 如果没有文件名冲突或没有UUID，则直接返回原始文件名
  if (!fileName || !uuid || fileNameCounter.value[fileName] <= 1) {
    return fileName
  }

  // 对于多模态模型的特殊处理
  if (hasImageInput.value) {
    // 检查是否为图片文件
    const isImageFile = fileName.match(/\.(jpg|jpeg|png|gif|webp)$/i) !== null

    // 检查是否只有图片文件重名（文档文件没有重名）
    const hasDocNameConflict = Object.values(docFileNameCounts.value).some((count) => count > 1)

    // 如果是图片文件且文档没有重名，不添加UUID
    if (isImageFile && !hasDocNameConflict) {
      return fileName
    }
  }

  // 其他情况添加UUID
  return `${fileName}<${uuid}>`
}

// 从带UUID标识的文件名中提取原始文件名
const extractOriginalFileName = (fileNameWithUUID: string): string => {
  if (!fileNameWithUUID) return ''

  // 如果是多模态模型，不需要处理UUID部分
  if (hasImageInput.value) {
    return fileNameWithUUID
  }

  const parts = fileNameWithUUID.split('<')
  return parts[0]
}

// 将messages中的消息都作为ChatMessage类型处理
const chatMessages = messages as unknown as typeof ref<ChatMessage[]>

// 计算所有附件的数量
const totalAttachments = computed(() => {
  return image_urls.value.length + docFiles.value.length
})

const removeDocFile = (idx: number) => {
  docFiles.value.splice(idx, 1)
  file_urls.value.splice(idx, 1)
}

// 2.定义保存滚动高度函数
const saveScrollHeight = () => {
  scrollHeight.value = scroller.value.$el.scrollHeight
}

// 3.定义还原滚动高度函数
const restoreScrollPosition = () => {
  scroller.value.$el.scrollTop = scroller.value.$el.scrollHeight - scrollHeight.value
}

// 4.定义滚动函数
const handleScroll = async (event: UIEvent) => {
  const { scrollTop } = event.target as HTMLElement
  if (scrollTop <= 0 && !getDebugConversationMessagesWithPageLoading.value) {
    saveScrollHeight()
    await loadDebugConversationMessages(String(route.params?.chat_service_id), false)
    // 处理新加载消息的文档信息
    processMessagesDocuments()
    restoreScrollPosition()
  }
}

// 定义清空输入数据的函数
const clearInputData = () => {
  query.value = ''
  image_urls.value = []
  file_urls.value = []
  docFiles.value = []
  extractedDocText.value = ''
  // 清理预存的OCR结果
  clearOcrResults()
  // 清理处理中的文件状态
  processingFiles.value = {}
}

// 清理预存的OCR结果
const clearOcrResults = () => {
  if (window._imageOcrResults) {
    // 只清理与当前页面关联的图片OCR结果
    for (const imageUrl of image_urls.value) {
      if (window._imageOcrResults[imageUrl]) {
        delete window._imageOcrResults[imageUrl]
      }
    }
  }
}

// 处理同名文件，为它们添加UUID标识
const processFileNames = (fileUrls: string[]) => {
  // 如果没有文件名重复，直接返回原始列表
  if (!hasNameConflict.value) return fileUrls

  // 提取文件名和URL的映射关系
  const fileNameMap: Record<string, string[]> = {}
  fileUrls.forEach((url) => {
    const urlParts = url.split('/')
    const fileName = urlParts[urlParts.length - 1]
    const uuid = extractUuidFromUrl(url)

    if (!fileNameMap[fileName]) {
      fileNameMap[fileName] = []
    }
    fileNameMap[fileName].push(url)
  })

  // 处理重复文件名
  const processedUrls: string[] = []
  fileUrls.forEach((url) => {
    const urlParts = url.split('/')
    const fileName = urlParts[urlParts.length - 1]
    const uuid = extractUuidFromUrl(url)

    // 如果是重复文件名且不是第一个出现的实例，添加UUID标识
    if (fileNameMap[fileName].length > 1 && fileNameMap[fileName][0] !== url) {
      processedUrls.push(`${fileName}<${uuid}>`)
    } else {
      processedUrls.push(fileName)
    }
  })

  return processedUrls
}

const updateCurrentMessageStats = (data: Record<string, any>) => {
  const currentMessage = messages.value[0]
  if (!currentMessage) return

  const latency = Number(data?.latency)
  if (Number.isFinite(latency) && latency > 0) {
    currentMessage.latency = latency
  }

  const totalTokenCount = Number(data?.total_token_count)
  if (Number.isFinite(totalTokenCount) && totalTokenCount > 0) {
    currentMessage.total_token_count = totalTokenCount
  }
}

// 5.定义输入框提交函数
const handleSubmit = async () => {
  // 5.1 检测是否录入了query，如果没有则结束
  if (query.value.trim() === '' && image_urls.value.length === 0) {
    Message.warning('用户提问不能为空')
    return
  }

  // 5.2 检测上次提问是否结束，如果没结束不能发起新提问
  if (debugChatLoading.value) {
    Message.warning('上一次提问还未结束，请稍等')
    return
  }

  // 5.3 检测是否有文件正在处理中
  if (isProcessingFiles.value) {
    Message.warning(`${getProcessingFileNames.value.join('、')}未处理完成，稍后才可以发送消息`)
    return
  }

  // 5.4 满足条件，处理正式提问的前置工作，涵盖：清空建议问题、删除消息id、任务id
  suggested_questions.value = []
  message_id.value = ''
  task_id.value = ''

  // 5.5 往消息列表中添加基础人类消息
  const newMessage: any = {
    id: '',
    conversation_id: '',
    query: query.value,
    image_urls: image_urls.value,
    answer: '',
    total_token_count: 0,
    latency: 0,
    agent_thoughts: [],
    created_at: 0,
  }

  // 添加额外属性
  newMessage.documents = docFiles.value
  newMessage.displayQuery = query.value
  newMessage.file_urls = file_urls.value // 存储但不在UI中重复显示

  // 插入消息
  messages.value.unshift(newMessage)

  // 保存当前输入数据
  let humanQuery = query.value
  let displayQuery = query.value
  const humanImageUrls = [...image_urls.value]
  const humanFileUrls = [...file_urls.value]
  const docContent = extractedDocText.value
  const documents = [...docFiles.value]

  // 清空输入区域
  clearInputData()

  // 5.5 初始化推理过程数据，并清空输入数据
  let position = 0

  // 如果有提取的文档内容，添加到查询中
  if (docContent) {
    // 如果原始查询非空，添加换行符
    if (humanQuery) {
      humanQuery += '\n\n'
    }
    // 添加文档内容到查询中 - docContent现在可能包含多个文档的内容
    humanQuery += docContent
    // 提交后清空文档内容，但保留文档列表用于显示
    extractedDocText.value = ''
    // 不清空docFiles，保留用于UI显示
  }

  // 处理文档文字内容显示问题 - 如果查询中包含"[文档:"标记，则只显示标记之前的内容
  if (humanQuery.includes('[文档:') || humanQuery.includes('[图片(')) {
    // 查找第一个出现的解析标记的位置
    const docIndex = humanQuery.indexOf('[文档:')
    const imgIndex = humanQuery.indexOf('[图片(')

    // 找到最先出现的标记
    let cutIndex = -1
    if (docIndex !== -1 && imgIndex !== -1) {
      cutIndex = Math.min(docIndex, imgIndex)
    } else if (docIndex !== -1) {
      cutIndex = docIndex
    } else if (imgIndex !== -1) {
      cutIndex = imgIndex
    }

    if (cutIndex !== -1) {
      displayQuery = humanQuery.substring(0, cutIndex).trim()
    }
  }

  // 5.5.1 检查是否需要OCR处理图片
  if (!hasImageInput.value && humanImageUrls.length > 0) {
    try {
      // 依次处理每张图片，优先使用预先存储的OCR结果
      for (const imageUrl of humanImageUrls) {
        // 首先检查是否有预先存储的OCR结果
        if (window._imageOcrResults && window._imageOcrResults[imageUrl]) {
          // 如果有预先存储的OCR结果，直接使用
          const ocrResult = window._imageOcrResults[imageUrl]

          // 如果原始查询非空，添加换行符
          if (humanQuery) {
            humanQuery += '\n\n'
          }

          // 添加OCR结果到查询中
          humanQuery += `[图片(${ocrResult.fileName})文字内容]:\n${ocrResult.text}`
        } else {
          // 如果没有预先存储的OCR结果，进行实时OCR识别（作为备用）
          try {
            // 调用OCR服务识别图片文字
            const ocrResp = (await recognizeImageText(
              imageUrl,
            )) as ApiResponse<RecognizeImageTextData>

            // 如果识别到文字，保存到临时变量以便后续处理
            if (ocrResp.data && ocrResp.data.text) {
              // 获取相关变量
              const originalFileName =
                window._imageUrlToOriginalFileName && window._imageUrlToOriginalFileName[imageUrl]
                  ? window._imageUrlToOriginalFileName[imageUrl]
                  : 'image.jpg'
              const uuid = extractUuidFromUrl(imageUrl)

              // 准备文件名，如有必要添加UUID标识
              let processedFileName = originalFileName
              if (
                !hasImageInput.value &&
                hasNameConflict.value &&
                fileNameCounter.value[originalFileName] > 1
              ) {
                processedFileName = `${originalFileName}<${uuid}>`
              }

              // 将识别出的文本存储在图片URL的属性中，以便发送时使用
              // 创建一个临时存储对象如果它不存在
              window._imageOcrResults = window._imageOcrResults || {}
              window._imageOcrResults[imageUrl] = {
                text: ocrResp.data.text,
                fileName: processedFileName,
              }

              // 如果原始查询非空，添加换行符
              if (humanQuery) {
                humanQuery += '\n\n'
              }

              // 添加OCR结果到查询中
              humanQuery += `[图片(${processedFileName})文字内容]:\n${ocrResp.data.text}`

              // Message.success('图片文字识别完成')
            } else if (
              ocrResp.status === 200 &&
              ((ocrResp.data &&
                typeof ocrResp.data === 'object' &&
                'code' in ocrResp.data &&
                ocrResp.data.code === 'fail') ||
                (ocrResp.data && typeof ocrResp.data === 'object' && 'error' in ocrResp.data) ||
                (ocrResp.data &&
                  typeof ocrResp.data === 'object' &&
                  'message' in ocrResp.data &&
                  typeof ocrResp.data.message === 'string' &&
                  ocrResp.data.message.includes('Error')))
            ) {
              // 如果文字提取失败，从上传列表中删除该图片
              Message.error('图片文字提取失败，已从上传列表移除')

              // 从图片列表中移除
              const index = image_urls.value.indexOf(imageUrl)
              if (index !== -1) {
                image_urls.value.splice(index, 1)
              }

              // 减少文件名计数
              const originalFileName =
                window._imageUrlToOriginalFileName && window._imageUrlToOriginalFileName[imageUrl]
                  ? window._imageUrlToOriginalFileName[imageUrl]
                  : 'image.jpg'
              if (fileNameCounter.value[originalFileName] > 0) {
                fileNameCounter.value[originalFileName]--
              }

              // 如果需要，重新检查文件名冲突状态
              checkFileNameConflicts()
            } else {
              Message.warning('未能从图片中识别出文字')
            }
          } catch (error) {
            console.error('OCR识别失败:', error)
            // OCR失败继续处理下一张图片
          }
        }
      }
    } catch (error) {
      console.error('OCR处理失败:', error)
    }
  } else if (hasImageInput.value && humanImageUrls.length > 0) {
    // 如果支持多模态，则直接使用图片URL，不进行OCR处理
  }

  // 获取系统提示（只在有同名文件时添加）
  const systemPrompt = getSystemPrompt()

  // 如果有系统提示，添加到query前面
  let fullQuery = humanQuery
  if (systemPrompt && !isSystemPrompt(humanQuery)) {
    fullQuery = `${systemPrompt}\n\n${humanQuery}`
  }

  // 保留原始显示查询，不包含系统提示词
  const displayQueryFinal = displayQuery

  // 处理图片URL，为同名图片添加UUID标识
  const processedImageUrls = humanImageUrls // 直接使用完整URL

  // 处理文件URL，为同名文件添加UUID标识
  const processedFileUrls = humanFileUrls // 直接使用完整URL

  // 5.6 调用hooks发起请求
  await handleDebugChat(
    props.app?.id,
    fullQuery, // 使用包含系统提示的完整查询
    processedImageUrls,
    processedFileUrls,
    (event_response) => {
      // 5.7 提取流式事件响应数据以及事件名称
      const data = event_response?.data
      const event = data?.event || event_response?.event
      const event_id = data?.id
      let agent_thoughts = messages.value[0].agent_thoughts
      updateCurrentMessageStats(data)

      // 5.8 初始化数据检测与赋值
      if (message_id.value === '' && data?.message_id) {
        task_id.value = data?.task_id
        message_id.value = data?.message_id
        messages.value[0].id = data?.message_id
        messages.value[0].conversation_id = data?.conversation_id

        // 确保扩展属性被保留
        const messageObj = messages.value[0] as any
        if (!messageObj.displayQuery) {
          messageObj.displayQuery = removeSystemPromptFromQuery(displayQueryFinal)
        }
        if (!messageObj.documents && documents.length > 0) {
          messageObj.documents = documents
        }
        if (!messageObj.file_urls && humanFileUrls.length > 0) {
          messageObj.file_urls = humanFileUrls
        }
      }

      // 5.9 循环处理得到的事件，记录除ping之外的事件
      if (event !== QueueEvent.ping) {
        // 5.10 除了agent_message数据为叠加，其他均为覆盖
        if (event === QueueEvent.agentMessage) {
          // 5.11 获取数据索引并检测是否存在
          const agent_thought_idx = agent_thoughts.findIndex((item) => item?.id === event_id)

          // 5.12 数据不存在则添加
          if (agent_thought_idx === -1) {
            position += 1
            agent_thoughts.push({
              id: event_id,
              position: position,
              event: data?.event,
              thought: data?.thought,
              observation: data?.observation,
              tool: data?.tool,
              tool_input: data?.tool_input,
              skill_usage: data?.skill_usage,
              latency: data?.latency,
              created_at: 0,
            })
          } else {
            // 5.13 存在数据则叠加
            agent_thoughts[agent_thought_idx] = {
              ...agent_thoughts[agent_thought_idx],
              thought: agent_thoughts[agent_thought_idx]?.thought + data?.thought,
              latency: data?.latency,
            }
          }

          // 5.14 更新/添加answer答案
          messages.value[0].answer += data?.thought
        } else if (event === QueueEvent.error) {
          // 5.15 事件为error，将错误信息(observation)填充到消息答案中进行展示
          messages.value[0].answer = data?.observation
        } else if (event === QueueEvent.timeout) {
          // 5.16 事件为timeout，则人工提示超时信息
          messages.value[0].answer = '当前Agent执行已超时，无法得到答案，请重试'
        } else {
          // 5.15 处理其他类型的事件，直接填充覆盖数据
          position += 1
          agent_thoughts.push({
            id: event_id,
            position: position,
            event: data?.event,
            thought: data?.thought,
            observation: data?.observation,
            tool: data?.tool,
            tool_input: data?.tool_input,
            skill_usage: data?.skill_usage,
            latency: data?.latency,
            created_at: 0,
          })
        }

        // 5.16 更新agent_thoughts
        messages.value[0].agent_thoughts = agent_thoughts

        scroller.value.scrollToBottom()
      }
    },
  )

  // 5.7 判断是否开启建议问题生成，如果开启了则发起api请求获取数据
  if (props.suggested_after_answer.enable && message_id.value) {
    handleGenerateSuggestedQuestions(message_id.value)
    setTimeout(() => scroller.value && scroller.value.scrollToBottom(), 100)
  }
}

// 6.定义停止调试会话函数
const handleStop = async () => {
  // 6.1 如果没有任务id或者未在加载中，则直接停止
  if (task_id.value === '' || !debugChatLoading.value) return

  // 6.2 调用api接口中断请求
  await handleStopDebugChat(props.app?.id, task_id.value)

  // 清理OCR结果
  clearOcrResults()
}

// 7.定义问题提交函数
const handleSubmitQuestion = async (question: string) => {
  // 1.将问题同步到query中
  query.value = question

  // 2.触发handleSubmit函数
  await handleSubmit()
}

// 8.定义文件上传触发器 - 重新编写为统一的上传入口
const triggerFileInput = () => {
  // 1.检测上传的附件数量是否超过5
  if (image_urls.value.length + docFiles.value.length >= 5) {
    Message.error(t('chat.attachmentLimit'))
    return
  }

  // 2.满足条件触发上传
  fileInput.value.click()
}

const hasDragFiles = (event: DragEvent) => {
  return Array.from(event.dataTransfer?.types || []).includes('Files')
}

const handleAttachmentDragEnter = (event: DragEvent) => {
  if (!hasDragFiles(event)) return
  event.preventDefault()
  dragEnterDepth += 1
  isDraggingAttachment.value = true
}

const handleAttachmentDragOver = (event: DragEvent) => {
  if (!hasDragFiles(event)) return
  event.preventDefault()
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'copy'
  }
  isDraggingAttachment.value = true
}

const handleAttachmentDragLeave = (event: DragEvent) => {
  if (!hasDragFiles(event)) return
  event.preventDefault()
  dragEnterDepth = Math.max(0, dragEnterDepth - 1)
  if (dragEnterDepth === 0) {
    isDraggingAttachment.value = false
  }
}

const resetAttachmentDragState = () => {
  dragEnterDepth = 0
  isDraggingAttachment.value = false
}

// 9.定义文件变化监听器 - 修改为同时处理图片和文档文件
const handleSelectedFile = async (selectedFile: File) => {
  // 1.判断是否在上传中
  if (uploadFileLoading.value) return
  if (image_urls.value.length + docFiles.value.length >= 5) {
    Message.error(t('chat.attachmentLimit'))
    return
  }

  if (selectedFile) {
    try {
      uploadFileLoading.value = true

      // 3.根据文件类型判断处理方式
      const fileType = selectedFile.type.toLowerCase()

      // 判断是否为图片文件
      if (fileType.startsWith('image/')) {
        // 保存原始文件名，用于后续处理
        const originalFileName = selectedFile.name

        // 处理图片文件
        const resp = await uploadImage(selectedFile)
        const imageUrl = resp.data.image_url

        // 提取UUID并建立映射关系
        const uuid = extractUuidFromUrl(imageUrl)

        // 创建一个额外的映射：imageUrl -> originalFileName，这样OCR处理时可以查找
        // 注意：这里实现为全局对象以确保OCR时依然可以找到原始文件名
        window._imageUrlToOriginalFileName = window._imageUrlToOriginalFileName || {}
        window._imageUrlToOriginalFileName[imageUrl] = originalFileName

        // 更新文件名计数
        fileNameCounter.value[originalFileName] = (fileNameCounter.value[originalFileName] || 0) + 1
        // 记录UUID映射
        fileUUIDMap.value[originalFileName] = uuid

        // 检查会话中是否有文件名冲突
        checkFileNameConflicts()

        // 检查附件总数
        if (image_urls.value.length + docFiles.value.length >= 5) {
          Message.error(t('chat.attachmentLimit'))
          uploadFileLoading.value = false
          return
        }

        // 添加到图片列表 - 立即显示图标
        image_urls.value.push(imageUrl)
        Message.success('上传图片成功')

        // 重置上传按钮状态，使其可点击
        uploadFileLoading.value = false

        // 5.如果模型不支持多模态，需要检测图片是否包含文字并立即进行OCR识别
        if (!hasImageInput.value) {
          // 添加到处理中的文件列表
          processingFiles.value[imageUrl] = {
            name: originalFileName,
            type: 'image',
          }

          try {
            // 调用新增的图片文字检测API
            const checkResp = (await checkImageText(imageUrl)) as ApiResponse<CheckImageTextData>

            // 如果图片不包含文字，提示用户
            if (!checkResp.data.has_text) {
              Message.error('当前模型不支持非文字图片，请上传包含文字的图片')
              // 从图片列表中移除
              const index = image_urls.value.indexOf(imageUrl)
              if (index !== -1) {
                image_urls.value.splice(index, 1)
              }
              // 从处理中文件列表移除
              delete processingFiles.value[imageUrl]
              return
            }

            // 图片包含文字，立即进行OCR识别
            const ocrResp = (await recognizeImageText(
              imageUrl,
            )) as ApiResponse<RecognizeImageTextData>

            // 如果识别到文字，保存到临时变量以便后续处理
            if (ocrResp.data && ocrResp.data.text) {
              // 准备文件名，如有必要添加UUID标识
              let processedFileName = originalFileName
              if (
                !hasImageInput.value &&
                hasNameConflict.value &&
                fileNameCounter.value[originalFileName] > 1
              ) {
                processedFileName = `${originalFileName}<${uuid}>`
              }

              // 将识别出的文本存储在图片URL的属性中，以便发送时使用
              // 创建一个临时存储对象如果它不存在
              window._imageOcrResults = window._imageOcrResults || {}
              window._imageOcrResults[imageUrl] = {
                text: ocrResp.data.text,
                fileName: processedFileName,
              }
            } else if (
              ocrResp.status === 200 &&
              ((ocrResp.data &&
                typeof ocrResp.data === 'object' &&
                'code' in ocrResp.data &&
                ocrResp.data.code === 'fail') ||
                (ocrResp.data && typeof ocrResp.data === 'object' && 'error' in ocrResp.data) ||
                (ocrResp.data &&
                  typeof ocrResp.data === 'object' &&
                  'message' in ocrResp.data &&
                  typeof ocrResp.data.message === 'string' &&
                  ocrResp.data.message.includes('Error')))
            ) {
              // 如果文字提取失败，从上传列表中删除该图片
              Message.error('图片文字提取失败，已从上传列表移除')

              // 从图片列表中移除
              const index = image_urls.value.indexOf(imageUrl)
              if (index !== -1) {
                image_urls.value.splice(index, 1)
              }

              // 减少文件名计数
              if (fileNameCounter.value[originalFileName] > 0) {
                fileNameCounter.value[originalFileName]--
              }

              // 如果需要，重新检查文件名冲突状态
              checkFileNameConflicts()
            } else {
              Message.warning('未能从图片中识别出文字')
            }
          } catch (error) {
            console.error('检测图片文字失败:', error)
            // 检测失败时依然允许上传，不阻断流程
          } finally {
            // 无论成功失败，都从处理中文件列表移除
            delete processingFiles.value[imageUrl]
          }
        } else {
          // 模型支持多模态，不进行OCR处理，直接使用图片
        }
      } else {
        // 处理文档文件 - 包括PDF、Word、Text等非图片文件
        const resp = await uploadFile(selectedFile)

        // 使用file_url作为主要链接
        const fileUrl = resp.data.file_url
        const fileKey = resp.data.key

        // 保存原始文件名并提取UUID
        const originalFileName = selectedFile.name
        const uuid = extractUuidFromUrl(fileUrl)

        // 更新文件名计数
        fileNameCounter.value[originalFileName] = (fileNameCounter.value[originalFileName] || 0) + 1
        // 记录UUID映射
        fileUUIDMap.value[originalFileName] = uuid

        // 创建一个额外的映射：fileUrl -> originalFileName，类似图片处理
        window._imageUrlToOriginalFileName = window._imageUrlToOriginalFileName || {}
        window._imageUrlToOriginalFileName[fileUrl] = originalFileName

        // 检查会话中是否有文件名冲突
        checkFileNameConflicts()

        // 将URL添加到file_urls数组
        file_urls.value.push(fileUrl)

        // 检查附件总数
        if (image_urls.value.length + docFiles.value.length >= 5) {
          Message.error(t('chat.attachmentLimit'))
          uploadFileLoading.value = false
          return
        }

        // 立即添加文档到文档列表，显示图标
        docFiles.value.push({
          name: originalFileName,
          type: selectedFile.type,
          url: fileUrl,
        })

        // 提示上传成功
        Message.success('文件上传成功')

        // 重置上传按钮状态，使其可点击
        uploadFileLoading.value = false

        // 添加到处理中的文件列表
        processingFiles.value[fileUrl] = {
          name: originalFileName,
          type: 'document',
        }

        // 使用文档提取API提取文档中的文字
        try {
          // Message.info('正在提取文档文字内容...')

          // 调用文档文字提取服务
          const extractResp = (await extractDocumentText(
            fileKey,
          )) as ApiResponse<ExtractDocumentTextData>

          // 如果成功提取到文字，保存到临时变量中，不显示在输入框
          if (extractResp.data && extractResp.data.text) {
            // 优先从映射中获取原始文件名
            let fileName = originalFileName
            if (window._imageUrlToOriginalFileName && window._imageUrlToOriginalFileName[fileUrl]) {
              fileName = window._imageUrlToOriginalFileName[fileUrl]
            }

            // 准备文件名，如有必要添加UUID标识
            let processedFileName = fileName
            if (
              !hasImageInput.value &&
              hasNameConflict.value &&
              fileNameCounter.value[fileName] > 1
            ) {
              processedFileName = `${fileName}<${uuid}>`
            }

            // 将提取的文本追加到临时变量中，确保每个文件内容都被保留
            if (extractedDocText.value) {
              extractedDocText.value += '\n\n'
            }
            extractedDocText.value += `[文档(${processedFileName})文字内容]:\n${extractResp.data.text}`

            // Message.success('文档文字提取完成')
          } else if (
            extractResp.status === 200 &&
            ((extractResp.data &&
              typeof extractResp.data === 'object' &&
              'code' in extractResp.data &&
              extractResp.data.code === 'fail') ||
              (extractResp.data &&
                typeof extractResp.data === 'object' &&
                'error' in extractResp.data) ||
              (extractResp.data &&
                typeof extractResp.data === 'object' &&
                'message' in extractResp.data &&
                typeof extractResp.data.message === 'string' &&
                extractResp.data.message.includes('Error')) ||
              (typeof extractResp.data === 'string' &&
                (extractResp.data as string).includes('Error')))
          ) {
            // 如果文档提取失败，从上传列表中删除该文档
            Message.error('文档文字提取失败，已从上传列表移除')

            // 从文件URL列表中移除
            const fileIndex = file_urls.value.indexOf(fileUrl)
            if (fileIndex !== -1) {
              file_urls.value.splice(fileIndex, 1)
            }

            // 从文档列表中移除
            for (let i = 0; i < docFiles.value.length; i++) {
              if (docFiles.value[i].name === originalFileName) {
                docFiles.value.splice(i, 1)
                break
              }
            }

            // 减少文件名计数
            if (fileNameCounter.value[originalFileName] > 0) {
              fileNameCounter.value[originalFileName]--
            }

            // 如果需要，重新检查文件名冲突状态
            checkFileNameConflicts()
          } else {
            Message.warning('未能从文档中提取到文字内容')
          }
        } catch (error) {
          console.error('提取文档文字失败:', error)
          Message.error('文档文字提取失败，已从上传列表移除')

          // 提取失败时也从上传列表中删除该文档
          const fileIndex = file_urls.value.indexOf(fileUrl)
          if (fileIndex !== -1) {
            file_urls.value.splice(fileIndex, 1)
          }

          // 从文档列表中移除
          for (let i = 0; i < docFiles.value.length; i++) {
            if (docFiles.value[i].name === originalFileName) {
              docFiles.value.splice(i, 1)
              break
            }
          }

          // 减少文件名计数
          if (fileNameCounter.value[originalFileName] > 0) {
            fileNameCounter.value[originalFileName]--
          }

          // 如果需要，重新检查文件名冲突状态
          checkFileNameConflicts()
        } finally {
          // 无论成功失败，都从处理中文件列表移除
          delete processingFiles.value[fileUrl]
        }
      }
    } catch (error) {
      console.error('文件上传失败:', error)
      Message.error('文件上传失败，请重试')
      uploadFileLoading.value = false
    }
  }
}

const handleFileChange = async (event: Event) => {
  const input = event.target as HTMLInputElement
  const selectedFile = input.files?.[0]
  if (selectedFile) {
    await handleSelectedFile(selectedFile)
  }
  input.value = ''
}

const handleAttachmentDrop = async (event: DragEvent) => {
  if (!hasDragFiles(event)) return
  event.preventDefault()
  resetAttachmentDragState()
  const selectedFile = event.dataTransfer?.files?.[0]
  if (!selectedFile) return
  await handleSelectedFile(selectedFile)
}

// 创建一个提取文档信息的函数
const extractDocumentInfoFromQuery = (query: string) => {
  // 首先移除系统提示部分
  let processedQuery = removeSystemPromptFromQuery(query)

  const result: {
    documents: Array<{ name: string; type: string; uuid: string; order: number }>
    images: Array<{ url: string; uuid: string; order: number }>
    displayQuery: string
  } = {
    documents: [],
    images: [],
    displayQuery: processedQuery,
  }

  // 如果不包含文档或图片标记，直接返回
  if (!processedQuery.includes('[文档(') && !processedQuery.includes('[图片(')) {
    return result
  }

  // 提取文档信息
  const docRegex = /\[文档\(([^)]+)\)文字内容\]:/g
  let match
  let lastIndex = 0
  let order = 0

  while ((match = docRegex.exec(processedQuery)) !== null) {
    // 如果是第一个匹配，更新显示内容
    if (lastIndex === 0) {
      result.displayQuery = processedQuery.substring(0, match.index).trim()
    }

    // 处理文档名称（可能包含UUID标识）
    let docName = match[1]
    let uuid = ''

    // 检查是否包含UUID标识
    if (docName.includes('<')) {
      const parts = docName.split('<')
      docName = parts[0] // 原始文件名
      if (parts[1] && parts[1].endsWith('>')) {
        uuid = parts[1].substring(0, parts[1].length - 1) // 去掉结尾的'>'
      }
    } else {
      // 判断是否是UUID格式（没有文件扩展名的情况）
      const uuidPattern =
        /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?:\.[a-z]+)?$/i
      if (uuidPattern.test(docName)) {
        uuid = docName.split('.')[0] // 提取UUID部分
        // 尝试从fileUUIDMap中查找原始文件名
        for (const [origName, mappedUuid] of Object.entries(fileUUIDMap.value)) {
          if (mappedUuid === uuid || docName.includes(mappedUuid)) {
            docName = origName
            break
          }
        }
      } else {
        // 尝试从fileUUIDMap中查找UUID
        uuid = fileUUIDMap.value[docName] || ''
      }
    }

    // 尝试从全局映射中查找原始文件名
    if (window._imageUrlToOriginalFileName) {
      for (const [fileUrl, origName] of Object.entries(window._imageUrlToOriginalFileName)) {
        // 如果URL包含相同UUID，使用映射中的原始文件名
        if (fileUrl.includes(uuid)) {
          docName = origName
          break
        }
      }
    }

    // 添加文档信息
    const fileExt = docName.split('.').pop()?.toLowerCase() || ''

    // 推测类型
    let docType = 'application/octet-stream'
    if (['pdf'].includes(fileExt)) {
      docType = 'application/pdf'
    } else if (['doc', 'docx'].includes(fileExt)) {
      docType = 'application/msword'
    } else if (['xls', 'xlsx'].includes(fileExt)) {
      docType = 'application/vnd.ms-excel'
    } else if (['txt'].includes(fileExt)) {
      docType = 'text/plain'
    } else if (['md'].includes(fileExt)) {
      docType = 'text/markdown'
    }

    result.documents.push({
      name: docName,
      type: docType,
      uuid: uuid,
      order: order++,
    })

    lastIndex = match.index + match[0].length
  }

  // 提取图片信息
  const imgRegex = /\[图片\(([^)]+)\)文字内容\]:/g

  while ((match = imgRegex.exec(processedQuery)) !== null) {
    // 如果还没有提取显示查询，并且这是第一个匹配
    if (lastIndex === 0) {
      result.displayQuery = processedQuery.substring(0, match.index).trim()
    }

    // 处理图片名称（可能包含UUID标识）
    let imgName = match[1]
    let uuid = ''

    // 检查是否包含UUID标识
    if (imgName.includes('<')) {
      const parts = imgName.split('<')
      imgName = parts[0] // 原始文件名
      if (parts[1] && parts[1].endsWith('>')) {
        uuid = parts[1].substring(0, parts[1].length - 1) // 去掉结尾的'>'
      }
    } else {
      // 判断是否是UUID格式（没有文件扩展名的情况）
      const uuidPattern =
        /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(?:png|jpg|jpeg|gif|webp)/i
      if (uuidPattern.test(imgName)) {
        uuid = imgName.split('.')[0] // 提取UUID部分
        // 尝试从fileUUIDMap中查找原始文件名
        for (const [origName, mappedUuid] of Object.entries(fileUUIDMap.value)) {
          if (mappedUuid === uuid || imgName.includes(mappedUuid)) {
            imgName = origName
            break
          }
        }
      } else {
        // 尝试从fileUUIDMap中查找UUID
        uuid = fileUUIDMap.value[imgName] || ''
      }
    }

    result.images.push({
      url: imgName,
      uuid: uuid,
      order: order++,
    })
  }

  return result
}

// 处理消息中的文档信息
const processMessagesDocuments = () => {
  // 处理消息，添加文档信息
  messages.value.forEach((message) => {
    // 首先处理query，移除可能的系统提示
    let processedQuery = message.query

    // 使用专门的函数移除系统提示
    processedQuery = removeSystemPromptFromQuery(processedQuery)

    // 从query提取文件信息和顺序
    const { documents, images, displayQuery } = extractDocumentInfoFromQuery(processedQuery)

    // 创建文件UUID到顺序的映射
    const orderMap = new Map()

    // 记录文档顺序
    documents.forEach((doc) => {
      if (doc.uuid) {
        orderMap.set(doc.uuid, doc.order)
      }
    })

    // 记录图片顺序
    images.forEach((img) => {
      if (img.uuid) {
        orderMap.set(img.uuid, img.order)
      }
    })

    // 如果消息中已经有documents属性，则跳过创建但进行排序
    if ((message as any).documents) {
      // 对现有文档进行排序
      const docs = [...(message as any).documents]
      const messageFileUrls = Array.isArray((message as any).file_urls)
        ? ((message as any).file_urls as string[])
        : []

      docs.forEach((doc, idx) => {
        if (!doc.url && messageFileUrls[idx]) {
          doc.url = messageFileUrls[idx]
        }
      })

      // 检查并尝试从window._imageUrlToOriginalFileName更新文件名
      if (window._imageUrlToOriginalFileName) {
        for (const doc of docs) {
          // 如果文件是通过URL引用的，尝试查找原始文件名
          if ((message as any).file_urls) {
            for (const fileUrl of (message as any).file_urls) {
              if (window._imageUrlToOriginalFileName[fileUrl]) {
                // 如果URL的UUID和文档UUID匹配，则使用映射中的原始文件名
                const fileUuid = extractUuidFromUrl(fileUrl)
                const docUuid = fileUUIDMap.value[doc.name] || ''
                if (fileUuid === docUuid) {
                  doc.name = window._imageUrlToOriginalFileName[fileUrl]
                  doc.url = fileUrl
                  break
                }
              }
            }
          }
        }
      }

      docs.sort((a, b) => {
        const uuidA = fileUUIDMap.value[a.name] || ''
        const uuidB = fileUUIDMap.value[b.name] || ''

        // 如果两个文件都在orderMap中，按照query中的顺序排序
        if (orderMap.has(uuidA) && orderMap.has(uuidB)) {
          return orderMap.get(uuidA) - orderMap.get(uuidB)
        }

        // 如果只有一个文件在orderMap中，将其排在前面
        if (orderMap.has(uuidA)) return -1
        if (orderMap.has(uuidB)) return 1

        // 如果都不在orderMap中，保持原顺序
        return 0
      })
      ;(message as any).documents = docs
    } else if (documents.length > 0) {
      // 如果消息中没有documents属性但提取到了文档信息，则创建
      const messageFileUrls = Array.isArray((message as any).file_urls)
        ? ((message as any).file_urls as string[])
        : []
      const docs = documents.map((doc, idx) => {
        // 尝试使用原始文件名
        let originalName = doc.name
        let fileUrl = messageFileUrls[idx] || ''
        // 检查file_urls中是否有匹配的文件URL
        if ((message as any).file_urls && window._imageUrlToOriginalFileName) {
          for (const candidateFileUrl of (message as any).file_urls) {
            // 如果URL的UUID和文档UUID匹配，使用映射中的原始文件名
            if (
              window._imageUrlToOriginalFileName[candidateFileUrl] &&
              doc.uuid === extractUuidFromUrl(candidateFileUrl)
            ) {
              originalName = window._imageUrlToOriginalFileName[candidateFileUrl]
              fileUrl = candidateFileUrl
              break
            }
          }
        }
        return {
          name: originalName,
          type: doc.type,
          url: fileUrl,
        }
      })

      ;(message as any).documents = docs
    }

    // 对图片URL进行排序（如果有）
    if (message.image_urls && message.image_urls.length > 0) {
      const sortedUrls = [...message.image_urls]
      sortedUrls.sort((a, b) => {
        const uuidA = extractUuidFromUrl(a)
        const uuidB = extractUuidFromUrl(b)

        if (orderMap.has(uuidA) && orderMap.has(uuidB)) {
          return orderMap.get(uuidA) - orderMap.get(uuidB)
        }

        if (orderMap.has(uuidA)) return -1
        if (orderMap.has(uuidB)) return 1

        return 0
      })

      message.image_urls = sortedUrls
    }

    // 添加显示查询，确保不包含系统提示内容
    if (!(message as any).displayQuery) {
      ;(message as any).displayQuery = displayQuery
    } else {
      // 确保已有的displayQuery也不包含系统提示
      ;(message as any).displayQuery = removeSystemPromptFromQuery((message as any).displayQuery)
    }
  })
}

// 重写onMounted函数，在加载消息后处理文档信息
onMounted(async () => {
  await loadDebugConversationMessages(String(route.params?.chat_service_id), true)
  // 处理文档信息
  processMessagesDocuments()

  // 获取模型特性
  await getModelFeatures()

  await nextTick(() => {
    // 确保在视图更新完成后执行滚动操作
    if (scroller.value) {
      scroller.value.scrollToBottom()
    }
  })
})

// 监听app变化，重新获取模型特性
watch(
  () => props.app,
  async (newValue) => {
    if (newValue?.id && newValue?.model_config) {
      await getModelFeatures()
    }
  },
  { deep: true },
)

// 11.页面卸载后停止播放
onUnmounted(() => {
  // 清理OCR结果
  clearOcrResults()
})
</script>

<template>
  <div class="">
    <!-- 历史对话列表 -->
    <div
      v-if="messages.length > 0"
      :class="`flex flex-col px-6 ${totalAttachments > 0 ? 'h-[calc(100vh-288px)]' : 'h-[calc(100vh-238px)]'}`"
    >
      <dynamic-scroller
        ref="scroller"
        :items="messages.slice().reverse()"
        :min-item-size="1"
        @scroll="handleScroll"
        class="h-full preview-debug-chat__scroller"
      >
        <template v-slot="{ item, active }">
          <dynamic-scroller-item :item="item" :active="active" :data-index="item.id">
            <div class="flex flex-col gap-6 py-6">
              <human-message
                :query="(item as any).displayQuery || removeSystemPromptFromQuery(item.query)"
                :image_urls="item.image_urls"
                :file_urls="(item as any).file_urls || []"
                :documents="(item as any).documents || []"
                :account="accountStore.account"
              />
              <ai-message
                :message_id="item.id"
                :enable_text_to_speech="false"
                :agent_thoughts="item.agent_thoughts"
                :answer="item.answer"
                :app="props.app"
                :suggested_questions="item.id === message_id ? suggested_questions : []"
                :loading="item.id === message_id && debugChatLoading"
                :latency="item.latency"
                :total_token_count="item.total_token_count"
                message_class="!bg-gray-100"
                @select-suggested-question="handleSubmitQuestion"
              />
            </div>
          </dynamic-scroller-item>
        </template>
      </dynamic-scroller>
      <!-- 停止调试会话 -->
      <div v-if="task_id && debugChatLoading" class="h-[50px] flex items-center justify-center">
        <a-button :loading="stopDebugChatLoading" class="rounded-lg px-2" @click="handleStop">
          <template #icon>
            <icon-poweroff />
          </template>
          停止响应
        </a-button>
      </div>
    </div>
    <!-- 对话列表为空时展示的对话开场白 -->
    <div
      v-else
      :class="`flex flex-col p-6 gap-2 items-center justify-center ${totalAttachments > 0 ? 'h-[calc(100vh-288px)]' : 'h-[calc(100vh-238px)]'}`"
    >
      <!-- 对话式服务图标与名称 -->
      <div class="flex flex-col items-center gap-2">
        <WorkbenchAssetVisual
          :name="props.app?.name || '对话式服务'"
          :image="props.app?.icon"
          :size="48"
        />
        <div class="text-lg text-gray-700">{{ props.app?.name }}</div>
      </div>
      <!-- 对话开场白 -->
      <div
        v-if="props.opening_statement"
        class="bg-gray-100 w-full px-4 py-3 rounded-lg text-gray-700"
      >
        {{ props.opening_statement }}
      </div>
      <!-- 开场白建议问题 -->
      <div class="flex items-center flex-wrap gap-2 w-full">
        <div
          v-for="(opening_question, idx) in props.opening_questions.filter(
            (item) => item.trim() !== '',
          )"
          :key="idx"
          class="px-4 py-1.5 border rounded-lg text-gray-700 cursor-pointer hover:bg-gray-50"
          @click="async () => await handleSubmitQuestion(opening_question)"
        >
          {{ opening_question }}
        </div>
      </div>
    </div>
    <!-- 对话输入框 -->
    <div class="w-full flex flex-col flex-shrink-0">
      <!-- 顶部输入框 -->
      <div class="px-6 flex items-center gap-4">
        <!-- 清除按钮 -->
        <a-button
          :loading="deleteDebugConversationLoading"
          class="flex-shrink-0 !text-gray-700"
          type="text"
          shape="circle"
          @click="
            async () => {
              // 1.先调用停止响应接口
              await handleStop()

              // 2.调用api接口清空会话
              await handleDeleteDebugConversation(props.app?.id)

              // 3.重新获取数据
              await loadDebugConversationMessages(props.app?.id, true)

              // 4.处理新加载消息的文档信息
              processMessagesDocuments()
            }
          "
        >
          <template #icon>
            <icon-brush :size="16" stroke-linecap="round" stroke-linejoin="round" />
          </template>
        </a-button>
        <!-- 输入框组件 -->
        <div
          class="chat-attachment-dropzone flex flex-col justify-center gap-2 px-4 flex-1 border border-gray-200 rounded-[24px] py-2 bg-white"
          :class="{ 'is-dragging': isDraggingAttachment }"
          @dragenter="handleAttachmentDragEnter"
          @dragover="handleAttachmentDragOver"
          @dragleave="handleAttachmentDragLeave"
          @drop="handleAttachmentDrop"
        >
          <div v-if="isDraggingAttachment" class="chat-attachment-dropzone__hint">
            <icon-file :size="16" />
            <span>{{ t('chat.dropAttachmentToUpload') }}</span>
          </div>
          <!-- 附件列表 - 合并图片和文档在一个区域显示 -->
          <div v-if="totalAttachments > 0" class="flex items-center gap-2 flex-wrap mb-2">
            <!-- 图片附件 -->
            <template v-for="(image_url, idx) in image_urls" :key="`img-${idx}`">
              <div class="w-10 h-10 relative rounded-lg overflow-hidden group">
                <a-image :src="image_url" :width="40" height="40" fit="cover" />
                <div
                  class="pointer-events-none hidden group-hover:flex items-center justify-center bg-gray-700/50 w-10 h-10 absolute top-0"
                >
                  <icon-close
                    class="pointer-events-auto text-white"
                    @click.stop="() => image_urls.splice(idx, 1)"
                  />
                </div>
              </div>
            </template>

            <!-- 文档附件 -->
            <template v-for="(doc, idx) in docFiles" :key="`doc-${idx}`">
              <preview-attachment :file="doc" removable @remove="removeDocFile(idx)" />
            </template>
          </div>

          <!-- 输入框，与附件列表分开 -->
          <div class="flex items-center gap-2 w-full">
            <input
              v-model="query"
              type="text"
              class="flex-1 outline-0"
              :placeholder="t('chat.sendMessage')"
              @keyup.enter="handleSubmit"
            />
            <!-- 上传图片输入框 -->
            <input
              type="file"
              ref="fileInput"
              accept="image/*,.pdf,.doc,.docx,.txt,.md,.csv,.xlsx,.pptx,.html"
              @change="handleFileChange"
              class="hidden"
            />
            <!-- 统一的附件上传按钮 -->
            <a-button
              :loading="uploadFileLoading"
              size="mini"
              type="text"
              shape="circle"
              class="!text-gray-700"
              @click="triggerFileInput"
              :title="t('chat.uploadAttachment')"
            >
              <template #icon>
                <icon-file :size="18" />
              </template>
            </a-button>
            <!-- 发送按钮和处理状态提示 -->
            <a-tooltip
              v-if="isProcessingFiles"
              :content="`${getProcessingFileNames.join('、')}未处理完成，稍后才可以发送消息`"
            >
              <a-button
                :loading="debugChatLoading"
                type="text"
                shape="circle"
                class="!text-gray-700"
                @click="handleSubmit"
                :disabled="isProcessingFiles"
              >
                <template #icon>
                  <icon-send :size="16" :class="isProcessingFiles ? 'text-orange-500' : ''" />
                </template>
              </a-button>
            </a-tooltip>
            <a-button
              v-else
              :loading="debugChatLoading"
              type="text"
              shape="circle"
              class="!text-gray-700"
              @click="handleSubmit"
            >
              <template #icon>
                <icon-send :size="16" />
              </template>
            </a-button>
          </div>
        </div>
      </div>
      <!-- 底部提示信息 -->
      <div class="text-center text-gray-500 text-xs py-4">
        {{ t('home.aiDisclaimer') }}
      </div>
    </div>
  </div>
</template>

<style scoped>
.preview-debug-chat__scroller {
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-color: rgb(var(--gray-4)) transparent;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
}

.preview-debug-chat__scroller::-webkit-scrollbar {
  width: 8px;
}

.preview-debug-chat__scroller::-webkit-scrollbar-thumb {
  background: rgb(var(--gray-4));
  border: 2px solid transparent;
  border-radius: 999px;
  background-clip: content-box;
}

.preview-debug-chat__scroller::-webkit-scrollbar-thumb:hover {
  background-color: rgb(var(--gray-5));
}

.chat-attachment-dropzone {
  position: relative;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease,
    background-color 0.16s ease;
}

.chat-attachment-dropzone.is-dragging {
  border-color: rgb(var(--primary-6));
  background: rgba(var(--primary-1), 0.72);
  box-shadow: 0 0 0 3px rgba(var(--primary-6), 0.12);
}

.chat-attachment-dropzone__hint {
  pointer-events: none;
  position: absolute;
  inset: 6px;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border: 1px dashed rgb(var(--primary-6));
  border-radius: 18px;
  background: rgba(var(--color-bg-2), 0.9);
  color: rgb(var(--primary-6));
  font-size: 13px;
  font-weight: 500;
}
</style>
