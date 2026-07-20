<script setup lang="ts">
import { computed, onMounted, type PropType, ref } from 'vue'
import { type GetDraftChatServiceConfigResponse } from '@/models/chat-service'
import { useUpdateDraftChatServiceConfig } from '@/hooks/use-chat-service'
import { useGetApiTool, useGetApiToolProvidersWithPage } from '@/hooks/use-tool'
import { useGetMcpTool, useGetMcpToolProvidersWithPage } from '@/hooks/use-mcp-tool'
import { useGetBuiltinTool, useGetBuiltinTools, useGetCategories } from '@/hooks/use-builtin-tool'
import { getUserConfigurationProfiles } from '@/services/user-configuration'
import { getToolProvider, getToolProvidersWithPage } from '@/services/tool'
import { typeMap } from '@/config'
import { Message } from '@arco-design/web-vue'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import { useRouter } from 'vue-router'
import { openRouteInNewTab } from '@/utils/open-in-new-tab'

// 1.定义自定义组件所需数据
const props = defineProps({
  chat_service_id: { type: String, default: '', required: true },
  tools: {
    type: Array as PropType<GetDraftChatServiceConfigResponse['data']['tools']>,
    default: () => [],
    required: true,
  },
})
const emits = defineEmits(['update:tools'])
const router = useRouter()
const { loading: updateDraftChatServiceConfigLoading, handleUpdateDraftChatServiceConfig } =
  useUpdateDraftChatServiceConfig()
const { loading: getApiToolLoading, api_tool, loadApiTool } = useGetApiTool()
const {
  loading: getApiToolProvidersLoading,
  paginator,
  api_tool_providers,
  loadApiToolProviders,
} = useGetApiToolProvidersWithPage()
const { loading: getMcpToolLoading, mcp_tool, loadMcpTool } = useGetMcpTool()
const {
  loading: getMcpToolProvidersLoading,
  paginator: mcpPaginator,
  mcp_tool_providers,
  loadMcpToolProviders,
} = useGetMcpToolProvidersWithPage()
const { loading: getBuiltinToolLoading, builtin_tool, loadBuiltinTool } = useGetBuiltinTool()
const { categories, loadCategories } = useGetCategories()
const { builtin_tools, loadBuiltinTools } = useGetBuiltinTools()
const cli_tool_providers = ref<Record<string, any>[]>([])
const getCliToolProvidersLoading = ref(false)
const toolInfoModalVisible = ref(false)
const toolInfoNavType = ref('info')
const toolInfo = ref<Record<string, any>>({})
const toolInfoIdx = ref(-1)
const toolInfoSettingForm = ref<Record<string, any>>({})
const toolConfigurationProfiles = ref<
  Array<{ id: string; display_name: string; enabled: boolean }>
>([])
const toolsModalVisible = ref(false)
const toolsActivateType = ref('api_tool')
const toolsActivateCategory = ref('all')
const computedBuiltinTools = computed(() => {
  if (toolsActivateCategory.value === 'all') return builtin_tools.value
  return builtin_tools.value.filter((item: any) => item.category === toolsActivateCategory.value)
})

const openToolCreator = (createType: 'tool' | 'mcp_tool' | 'cli_tool') => {
  toolsModalVisible.value = false
  openRouteInNewTab(router, {
    name: 'space-tools-list',
    query: { create_type: createType },
  })
}

const loadCliToolProviders = async () => {
  try {
    getCliToolProvidersLoading.value = true
    const response = await getToolProvidersWithPage(1, 100, '', 'cli')
    cli_tool_providers.value = response.data.list
  } finally {
    getCliToolProvidersLoading.value = false
  }
}

const cliInputsFromSchema = (schema: Record<string, any> = {}) =>
  Object.entries(schema.properties || {}).map(([name, definition]: [string, any]) => ({
    name,
    type: definition.type || 'string',
    description: definition.description || '',
    required: (schema.required || []).includes(name),
  }))

const formatCliRiskReports = (reports: Array<Record<string, any>> = []) =>
  reports
    .map((item) => item.label || item.code)
    .filter(Boolean)
    .join('、')

const showReadOnlyToolInfo = (tool: Record<string, any>) => {
  toolInfo.value = {
    type: 'readonly_tool',
    provider: { ...tool.provider },
    tool: {
      ...tool.tool,
      inputs: Array.isArray(tool.tool?.inputs) ? tool.tool.inputs : [],
      params: [],
    },
  }
  toolInfoModalVisible.value = true
}

// 2.定义显示工具设置模态窗
const handleShowToolInfoModal = async (idx: number) => {
  // 2.1 获取当前选中的工具
  if (idx === -1) return
  const tool = props.tools[idx]
  if (!tool?.provider || !tool?.tool) {
    Message.error('工具配置不完整，请刷新后重试')
    return
  }

  toolInfoIdx.value = idx
  toolInfo.value = {}
  toolInfoSettingForm.value = {}

  try {
    // 2.2 检测不同的工具类型调用不同API接口
    if (tool.type === 'builtin_tool') {
      await loadBuiltinTool(tool.provider.name, tool.tool.name)
      toolInfo.value = {
        type: 'builtin_tool',
        configuration_namespace: builtin_tool.value.configuration_namespace || '',
        provider: {
          id: builtin_tool.value.provider.name,
          icon: '',
          name: builtin_tool.value.provider.name,
          label: builtin_tool.value.provider.label,
          description: builtin_tool.value.provider.description,
        },
        tool: {
          id: builtin_tool.value.name,
          name: builtin_tool.value.name,
          label: builtin_tool.value.label,
          description: builtin_tool.value.description,
          inputs: builtin_tool.value.inputs,
          params: builtin_tool.value.params,
        },
      }
      if (toolInfo.value.configuration_namespace) {
        const response = await getUserConfigurationProfiles(toolInfo.value.configuration_namespace)
        toolConfigurationProfiles.value = response.data.filter((profile) => profile.enabled)
      } else {
        toolConfigurationProfiles.value = []
      }
    } else if (
      (tool.type === 'provider_tool' && tool.provider.source_type === 'api') ||
      tool.type === 'api_tool'
    ) {
      await loadApiTool(tool.provider.id, tool.tool.name)
      toolInfo.value = {
        type: 'provider_tool',
        provider: {
          id: api_tool.value.provider.id,
          icon: api_tool.value.provider.icon,
          name: api_tool.value.provider.name,
          label: api_tool.value.provider.name,
          description: api_tool.value.provider.description,
        },
        tool: {
          id: api_tool.value.name,
          name: api_tool.value.name,
          label: api_tool.value.name,
          description: api_tool.value.description,
          inputs: api_tool.value.inputs,
          params: [],
        },
      }
    } else if (tool.type === 'provider_tool') {
      const response = await getToolProvider(tool.provider.id)
      const provider = response.data
      const cliTool = provider.tools.find(
        (item) => item.id === tool.tool.id || item.name === tool.tool.name,
      )
      const inputSchema = cliTool?.input_schema || {}
      toolInfo.value = {
        type: 'provider_tool',
        provider: {
          id: provider.id,
          icon: '',
          name: provider.name,
          label: provider.name,
          description: provider.description,
          source_type: provider.source_type,
          executable: provider.config?.executable || provider.url || '',
          risk_reports: provider.config?.risk_reports || [],
        },
        tool: {
          id: cliTool?.id || tool.tool.id,
          name: cliTool?.name || tool.tool.name,
          label: cliTool?.name || tool.tool.label,
          description: cliTool?.description || tool.tool.description,
          inputs: cliInputsFromSchema(inputSchema),
          params: [],
          effect: cliTool?.metadata?.effect || 'read',
          argv: cliTool?.metadata?.argv || [],
        },
      }
    } else if (
      (tool.type === 'provider_tool' && tool.provider.source_type === 'mcp') ||
      tool.type === 'mcp_tool'
    ) {
      await loadMcpTool(tool.provider.id, tool.tool.name)
      toolInfo.value = {
        type: 'provider_tool',
        provider: {
          id: mcp_tool.value.provider.id,
          icon: '',
          name: mcp_tool.value.provider.name,
          label: mcp_tool.value.provider.name,
          description: mcp_tool.value.provider.description,
        },
        tool: {
          id: mcp_tool.value.name,
          name: mcp_tool.value.name,
          label: mcp_tool.value.name,
          description: mcp_tool.value.description,
          inputs: mcp_tool.value.inputs,
          params: [],
        },
      }
    }

    if (!toolInfo.value.tool) showReadOnlyToolInfo(tool)

    // 2.3 更新工具设置表单，从草稿中获取配置，如果没有则设置默认值
    const toolParams = Array.isArray(toolInfo.value.tool?.params) ? toolInfo.value.tool.params : []
    const params = tool.tool.params || {}
    toolParams.forEach((param: any) => {
      toolInfoSettingForm.value[param.name] = params[param.name] ?? param.default
    })

    // 2.4 显示模态窗
    toolInfoModalVisible.value = true
  } catch (error) {
    console.error('Failed to load tool details', error)
    showReadOnlyToolInfo(tool)
    Message.warning('完整参数暂时无法读取，已展示当前关联的工具信息')
  }
}

// 3.定义关闭工具设置模态窗
const handleCancelToolInfoModal = () => {
  toolInfoIdx.value = -1
  toolInfoModalVisible.value = false
  toolInfoNavType.value = 'info'
}

// 4.定义提交工具设置模态窗
const handleSubmitToolInfo = async () => {
  // 4.1 获取当前工具信息
  const tool = props.tools[toolInfoIdx.value]
  if (!tool || toolInfo.value.type !== 'builtin_tool') {
    // 4.2 自定义工具则直接关闭模态窗
    handleCancelToolInfoModal()
    return
  }

  // 4.3 更新草稿配置
  const newTools = [...props.tools]
  newTools[toolInfoIdx.value]['tool']['params'] = toolInfoSettingForm.value
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    tools: newTools.map((item) => {
      return {
        type: item.type,
        params: item['tool']['params'],
        provider_id: item['provider']['id'],
        tool_id: item['tool']['id'],
      }
    }),
  })

  // 4.4 更新成功触发同步事件
  emits('update:tools', newTools)

  // 4.5 关闭模态窗
  handleCancelToolInfoModal()
}

// 5.删除工具处理器
const handleDeleteTool = async (idx: number) => {
  // 5.1 提取props中的数据
  const newTools = [...props.tools]

  // 5.2 剔除数据
  newTools.splice(idx, 1)

  // 5.3 更新提交表单
  await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
    tools: newTools.map((item) => {
      return {
        type: item.type,
        params: item['tool']['params'],
        provider_id: item['provider']['id'],
        tool_id: item['tool']['id'],
      }
    }),
  })

  // 5.4 触发时间更新props
  emits('update:tools', newTools)
}

// 6.定义显示工具列表模态窗
const handleShowToolsModal = async () => {
  // 6.1 显示模态窗
  toolsModalVisible.value = true

  // 6.2 调用API接口获取响应
  await loadApiToolProviders(true)
  await loadMcpToolProviders(true)
  await loadCliToolProviders()
  await loadBuiltinTools()
}

// 7.滚动加载工具列表
const handleScroll = async (event: UIEvent) => {
  // 1.获取滚动距离、可滚动的最大距离、客户端/浏览器窗口的高度
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement

  // 2.判断是否滑动到底部
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (toolsActivateType.value === 'api_tool' && getApiToolProvidersLoading.value) {
      return
    }
    if (toolsActivateType.value === 'mcp_tool' && getMcpToolProvidersLoading.value) {
      return
    }
    if (toolsActivateType.value === 'api_tool') {
      await loadApiToolProviders()
    } else if (toolsActivateType.value === 'mcp_tool') {
      await loadMcpToolProviders()
    }
  }
}

// 8.定义添加关联扩展处理器
const handleSelectTool = async (provider_idx: number, tool_idx: number) => {
  // 8.1 根据不同的类型获取特定的工具信息
  let selectTool: any = {}
  if (toolsActivateType.value === 'api_tool') {
    const apiToolProvider = api_tool_providers.value[provider_idx]
    const apiTool = apiToolProvider['tools'][tool_idx]
    selectTool = {
      type: 'provider_tool',
      provider: {
        id: apiToolProvider.id,
        source_type: 'api',
        name: apiToolProvider.name,
        label: apiToolProvider.name,
        icon: apiToolProvider.icon,
        description: apiToolProvider.description,
      },
      tool: {
        id: apiTool.id,
        name: apiTool.name,
        label: apiTool.name,
        description: apiTool.description,
        params: {},
      },
    }
  } else if (toolsActivateType.value === 'mcp_tool') {
    const mcpToolProvider = mcp_tool_providers.value[provider_idx]
    const mcpTool = mcpToolProvider['tools'][tool_idx]
    selectTool = {
      type: 'provider_tool',
      provider: {
        id: mcpToolProvider.id,
        source_type: 'mcp',
        name: mcpToolProvider.name,
        label: mcpToolProvider.name,
        icon: '',
        description: mcpToolProvider.description,
      },
      tool: {
        id: mcpTool.id,
        name: mcpTool.name,
        label: mcpTool.name,
        description: mcpTool.description,
        params: {},
      },
    }
  } else if (toolsActivateType.value === 'cli_tool') {
    const cliToolProvider = cli_tool_providers.value[provider_idx]
    const cliTool = cliToolProvider.tools[tool_idx]
    selectTool = {
      type: 'provider_tool',
      provider: {
        id: cliToolProvider.id,
        source_type: 'cli',
        name: cliToolProvider.name,
        label: cliToolProvider.name,
        icon: '',
        description: cliToolProvider.description,
      },
      tool: {
        id: cliTool.id,
        name: cliTool.name,
        label: cliTool.name,
        description: cliTool.description,
        params: {},
      },
    }
  } else {
    const builtinToolProvider = computedBuiltinTools.value[provider_idx]
    const builtinTool = builtinToolProvider['tools'][tool_idx]
    const params = builtinTool['params']
    selectTool = {
      type: 'builtin_tool',
      provider: {
        id: builtinToolProvider.name,
        name: builtinToolProvider.name,
        label: builtinToolProvider.label,
        icon: '',
        description: builtinToolProvider.description,
        configuration_namespace: builtinToolProvider.configuration_namespace || '',
      },
      tool: {
        id: builtinTool.name,
        name: builtinTool.name,
        label: builtinTool.label,
        description: builtinTool.description,
        params: params.reduce((newObj: any, item: any) => {
          newObj[item.name] = item.default
          return newObj
        }, {}),
      },
    }
  }

  // 8.3 检测是删除还是新增
  if (
    props.tools.some((item) => {
      return item.provider.id === selectTool.provider.id && item.tool.name === selectTool.tool.name
    })
  ) {
    // 8.4 删除关联的工具，筛选数据后更新
    const newTools = [...props.tools].filter((item) => {
      return item.provider.id !== selectTool.provider.id || item.tool.name !== selectTool.tool.name
    })
    await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
      tools: newTools.map((item) => {
        return {
          type: item.type,
          params: item.tool.params,
          provider_id: item.provider.id,
          tool_id: item.tool.id,
        }
      }),
    })

    // 8.5 双向更新数据，不关闭模态窗
    emits('update:tools', newTools)
    return
  } else {
    // 8.6 新增数据，检测关联插件数是否大于等于5
    if (props.tools.length >= 5) {
      Message.warning('一个Agent对话式服务最多关联5个扩展工具')
      return
    }

    // 8.7 添加数据后同步草稿配置
    const newTools = [...props.tools]
    newTools.push(selectTool)
    await handleUpdateDraftChatServiceConfig(props.chat_service_id, {
      tools: newTools.map((item) => {
        return {
          type: item.type,
          params: item.tool.params,
          provider_id: item.provider.id,
          tool_id: item.tool.id,
        }
      }),
    })

    // 8.8 双向更新数据，不关闭模态窗
    emits('update:tools', newTools)
  }
}

// 9.定义是否关联工具判断函数
const isToolSelected = (provider: Record<string, any>, tool: Record<string, any>) => {
  const providerId = provider.id ?? provider.name
  return props.tools.some((item) => item.provider.id === providerId && item.tool.name === tool.name)
}

const selectedToolLabel = (tool: Record<string, any>) =>
  `${tool.provider?.label || tool.provider?.name || '工具'} / ${tool.tool?.label || tool.tool?.name || '未命名工具'}`

onMounted(() => {
  // 加载内置工具分类
  loadCategories()
})
</script>

<template>
  <div class="">
    <!-- 折叠面板 -->
    <a-collapse-item key="tools" class="app-ability-item">
      <template #header>
        <div class="text-gray-700 font-bold">扩展工具</div>
      </template>
      <template #extra>
        <a-button size="mini" type="text" class="!text-gray-700" @click.stop="handleShowToolsModal">
          <template #icon>
            <icon-plus />
          </template>
        </a-button>
      </template>
      <div v-if="props.tools.length > 0" class="flex flex-col gap-1">
        <div
          v-for="(tool, idx) in props.tools"
          :key="idx"
          class="group flex cursor-pointer items-center justify-between rounded-lg border border-gray-200 bg-white p-3 transition-all hover:-translate-y-px hover:border-blue-300 hover:shadow-sm"
          role="button"
          tabindex="0"
          @click="handleShowToolsModal"
          @keydown.enter="handleShowToolsModal"
          @keydown.space.prevent="handleShowToolsModal"
        >
          <!-- 左侧工具信息 -->
          <div class="flex items-center gap-2">
            <!-- 图标 -->
            <WorkbenchAssetVisual
              :name="tool.provider.name || 'MCP'"
              :image="tool.provider.icon"
              :size="36"
            />
            <!-- 名称与描述信息 -->
            <div class="flex flex-col gap-1 min-w-0">
              <div
                class="flex items-center gap-2 text-gray-700 font-bold leading-[18px] line-clamp-1 break-all"
              >
                <a-tag v-if="tool.provider.source_type === 'cli'" size="small" color="arcoblue"
                  >CLI</a-tag
                >
                <span class="line-clamp-1 break-all"
                  >{{ tool.provider.label }} / {{ tool.tool.label }}</span
                >
                <span
                  class="inline-flex flex-shrink-0 items-center gap-1 rounded-full bg-blue-100 px-1.5 py-0.5 text-[10px] font-medium text-blue-700"
                >
                  <icon-check />
                  已绑定
                </span>
              </div>
              <div class="text-gray-500 text-xs line-clamp-1 break-all">
                {{ tool.provider.source_type === 'cli' ? '命令行操作：' : ''
                }}{{ tool.tool.description || '暂无描述' }}
              </div>
            </div>
          </div>
          <!-- 右侧按钮 -->
          <div class="flex items-center gap-1 flex-shrink-0 ml-2">
            <a-button
              :loading="
                getApiToolLoading ||
                getBuiltinToolLoading ||
                getMcpToolLoading ||
                getCliToolProvidersLoading
              "
              size="mini"
              type="text"
              class="!text-gray-700 rounded"
              title="设置工具"
              @click.stop="async () => await handleShowToolInfoModal(idx)"
            >
              <template #icon>
                <icon-settings :size="16" />
              </template>
            </a-button>
            <a-button
              :loading="updateDraftChatServiceConfigLoading"
              size="mini"
              type="text"
              class="!text-red-700 rounded"
              title="删除工具"
              @click.stop="async () => await handleDeleteTool(idx)"
            >
              <template #icon>
                <icon-delete :size="16" />
              </template>
            </a-button>
          </div>
        </div>
      </div>
      <div
        v-else
        class="rounded-lg border border-dashed border-gray-200 bg-gray-50 px-3 py-3 text-xs leading-[22px] text-gray-500"
      >
        <div>工具可以扩展对话服务的执行能力，例如调用 API、MCP 或本地工具。</div>
        <a-button
          size="mini"
          type="text"
          class="mt-1 !px-0 !text-blue-700"
          @click="handleShowToolsModal"
        >
          选择工具
          <template #icon><icon-right /></template>
        </a-button>
      </div>
    </a-collapse-item>
    <!-- 工具设置模态窗 -->
    <a-modal
      :visible="toolInfoModalVisible"
      hide-title
      :footer="false"
      class="tool-setting-modal"
      modal-class="h-[calc(100vh-32px)] right-4"
      @cancel="handleCancelToolInfoModal"
    >
      <!-- 顶部标题&关闭按钮 -->
      <div class="flex items-center justify-between mb-6">
        <!-- 左侧标题&导航 -->
        <div class="flex items-center">
          <!-- 工具信息 -->
          <div class="flex items-center gap-2">
            <WorkbenchAssetVisual
              :name="toolInfo?.provider?.name || 'MCP'"
              :image="toolInfo?.provider?.icon"
              :size="24"
              :square="false"
            />
            <div class="text-gray-700 font-bold max-w-[200px] line-clamp-1 break-all">
              {{ toolInfo?.tool?.label }}
            </div>
          </div>
          <!-- 分隔符 -->
          <div class="mx-4 text-gray-400">
            <icon-oblique-line :size="12" />
          </div>
          <!-- 导航菜单 -->
          <div class="flex items-center gap-6">
            <div
              :class="`text-gray-700 pt-1 cursor-pointer border-blue-700 hover:border-b-4 hover:font-bold transition-all ${toolInfoNavType === 'info' ? 'font-bold border-b-4' : ''}`"
              @click="toolInfoNavType = 'info'"
            >
              信息
            </div>
            <div
              v-if="toolInfo.type === 'builtin_tool' && toolInfo?.tool?.params?.length > 0"
              :class="`text-gray-700 pt-1 cursor-pointer border-blue-700 hover:border-b-4 hover:font-bold transition-all ${toolInfoNavType === 'setting' ? 'font-bold border-b-4' : ''}`"
              @click="toolInfoNavType = 'setting'"
            >
              设置
            </div>
          </div>
        </div>
        <!-- 右侧关闭按钮 -->
        <a-button size="mini" type="text" class="!text-gray-700" @click="handleCancelToolInfoModal">
          <template #icon>
            <icon-close />
          </template>
        </a-button>
      </div>
      <!-- 信息容器 -->
      <div
        v-if="toolInfoNavType === 'info'"
        class="h-[calc(100vh-170px)] pb-4 overflow-scroll scrollbar-w-none"
      >
        <!-- 工具描述 -->
        <div class="text-gray-70 font-bold mb-1">工具描述</div>
        <div class="text-gray-500 text-xs">{{ toolInfo?.tool?.description || '暂无描述' }}</div>
        <div
          v-if="toolInfo?.provider?.source_type === 'cli'"
          class="mt-3 p-3 rounded-lg bg-blue-50 text-xs text-gray-600"
        >
          <div class="flex items-center gap-2 mb-1">
            <a-tag size="small" color="arcoblue">CLI</a-tag>
            <span>可执行文件：{{ toolInfo?.provider?.executable }}</span>
          </div>
          <div class="flex items-center gap-2">
            <span>操作影响：</span>
            <a-tag
              size="small"
              :color="
                toolInfo?.tool?.effect === 'destructive'
                  ? 'red'
                  : toolInfo?.tool?.effect === 'write'
                    ? 'orange'
                    : 'green'
              "
            >
              {{ toolInfo?.tool?.effect || 'read' }}
            </a-tag>
          </div>
          <div v-if="toolInfo?.provider?.risk_reports?.length" class="mt-2 text-orange-700">
            风险提示：{{ formatCliRiskReports(toolInfo.provider.risk_reports) }}
          </div>
        </div>
        <div
          v-else-if="toolInfo?.provider?.source_type === 'worker'"
          class="mt-3 p-3 rounded-lg bg-blue-50 text-xs text-gray-600"
        >
          <div class="flex items-center gap-2">
            <a-tag size="small" color="arcoblue">本地执行</a-tag>
            <span>该工具由受控本地工作器提供。</span>
          </div>
        </div>
        <!-- 工具参数 -->
        <div v-if="toolInfo?.tool?.inputs?.length > 0" class="">
          <!-- 分隔符 -->
          <div class="flex items-center gap-2 my-4">
            <div class="text-xs font-bold text-gray-500">参数</div>
            <hr class="flex-1" />
          </div>
          <!-- 参数列表 -->
          <div class="flex flex-col gap-4">
            <div
              v-for="input in toolInfo?.tool?.inputs"
              :key="input.name"
              class="flex flex-col gap-2"
            >
              <!-- 上半部分 -->
              <div class="flex items-center gap-2 text-xs">
                <div class="text-gray-900 font-bold">{{ input.name }}</div>
                <div class="text-gray-500">{{ typeMap[input.type] }}</div>
                <div v-if="input.required" class="text-red-700">必填</div>
              </div>
              <!-- 参数描述信息 -->
              <div class="text-xs text-gray-500">{{ input.description }}</div>
            </div>
          </div>
        </div>
      </div>
      <!-- 设置容器 -->
      <div
        v-if="toolInfoNavType === 'setting'"
        class="h-[calc(100vh-170px)] pb-4 overflow-scroll scrollbar-w-none"
      >
        <a-form v-model:model="toolInfoSettingForm" layout="vertical" class="">
          <a-form-item
            v-for="param in toolInfo?.tool?.params"
            :key="param.name"
            :field="param.name"
          >
            <template #label>
              <div class="flex items-center gap-1">
                <div class="text-gray-700">{{ param.label }}</div>
                <div v-if="param.required" class="text-red-700">*</div>
                <a-tooltip :content="param.label">
                  <icon-info-circle />
                </a-tooltip>
              </div>
            </template>
            <a-select
              v-if="param.name === 'configuration_profile_id'"
              v-model:model-value="toolInfoSettingForm[param.name]"
              placeholder="请选择命名配置"
              :options="
                toolConfigurationProfiles.map((profile) => ({
                  label: profile.display_name,
                  value: profile.id,
                }))
              "
            />
            <a-select
              v-else-if="param.type === 'select'"
              :default-value="param.default"
              v-model:model-value="toolInfoSettingForm[param.name]"
              placeholder="请输入参数值"
              :options="param.options"
            />
            <a-input
              v-if="param.type === 'string'"
              placeholder="请输入参数值"
              v-model:model-value="toolInfoSettingForm[param.name]"
              :default-value="param.default"
            />
            <a-input-number
              v-if="param.type === 'number'"
              placeholder="请输入参数值"
              v-model:model-value="toolInfoSettingForm[param.name]"
              :default-value="param.default"
              :min="param.min"
              :max="param.max"
            />
            <a-radio-group
              v-if="param.type === 'boolean'"
              v-model:model-value="toolInfoSettingForm[param.name]"
              :default-value="param.default"
            >
              <a-radio :value="true">开启</a-radio>
              <a-radio :value="false">关闭</a-radio>
            </a-radio-group>
          </a-form-item>
        </a-form>
      </div>
      <!-- 底部按钮 -->
      <div class="flex items-center justify-between">
        <div class=""></div>
        <a-space :size="12">
          <a-button class="rounded-lg" @click="handleCancelToolInfoModal">取消</a-button>
          <a-button
            v-if="toolInfo.type === 'builtin_tool'"
            :loading="updateDraftChatServiceConfigLoading"
            type="primary"
            class="rounded-lg"
            @click="handleSubmitToolInfo"
          >
            保存
          </a-button>
          <a-button v-else type="primary" class="rounded-lg" @click="handleCancelToolInfoModal">
            关闭
          </a-button>
        </a-space>
      </div>
    </a-modal>
    <!-- 选择工具模态窗 -->
    <a-drawer
      v-model:visible="toolsModalVisible"
      :header="false"
      :footer="false"
      width="640px"
      unmount-on-close
    >
      <div class="flex w-full h-full">
        <!-- 左侧导航菜单 -->
        <div
          class="flex flex-col flex-shrink-0 bg-gray-50 w-[200px] h-full px-3 py-4 overflow-scroll scrollbar-w-none"
        >
          <!-- 标题 -->
          <div class="text-gray-900 font-bold text-lg mb-4">关联插件</div>
          <!-- 添加插件按钮 -->
          <a-button long type="primary" class="rounded-lg mb-5" @click="openToolCreator('tool')">
            创建自定义工具
          </a-button>
          <a-button long class="rounded-lg mb-5" @click="openToolCreator('mcp_tool')">
            添加 MCP 服务器
          </a-button>
          <a-button long class="rounded-lg mb-5" @click="openToolCreator('cli_tool')">
            添加 CLI 工具
          </a-button>
          <!-- 工具类别导航 -->
          <div class="flex flex-col gap-1 mb-4">
            <div
              :class="`rounded-lg h-8 leading-8 px-3 flex items-center gap-2 cursor-pointer hover:bg-white hover:text-blue-700 ${toolsActivateType === 'api_tool' ? 'text-blue-700 bg-white' : 'text-gray-700'}`"
              @click="toolsActivateType = 'api_tool'"
            >
              <icon-code />
              自定义工具
            </div>
            <div
              :class="`rounded-lg h-8 leading-8 px-3 flex items-center gap-2 cursor-pointer hover:bg-white hover:text-blue-700 ${toolsActivateType === 'builtin_tool' ? 'text-blue-700 bg-white' : 'text-gray-700'}`"
              @click="toolsActivateType = 'builtin_tool'"
            >
              <icon-translate />
              内置工具
            </div>
            <div
              :class="`rounded-lg h-8 leading-8 px-3 flex items-center gap-2 cursor-pointer hover:bg-white hover:text-blue-700 ${toolsActivateType === 'mcp_tool' ? 'text-blue-700 bg-white' : 'text-gray-700'}`"
              @click="toolsActivateType = 'mcp_tool'"
            >
              <icon-link />
              MCP 工具
            </div>
            <div
              :class="toolsActivateType === 'cli_tool' ? 'text-blue-700 bg-white' : 'text-gray-700'"
              class="rounded-lg h-8 leading-8 px-3 flex items-center gap-2 cursor-pointer hover:bg-white hover:text-blue-700"
              @click="toolsActivateType = 'cli_tool'"
            >
              <icon-code-square />
              CLI 工具
            </div>
          </div>
          <!-- 内置工具分类 -->
          <div v-if="toolsActivateType === 'builtin_tool'" class="">
            <!-- 分类标题 -->
            <div class="text-xs text-gray-500 mb-3">类别</div>
            <!-- 分类列表 -->
            <div class="flex flex-col gap-1">
              <!-- 所有类别 -->
              <div
                :class="`rounded-lg h-8 leading-8 px-3 flex items-center gap-2 cursor-pointer hover:bg-white hover:text-blue-700 ${toolsActivateCategory === 'all' ? 'text-blue-700 bg-white' : 'text-gray-700'}`"
                @click="toolsActivateCategory = 'all'"
              >
                <icon-chat-service />
                全部
              </div>
              <div
                v-for="category in categories"
                :key="category.name"
                :class="`rounded-lg h-8 leading-8 px-3 flex items-center gap-2 cursor-pointer hover:bg-white hover:text-blue-700 ${toolsActivateCategory === category.category ? 'text-blue-700 bg-white' : ' text-gray-700'}`"
                @click="toolsActivateCategory = category.category"
              >
                <span v-html="category.icon"></span>
                {{ category.name }}
              </div>
            </div>
          </div>
        </div>
        <!-- 右侧工具列表 -->
        <div class="flex-1 p-4">
          <!-- 标题与关闭按钮 -->
          <div class="w-full flex items-center justify-between gap-2 mb-7">
            <div class="text-lg font-bold text-gray-700">
              {{
                toolsActivateType === 'api_tool'
                  ? '自定义工具'
                  : toolsActivateType === 'builtin_tool'
                    ? '内置工具'
                    : toolsActivateType === 'mcp_tool'
                      ? 'MCP 工具'
                      : 'CLI 工具'
              }}
            </div>
            <a-button
              size="mini"
              type="text"
              class="!text-gray-700 ml-6"
              @click="() => (toolsModalVisible = false)"
            >
              <template #icon>
                <icon-close />
              </template>
            </a-button>
          </div>
          <div class="mb-4 rounded-lg border border-blue-100 bg-blue-50/60 px-3 py-2.5">
            <div class="flex items-center justify-between text-xs">
              <span class="font-semibold text-blue-800">当前已选</span>
              <span class="text-blue-600">{{ props.tools.length }} / 5 个工具</span>
            </div>
            <div v-if="props.tools.length" class="mt-2 flex flex-wrap gap-1.5">
              <span
                v-for="tool in props.tools"
                :key="`${tool.provider.id}-${tool.tool.name}`"
                class="inline-flex max-w-full items-center gap-1 rounded-full bg-white px-2 py-1 text-xs text-blue-800"
              >
                <icon-check class="flex-shrink-0" />
                <span class="truncate">{{ selectedToolLabel(tool) }}</span>
              </span>
            </div>
            <div v-else class="mt-1 text-xs text-blue-600">暂未关联工具</div>
          </div>
          <!-- 内置工具列表 -->
          <div
            v-if="toolsActivateType === 'builtin_tool'"
            class="h-[calc(100vh-130px)] overflow-scroll scrollbar-w-none"
          >
            <div
              v-for="(builtin_tool, builtin_tool_idx) in computedBuiltinTools"
              :key="builtin_tool.name"
              class="flex flex-col gap-3 mb-3"
            >
              <!-- 提供者信息 -->
              <div class="text-gray-900">{{ builtin_tool.label }}</div>
              <!-- 工具列表 -->
              <div class="flex flex-col gap-1">
                <div
                  v-for="(tool, tool_idx) in builtin_tool.tools"
                  :key="tool.name"
                  :class="`flex items-center justify-between px-2 h-8 rounded-lg cursor-pointer hover:bg-gray-50 group ${isToolSelected(builtin_tool, tool) ? 'bg-blue-50 border border-blue-700' : ''}`"
                  @click="async () => await handleSelectTool(builtin_tool_idx, tool_idx)"
                >
                  <!-- 工具信息 -->
                  <div class="flex items-center gap-2">
                    <WorkbenchAssetVisual
                      :name="builtin_tool.label || builtin_tool.name"
                      :size="20"
                      :square="false"
                    />
                    <div class="text-gray-900">{{ tool.label }}</div>
                    <span
                      v-if="isToolSelected(builtin_tool, tool)"
                      class="rounded-full bg-blue-100 px-2 py-0.5 text-xs text-blue-700"
                    >
                      已关联
                    </span>
                  </div>
                  <!-- 添加按钮 -->
                  <a-button
                    size="mini"
                    class="rounded px-1.5 flex-shrink-0"
                    @click.stop="async () => await handleSelectTool(builtin_tool_idx, tool_idx)"
                  >
                    <template #icon>
                      <icon-check v-if="isToolSelected(builtin_tool, tool)" />
                      <icon-plus v-else />
                    </template>
                    {{ isToolSelected(builtin_tool, tool) ? '已关联' : '关联' }}
                  </a-button>
                </div>
              </div>
            </div>
            <div v-if="computedBuiltinTools.length === 0" class="">
              <a-empty
                description="没有可用的内置工具"
                class="h-[400px] flex flex-col items-center justify-center"
              />
            </div>
          </div>
          <!-- 自定义工具列表 -->
          <div v-if="toolsActivateType === 'api_tool'">
            <a-spin
              :loading="getApiToolProvidersLoading"
              class="block h-[calc(100vh-130px)] overflow-scroll scrollbar-w-none"
              @scroll="handleScroll"
            >
              <div
                v-for="(api_tool_provider, api_tool_provider_idx) in api_tool_providers"
                :key="api_tool_provider.id"
                class="flex flex-col gap-3 mb-3"
              >
                <!-- 提供者信息 -->
                <div class="text-gray-900">{{ api_tool_provider.name }}</div>
                <!-- 工具列表 -->
                <div class="flex flex-col gap-1">
                  <div
                    v-for="(tool, tool_idx) in api_tool_provider.tools"
                    :key="tool.name"
                    :class="`flex items-center justify-between px-2 h-8 rounded-lg cursor-pointer hover:bg-gray-50 group ${isToolSelected(api_tool_provider, tool) ? 'bg-blue-50 border border-blue-700' : ''}`"
                    @click="
                      async () => await handleSelectTool(Number(api_tool_provider_idx), tool_idx)
                    "
                  >
                    <!-- 工具信息 -->
                    <div class="flex items-center gap-2">
                      <WorkbenchAssetVisual
                        :name="api_tool_provider.name"
                        :image="api_tool_provider.icon"
                        :size="20"
                        :square="false"
                      />
                      <div class="text-gray-900">{{ tool.name }}</div>
                      <span
                        v-if="isToolSelected(api_tool_provider, tool)"
                        class="rounded-full bg-blue-100 px-2 py-0.5 text-xs text-blue-700"
                      >
                        已关联
                      </span>
                    </div>
                    <!-- 添加按钮 -->
                    <a-button
                      size="mini"
                      class="rounded px-1.5 flex-shrink-0"
                      @click.stop="
                        async () => await handleSelectTool(Number(api_tool_provider_idx), tool_idx)
                      "
                    >
                      <template #icon>
                        <icon-check v-if="isToolSelected(api_tool_provider, tool)" />
                        <icon-plus v-else />
                      </template>
                      {{ isToolSelected(api_tool_provider, tool) ? '已关联' : '关联' }}
                    </a-button>
                  </div>
                </div>
              </div>
              <div v-if="api_tool_providers.length === 0" class="">
                <a-empty
                  description="没有可用的API插件"
                  class="h-[400px] flex flex-col items-center justify-center"
                />
              </div>
              <!-- 加载器 -->
              <a-row
                v-if="
                  paginator.total_page >= 2 &&
                  (getApiToolProvidersLoading || paginator.current_page > paginator.total_page)
                "
              >
                <!-- 加载数据中 -->
                <a-col v-if="getApiToolProvidersLoading" :span="24" class="!text-center">
                  <a-space class="my-4">
                    <a-spin />
                    <div class="text-gray-400">加载中</div>
                  </a-space>
                </a-col>
                <!-- 数据加载完成 -->
                <a-col v-else :span="24" class="!text-center">
                  <div class="text-gray-400 my-4">数据已加载完成</div>
                </a-col>
              </a-row>
            </a-spin>
          </div>
          <!-- CLI 工具列表 -->
          <div v-if="toolsActivateType === 'cli_tool'">
            <a-spin
              :loading="getCliToolProvidersLoading"
              class="block h-[calc(100vh-130px)] overflow-scroll scrollbar-w-none"
            >
              <div
                v-for="(cli_tool_provider, cli_tool_provider_idx) in cli_tool_providers"
                :key="cli_tool_provider.id"
                class="flex flex-col gap-3 mb-3"
              >
                <div class="flex flex-col gap-1">
                  <div class="flex items-center gap-2 text-gray-900">
                    <a-tag size="small" color="arcoblue">CLI</a-tag>
                    <span>{{ cli_tool_provider.name }}</span>
                  </div>
                  <div class="text-xs text-gray-500 break-all">
                    可执行文件：{{ cli_tool_provider.config?.executable || cli_tool_provider.url }}
                  </div>
                </div>
                <div class="flex flex-col gap-1">
                  <div
                    v-for="(tool, tool_idx) in cli_tool_provider.tools"
                    :key="tool.id || tool.name"
                    :class="
                      isToolSelected(cli_tool_provider, tool)
                        ? 'bg-blue-50 border border-blue-700'
                        : ''
                    "
                    class="flex items-center justify-between px-2 min-h-8 py-1 rounded-lg cursor-pointer hover:bg-gray-50 group"
                    @click="
                      async () => await handleSelectTool(Number(cli_tool_provider_idx), tool_idx)
                    "
                  >
                    <div class="flex items-center gap-2 min-w-0">
                      <WorkbenchAssetVisual
                        :name="cli_tool_provider.name"
                        :size="20"
                        :square="false"
                      />
                      <div class="text-gray-900 truncate">{{ tool.name }}</div>
                      <span
                        v-if="isToolSelected(cli_tool_provider, tool)"
                        class="rounded-full bg-blue-100 px-2 py-0.5 text-xs text-blue-700"
                      >
                        已关联
                      </span>
                      <a-tag
                        size="small"
                        :color="
                          tool.metadata?.effect === 'destructive'
                            ? 'red'
                            : tool.metadata?.effect === 'write'
                              ? 'orange'
                              : 'green'
                        "
                      >
                        {{ tool.metadata?.effect || 'read' }}
                      </a-tag>
                    </div>
                    <a-button
                      size="mini"
                      class="rounded px-1.5 flex-shrink-0"
                      @click.stop="
                        async () => await handleSelectTool(Number(cli_tool_provider_idx), tool_idx)
                      "
                    >
                      <template #icon>
                        <icon-check v-if="isToolSelected(cli_tool_provider, tool)" />
                        <icon-plus v-else />
                      </template>
                      {{ isToolSelected(cli_tool_provider, tool) ? '已关联' : '关联' }}
                    </a-button>
                  </div>
                </div>
              </div>
              <a-empty
                v-if="cli_tool_providers.length === 0"
                description="没有可用的 CLI 工具，请先在工具中心添加 CLI"
                class="h-[400px] flex flex-col items-center justify-center"
              />
            </a-spin>
          </div>
          <!-- MCP插件列表 -->
          <div v-if="toolsActivateType === 'mcp_tool'">
            <a-spin
              :loading="getMcpToolProvidersLoading"
              class="block h-[calc(100vh-130px)] overflow-scroll scrollbar-w-none"
              @scroll="handleScroll"
            >
              <div
                v-for="(mcp_tool_provider, mcp_tool_provider_idx) in mcp_tool_providers"
                :key="mcp_tool_provider.id"
                class="flex flex-col gap-3 mb-3"
              >
                <div class="text-gray-900">{{ mcp_tool_provider.name }}</div>
                <div class="flex flex-col gap-1">
                  <div
                    v-for="(tool, tool_idx) in mcp_tool_provider.tools"
                    :key="tool.name"
                    :class="`flex items-center justify-between px-2 h-8 rounded-lg cursor-pointer hover:bg-gray-50 group ${isToolSelected(mcp_tool_provider, tool) ? 'bg-blue-50 border border-blue-700' : ''}`"
                    @click="
                      async () => await handleSelectTool(Number(mcp_tool_provider_idx), tool_idx)
                    "
                  >
                    <div class="flex items-center gap-2">
                      <a-avatar :size="20" shape="circle" class="bg-gray-900 text-[10px]">
                        MCP
                      </a-avatar>
                      <div class="text-gray-900">{{ tool.name }}</div>
                      <span
                        v-if="isToolSelected(mcp_tool_provider, tool)"
                        class="rounded-full bg-blue-100 px-2 py-0.5 text-xs text-blue-700"
                      >
                        已关联
                      </span>
                    </div>
                    <a-button
                      size="mini"
                      class="rounded px-1.5 flex-shrink-0"
                      @click.stop="
                        async () => await handleSelectTool(Number(mcp_tool_provider_idx), tool_idx)
                      "
                    >
                      <template #icon>
                        <icon-check v-if="isToolSelected(mcp_tool_provider, tool)" />
                        <icon-plus v-else />
                      </template>
                      {{ isToolSelected(mcp_tool_provider, tool) ? '已关联' : '关联' }}
                    </a-button>
                  </div>
                </div>
              </div>
              <div v-if="mcp_tool_providers.length === 0" class="">
                <a-empty
                  description="没有可用的MCP插件"
                  class="h-[400px] flex flex-col items-center justify-center"
                />
              </div>
              <a-row
                v-if="
                  mcpPaginator.total_page >= 2 &&
                  (getMcpToolProvidersLoading ||
                    mcpPaginator.current_page > mcpPaginator.total_page)
                "
              >
                <a-col v-if="getMcpToolProvidersLoading" :span="24" class="!text-center">
                  <a-space class="my-4">
                    <a-spin />
                    <div class="text-gray-400">加载中</div>
                  </a-space>
                </a-col>
                <a-col v-else :span="24" class="!text-center">
                  <div class="text-gray-400 my-4">数据已加载完成</div>
                </a-col>
              </a-row>
            </a-spin>
          </div>
        </div>
      </div>
    </a-drawer>
  </div>
</template>

<style>
.tool-setting-modal {
  .arco-modal-wrapper {
    text-align: right;
  }
}
</style>
