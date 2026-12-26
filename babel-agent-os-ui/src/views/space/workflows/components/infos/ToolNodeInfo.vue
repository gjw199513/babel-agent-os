<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useVueFlow } from '@vue-flow/core'
import { cloneDeep } from 'lodash'
import { getReferencedVariables } from '@/utils/helper'
import { useGetBuiltinTool, useGetBuiltinTools, useGetCategories } from '@/hooks/use-builtin-tool'
import { useGetApiTool, useGetApiToolProvidersWithPage } from '@/hooks/use-tool'
import { useGetMcpTool, useGetMcpToolProvidersWithPage } from '@/hooks/use-mcp-tool'
import { getUserConfigurationProfiles } from '@/services/user-configuration'
import type { ValidatedError } from '@arco-design/web-vue'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import CompactVariableRow from '@/components/CompactVariableRow.vue'

// 1.定义自定义组件所需数据
const props = defineProps({
  visible: { type: Boolean, required: true, default: false },
  node: {
    type: Object as any,
    required: true,
    default: () => {
      return {}
    },
  },
  loading: { type: Boolean, required: true, default: false },
})
const emits = defineEmits(['update:visible', 'updateNode'])
const { nodes, edges } = useVueFlow()
const {
  loading: getApiToolProvidersLoading,
  paginator,
  api_tool_providers,
  loadApiToolProviders,
} = useGetApiToolProvidersWithPage()
const {
  loading: getMcpToolProvidersLoading,
  paginator: mcpPaginator,
  mcp_tool_providers,
  loadMcpToolProviders,
} = useGetMcpToolProvidersWithPage()
const { builtin_tool, loadBuiltinTool } = useGetBuiltinTool()
const { api_tool, loadApiTool } = useGetApiTool()
const { mcp_tool, loadMcpTool } = useGetMcpTool()
const { builtin_tools, loadBuiltinTools } = useGetBuiltinTools()
const { categories, loadCategories } = useGetCategories()
const form = ref<Record<string, any>>({})
const toolsModalVisible = ref(false)
const toolsActivateType = ref('api_tool')
const toolsActivateCategory = ref('all')
const searchWord = ref<string>('')
const toolConfigurationProfiles = ref<
  Array<{ id: string; display_name: string; enabled: boolean }>
>([])
const toolsModalContentRef = ref<HTMLElement | null>(null)

// 过滤后的内置工具列表
const computedBuiltinTools = computed(() => {
  // 首先按分类过滤
  let filteredTools =
    toolsActivateCategory.value === 'all'
      ? builtin_tools.value
      : builtin_tools.value.filter((item: any) => item.category === toolsActivateCategory.value)

  // GitHub tools are displayed as one selectable package per upstream project.
  // The persisted provider id remains github_verticals for compatibility.
  filteredTools = filteredTools.flatMap((provider: any) => {
    const packages = new Map<string, any>()
    provider.tools.forEach((tool: any) => {
      const packageId = tool.package_id || 'legacy'
      const key = `${provider.name}:${packageId}`
      const current = packages.get(key)
      packages.set(key, {
        ...provider,
        ...(!current
          ? {
              name: key,
              provider_name: provider.name,
              label: tool.package_label || provider.label,
              description: tool.package_description || tool.package_purpose || provider.description,
              package_purpose: tool.package_purpose || '',
            }
          : {}),
        tools: [...(current?.tools || []), tool],
      })
    })
    return Array.from(packages.values())
  })

  // 如果有搜索关键词，继续过滤
  if (searchWord.value) {
    const keyword = searchWord.value.toLowerCase().trim()
    return filteredTools.filter((provider: any) => {
      // 提供商名称包含关键词
      if (`${provider.label} ${provider.package_purpose || ''}`.toLowerCase().includes(keyword))
        return true

      // 或者任一工具名称/描述包含关键词
      return provider.tools.some(
        (tool: any) =>
          tool.label.toLowerCase().includes(keyword) ||
          tool.description.toLowerCase().includes(keyword),
      )
    })
  }

  return filteredTools
})

// 过滤后的API工具列表
const filteredApiTools = computed(() => {
  if (!searchWord.value) return api_tool_providers.value

  const keyword = searchWord.value.toLowerCase().trim()
  return api_tool_providers.value.filter((provider: any) => {
    // 提供商名称包含关键词
    if (provider.name.toLowerCase().includes(keyword)) return true

    // 或者任一工具名称/描述包含关键词
    return provider.tools.some(
      (tool: any) =>
        tool.name.toLowerCase().includes(keyword) ||
        tool.description.toLowerCase().includes(keyword),
    )
  })
})

// 过滤后的 MCP 工具列表
const filteredMcpTools = computed(() => {
  if (!searchWord.value) return mcp_tool_providers.value

  const keyword = searchWord.value.toLowerCase().trim()
  return mcp_tool_providers.value.filter((provider: any) => {
    if (provider.name.toLowerCase().includes(keyword)) return true
    return provider.tools.some(
      (tool: any) =>
        tool.name.toLowerCase().includes(keyword) ||
        tool.description.toLowerCase().includes(keyword),
    )
  })
})

// 处理搜索事件
const handleSearch = () => {
  console.log('搜索关键词:', searchWord.value)
  // 已经通过计算属性实现了过滤
}

const pythonTypeMap: Record<string, any> = {
  str: 'string',
  int: 'int',
  float: 'float',
  bool: 'boolean',
}
const toWorkflowInputType = (type?: string) => pythonTypeMap[type || ''] || type || 'string'
const defaultToolMeta = {
  type: 'provider_tool',
  provider: { id: '', name: '', label: '', icon: '', description: '' },
  tool: { id: '', name: '', label: '', description: '', params: {} },
}

// 2.定义节点可引用的变量选项
const inputRefOptions = computed(() => {
  return getReferencedVariables(cloneDeep(nodes.value), cloneDeep(edges.value), props.node.id)
})

// 3.定义显示工具列表模态窗
const handleShowToolsModal = async () => {
  // 3.1 显示模态窗
  toolsModalVisible.value = true

  // 3.2 调用API接口获取响应
  await loadApiToolProviders(true)
  await loadMcpToolProviders(true)
  await loadBuiltinTools()
}

// 3.3 打开工具列表并定位当前已绑定的工具
const handleShowBoundTool = async () => {
  const boundTool = form.value.tool
  if (!boundTool?.provider?.id || !boundTool?.tool?.name) return

  toolsActivateType.value =
    boundTool.type === 'provider_tool'
      ? boundTool.provider.source_type === 'mcp'
        ? 'mcp_tool'
        : 'api_tool'
      : boundTool.type
  toolsActivateCategory.value = 'all'
  searchWord.value = boundTool.type === 'builtin_tool' ? '' : boundTool.tool.name
  toolsModalVisible.value = true

  if (boundTool.type === 'builtin_tool') {
    await loadBuiltinTools()
  } else if (boundTool.type === 'provider_tool' && boundTool.provider.source_type === 'mcp') {
    await loadMcpToolProviders(true, searchWord.value)
  } else {
    await loadApiToolProviders(true, searchWord.value)
  }

  await nextTick()
  requestAnimationFrame(() => {
    const providerId = String(boundTool.provider.id)
    const toolName = String(boundTool.tool.name)
    const target = Array.from(
      toolsModalContentRef.value?.querySelectorAll<HTMLElement>('[data-tool-option]') ?? [],
    ).find(
      (element) =>
        element.dataset.providerId === providerId && element.dataset.toolName === toolName,
    )

    if (target) {
      const scrollContainer = target.closest<HTMLElement>('.tool-package-list')
      if (scrollContainer) {
        const containerRect = scrollContainer.getBoundingClientRect()
        const targetRect = target.getBoundingClientRect()
        const nextScrollTop =
          scrollContainer.scrollTop +
          targetRect.top -
          containerRect.top -
          (scrollContainer.clientHeight - targetRect.height) / 2

        scrollContainer.scrollTo({ top: Math.max(0, nextScrollTop), behavior: 'smooth' })
      }
      target.focus({ preventScroll: true })
    }
  })
}

// 4.定义移除绑定工具的函数
const removeBindTool = () => {
  form.value.tool = defaultToolMeta
  form.value.params = []
  form.value.inputs = []
}

// 5.定义是否关联工具判断函数
const isToolSelected = (provider: Record<string, any>, tool: Record<string, any>) => {
  const providerId = provider.provider_name || provider.id || provider.name
  return form.value.tool?.provider?.id === providerId && form.value.tool?.tool.name === tool.name
}

// 6.定义工具选择处理器
const handleSelectTool = async (provider_idx: number, tool_idx: number) => {
  // 6.1 根据不同的工具类型执行不同的操作
  let selectTool: any
  if (toolsActivateType.value === 'api_tool') {
    // 6.2 获取api工具提供者+工具本身，并更新selectTool
    const apiToolProvider = filteredApiTools.value[provider_idx]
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
    const mcpToolProvider = filteredMcpTools.value[provider_idx]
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
  } else {
    // 6.3 获取内置工具提供者+内置工具，并提取选择工具
    const builtinToolProvider = computedBuiltinTools.value[provider_idx]
    const builtinTool = builtinToolProvider['tools'][tool_idx]
    const params = builtinTool['params']
    selectTool = {
      type: 'builtin_tool',
      provider: {
        id: builtinToolProvider.provider_name || builtinToolProvider.name,
        name: builtinToolProvider.provider_name || builtinToolProvider.name,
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
        notice: builtinTool.notice,
        url: builtinTool.url,
        params: params.reduce((newObj: any, item: any) => {
          newObj[item.name] = item.default
          return newObj
        }, {}),
      },
    }
  }

  // 6.4 检测是删除还是新增
  if (
    form.value?.tool?.provider?.id === selectTool.provider.id &&
    form.value?.tool?.tool?.name === selectTool.tool.name
  ) {
    // 6.5 删除关联工具
    form.value.tool = defaultToolMeta
    form.value.inputs = []
    form.value.params = []
  } else {
    // 6.6 新增数据，并调用API接口获取工具详情信息
    form.value.tool = selectTool

    // 6.7 根据不同的工具类型调用API接口获取工具的输入
    if (selectTool.type === 'builtin_tool') {
      // 6.8 调用hooks获取内置工具信息，并提取inputs+params
      await loadBuiltinTool(selectTool.provider.name, selectTool.tool.name)
      const inputs = builtin_tool.value.inputs
      const params = builtin_tool.value.params
      if (builtin_tool.value.configuration_namespace) {
        const profileResponse = await getUserConfigurationProfiles(
          builtin_tool.value.configuration_namespace,
        )
        toolConfigurationProfiles.value = profileResponse.data.filter((profile) => profile.enabled)
      } else {
        toolConfigurationProfiles.value = []
      }

      // 6.9 更新inputs+params
      form.value.inputs = inputs.map((item: any) => {
        return {
          name: item.name,
          type: toWorkflowInputType(item.type),
          value_type: 'ref', // 工具调用参数默认设置为引用
          content: '',
          ref: '',
        }
      })
      form.value.params = params.map((param: any) => {
        return { key: param.name, value: param.default }
      })
    } else if (selectTool.type === 'provider_tool' && selectTool.provider.source_type === 'api') {
      await loadApiTool(selectTool.provider.id, selectTool.tool.name)
      const inputs = api_tool.value.inputs

      // 6.10 更新inputs+params
      form.value.inputs = inputs.map((item: any) => {
        return {
          name: item.name,
          type: pythonTypeMap[item.type],
          value_type: 'ref', // 工具调用参数默认设置为引用
          content: '',
          ref: '',
        }
      })
      form.value.params = []
    } else {
      await loadMcpTool(selectTool.provider.id, selectTool.tool.name)
      const inputs = mcp_tool.value.inputs

      form.value.inputs = inputs.map((item: any) => {
        return {
          name: item.name,
          type: pythonTypeMap[item.type],
          value_type: 'ref',
          content: '',
          ref: '',
        }
      })
      form.value.params = []
    }
  }
}

// 点击工具行只负责选择，已选工具必须通过明确的“删除”按钮解绑，避免误操作。
const handleChooseTool = async (provider_idx: number, tool_idx: number, selected: boolean) => {
  if (selected) return
  await handleSelectTool(provider_idx, tool_idx)
}

// 7.滚动加载工具列表
const handleScroll = async (event: UIEvent) => {
  // 7.1 获取滚动距离、可滚动的最大距离、客户端/浏览器窗口的高度
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement

  // 7.2 判断是否滑动到底部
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

// 7.3 定义表单提交函数
const onSubmit = async ({ errors }: { errors: Record<string, ValidatedError> | undefined }) => {
  // 7.4 检查表单是否出现错误，如果出现错误则直接结束
  if (errors) return

  // 7.5 深度拷贝表单数据内容
  const cloneInputs = cloneDeep(form.value.inputs)
  const cloneParams = cloneDeep(form.value.params)
  let params: Record<string, any> = {}
  cloneParams.forEach((param: Record<string, any>) => {
    params[param.key] = param.value
  })

  // 7.6 数据校验通过，通过事件触发数据更新
  emits('updateNode', {
    id: props.node.id,
    title: form.value.title,
    description: form.value.description,
    tool_type: form.value.tool?.type,
    provider_id: form.value.tool?.provider.id,
    tool_id: form.value.tool?.tool.id,
    meta: cloneDeep(form.value.tool),
    params: params, // 将列表转换成字典
    inputs: cloneInputs.map((input: Record<string, any>) => {
      return {
        name: input.name,
        description: '',
        required: true,
        type: input.value_type === 'ref' ? 'string' : input.type,
        value: {
          type: input.value_type === 'ref' ? 'ref' : 'literal',
          content:
            input.value_type === 'ref'
              ? {
                  ref_node_id: input.ref.split('/')[0] || '',
                  ref_var_name: input.ref.split('/')[1] || '',
                }
              : input.content,
        },
        meta: {},
      }
    }),
    // 明确设置标准的outputs字段，确保其值正确
    outputs: [{ name: 'text', type: 'string', value: { type: 'generated', content: '' } }],
  })
}

const autoSave = () => onSubmit({ errors: undefined })
defineExpose({ autoSave })

// 8.监听数据，将数据映射到表单模型上
watch(
  () => props.node,
  (newNode) => {
    const cloneInputs = cloneDeep(newNode.data.inputs)
    const cloneParams = cloneDeep(newNode.data.params)
    form.value = {
      id: newNode.id,
      type: newNode.type,
      title: newNode.data.title,
      description: newNode.data.description,
      tool: cloneDeep(newNode.data.meta) ?? defaultToolMeta,
      params: Object.entries(cloneParams).map(([key, value]) => ({
        key: key,
        value: value,
      })), // 将字典转换成列表
      inputs: cloneInputs.map((input: any) => {
        // 8.1 计算引用的变量值信息
        const ref =
          input.value.type === 'ref'
            ? `${input.value.content.ref_node_id}/${input.value.content.ref_var_name}`
            : ''

        // 8.2 判断引用的变量值信息是否存在，如果不存在则设置为空
        let refExists = false
        if (input.value.type === 'ref') {
          for (const inputRefOption of inputRefOptions.value) {
            for (const option of inputRefOption.options) {
              if (option.value === ref) {
                refExists = true
                break
              }
            }
          }
        }
        return {
          name: input.name, // 变量名
          type: input.type,
          value_type: input.value.type === 'literal' ? input.type : 'ref', // 数据类型(涵盖ref/string/int/float/boolean
          content: input.value.type === 'literal' ? input.value.content : '', // 变量值内容
          ref: input.value.type === 'ref' && refExists ? ref : '', // 变量引用信息，存储引用节点id+引用变量名
        }
      }),
      // 确保始终设置一个标准的outputs，不依赖现有的outputs字段
      outputs: [{ name: 'text', type: 'string', value: { type: 'generated', content: '' } }],
    }
  },
  { immediate: true },
)

onMounted(() => {
  // 加载内置工具分类
  loadCategories()
})
</script>

<template>
  <div
    v-if="props.visible"
    id="llm-node-info"
    class="absolute top-0 right-0 bottom-0 w-[400px] border-l z-50 bg-white overflow-scroll scrollbar-w-none p-3"
  >
    <!-- 顶部标题信息 -->
    <div class="flex items-center justify-between gap-3 mb-2">
      <!-- 左侧标题 -->
      <div class="flex items-center gap-1 flex-1">
        <a-avatar :size="30" shape="square" class="bg-orange-500 rounded-lg flex-shrink-0">
          <icon-tool />
        </a-avatar>
        <a-input
          v-model:model-value="form.title"
          placeholder="请输入标题"
          class="!bg-white text-gray-700 font-semibold px-2"
        />
      </div>
      <!-- 右侧关闭按钮 -->
      <a-button
        type="text"
        size="mini"
        class="!text-gray700 flex-shrink-0"
        @click="() => emits('update:visible', false)"
      >
        <template #icon>
          <icon-close />
        </template>
      </a-button>
    </div>
    <!-- 描述信息 -->
    <a-textarea
      :auto-size="{ minRows: 3, maxRows: 5 }"
      v-model="form.description"
      class="rounded-lg text-gray-700 !text-xs"
      placeholder="输入描述..."
    />
    <!-- 分隔符 -->
    <a-divider class="my-2" />
    <!-- 表单信息 -->
    <a-form size="mini" :model="form" layout="vertical" @submit="onSubmit">
      <!-- 绑定工具 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">绑定工具</div>
            <WorkflowHoverHint
              content="为工具节点绑定指定的扩展工具，支持工具广场、自定义 API 工具以及MCP插件。"
            >
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
          <!-- 右侧绑定工具按钮 -->
          <a-button type="text" size="mini" class="!text-gray-700" @click="handleShowToolsModal">
            <template #icon>
              <icon-plus />
            </template>
          </a-button>
        </div>
        <div v-if="form.tool?.provider?.id && form.tool?.tool?.name" class="flex flex-col gap-1">
          <div
            class="flex items-center justify-between bg-white p-3 rounded-lg cursor-pointer hover:shadow-sm group border"
            role="button"
            tabindex="0"
            @click="handleShowBoundTool"
            @keydown.enter.self.prevent="handleShowBoundTool"
            @keydown.space.self.prevent="handleShowBoundTool"
          >
            <!-- 左侧工具信息 -->
            <div class="flex items-center gap-2">
              <!-- 图标 -->
              <WorkbenchAssetVisual
                :name="form?.tool?.provider?.name || 'MCP'"
                :image="form?.tool?.provider?.icon"
                :size="36"
              />
              <!-- 名称与描述信息 -->
              <div class="flex flex-col flex-1 gap-1 h-9">
                <div class="text-gray-700 font-bold leading-[18px] line-clamp-1 break-all">
                  {{ form?.tool?.provider?.label }}/{{ form?.tool?.tool?.name }}
                </div>
                <div class="text-gray-500 text-xs line-clamp-1 break-all">
                  {{ form?.tool?.tool?.description }}
                </div>
              </div>
            </div>
            <!-- 右侧删除按钮 -->
            <a-button
              size="mini"
              type="text"
              class="hidden group-hover:flex !h-6 !w-6 !min-w-6 !p-0 items-center justify-center flex-shrink-0 ml-2 !text-red-700 rounded"
              aria-label="删除绑定工具"
              @click.stop="removeBindTool"
            >
              <template #icon>
                <icon-delete :size="14" />
              </template>
            </a-button>
          </div>
          <!-- 提示信息 -->
          <div v-if="form?.tool?.tool?.notice || form?.tool?.tool?.url" class="flex flex-col gap-2">
            <!-- URL链接 -->
            <div
              v-if="form?.tool?.tool?.url"
              class="flex items-start gap-2 p-2 bg-blue-50 rounded-lg border border-blue-200"
            >
              <icon-link class="text-blue-500 flex-shrink-0 mt-0.5" :size="14" />
              <a
                :href="form?.tool?.tool?.url"
                target="_blank"
                class="text-blue-700 text-xs hover:underline"
              >
                获取API密钥：{{ form?.tool?.tool?.url }}
              </a>
            </div>
            <!-- 注意事项提示 -->
            <div
              v-if="form?.tool?.tool?.notice"
              class="flex items-start gap-2 p-2 bg-orange-50 rounded-lg border border-orange-200"
            >
              <icon-exclamation-circle-fill
                class="text-orange-500 flex-shrink-0 mt-0.5"
                :size="14"
              />
              <div class="text-orange-700 text-xs">{{ form?.tool?.tool?.notice }}</div>
            </div>
          </div>
        </div>
        <div v-else class="text-xs text-gray-500 leading-[22px]">
          插件能够让工作流调用外部API，例如搜索信息、浏览网页、生成图片等，扩展工作流的能力和使用场景。
        </div>
      </div>
      <a-divider class="my-4" />
      <!-- 输入参数 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">输入数据</div>
            <WorkflowHoverHint
              content="输入给大模型的参数，可在下方提示词中引用。所有输入参数会被转为string输入。"
            >
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
        </div>
        <div v-for="(input, idx) in form?.inputs" :key="idx" class="border-b border-gray-100">
          <CompactVariableRow
            v-model="form.inputs[idx]"
            :reference-options="inputRefOptions"
            mode-field="value_type"
            type-field="type"
            literal-field="content"
            ref-field="ref"
            :editable-name="false"
            :show-type="false"
            :show-delete="false"
          />
        </div>
        <!-- 空数据状态 -->
        <a-empty v-if="form?.inputs.length <= 0" class="my-4">该节点暂无输入数据</a-empty>
      </div>
      <a-divider class="my-4" />
      <!-- PARAMS参数 -->
      <div class="flex flex-col gap-2">
        <!-- 标题&操作按钮 -->
        <div class="flex items-center justify-between">
          <!-- 左侧标题 -->
          <div class="flex items-center gap-2 text-gray-700 font-semibold">
            <div class="">PARAMS参数</div>
            <WorkflowHoverHint content="内置工具使用的PARAMS参数，用于初始化内置工具。">
              <icon-question-circle />
            </WorkflowHoverHint>
          </div>
        </div>
        <!-- 字段名 -->
        <div
          v-if="form?.params?.length > 0"
          class="flex items-center gap-1 text-xs text-gray-500 mb-2"
        >
          <div class="w-[20%]">参数名</div>
          <div class="w-[80%]">值</div>
        </div>
        <!-- 循环遍历字段列表 -->
        <div v-for="(param, idx) in form?.params" :key="idx" class="flex items-center gap-1">
          <div class="w-[20%] flex-shrink-0">
            <div class="flex flex-col gap-1 text-xs">
              <!-- 参数名 -->
              <div class="text-gray-500">{{ param.key }}</div>
            </div>
          </div>
          <div class="w-[80%] flex-shrink-0">
            <a-select
              v-if="param.key === 'configuration_profile_id'"
              size="mini"
              v-model="param.value"
              placeholder="请选择命名配置"
              :options="
                toolConfigurationProfiles.map((profile) => ({
                  label: profile.display_name,
                  value: profile.id,
                }))
              "
            />
            <a-input v-else size="mini" v-model="param.value" placeholder="请输入参数值" />
          </div>
        </div>
        <!-- 空数据状态 -->
        <a-empty v-if="form?.params.length <= 0" class="my-4">该工具暂无PARAMS数据</a-empty>
      </div>
      <a-divider class="my-4" />
      <!-- 输出参数 -->
      <div class="flex flex-col gap-2">
        <!-- 输出标题 -->
        <div class="font-semibold text-gray-700">输出数据</div>
        <!-- 字段标题 -->
        <div class="text-gray-500 text-xs">参数名</div>
        <!-- 输出参数列表 -->
        <div v-for="(output, idx) in form?.outputs" :key="idx" class="flex flex-col gap-2">
          <div class="flex items-center gap-2">
            <div class="text-gray-700">{{ output.name }}</div>
            <div class="text-gray-500 text-xs bg-gray-200 px-1 py-0.5 rounded">
              {{ output.type }}
            </div>
          </div>
        </div>
      </div>
      <a-divider class="my-4" />
      <!-- 保存按钮 -->
      <a-button
        :loading="props.loading"
        type="primary"
        size="small"
        html-type="submit"
        long
        class="rounded-lg"
      >
        保存
      </a-button>
    </a-form>
    <!-- 选择工具模态窗 -->
    <a-modal
      v-model:visible="toolsModalVisible"
      hide-title
      :footer="false"
      :width="'min(1040px, calc(100vw - 32px))'"
      class="tools-modal"
      modal-class="tool-modal-panel right-4 h-[calc(100vh-32px)] overflow-hidden"
    >
      <div ref="toolsModalContentRef" class="flex w-full h-full overflow-hidden">
        <!-- 左侧导航菜单 -->
        <div
          class="flex flex-col flex-shrink-0 bg-gray-50 w-[200px] h-full px-3 py-4 overflow-scroll scrollbar-w-none"
        >
          <!-- 标题 -->
          <div class="text-gray-900 font-bold text-lg mb-4">关联插件</div>
          <!-- 添加插件按钮 -->
          <router-link :to="{ name: 'space-tools-list', query: { create_type: 'tool' } }">
            <a-button long type="primary" class="rounded-lg mb-5">创建自定义工具</a-button>
          </router-link>
          <router-link :to="{ name: 'space-tools-list', query: { create_type: 'mcp_tool' } }">
            <a-button long class="rounded-lg mb-5">添加 MCP 服务器</a-button>
          </router-link>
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
                    : 'MCP 工具'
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

          <!-- 搜索框 -->
          <div class="w-full flex items-center gap-2 mb-4">
            <a-input-search
              v-model="searchWord"
              placeholder="搜索工具名称或描述"
              class="w-full bg-white rounded-lg border-gray-300"
              allow-clear
              @press-enter="handleSearch"
              @search="handleSearch"
            />
          </div>

          <!-- 内置工具列表 -->
          <div
            v-if="toolsActivateType === 'builtin_tool'"
            class="tool-package-list h-[calc(100vh-130px)] overflow-scroll scrollbar-w-none overflow-x-hidden"
          >
            <div
              v-for="(builtin_tool, builtin_tool_idx) in computedBuiltinTools"
              :key="builtin_tool.name"
              class="tool-package-card"
            >
              <!-- 工具包信息 -->
              <div class="tool-package-card__header">
                <WorkbenchAssetVisual
                  :name="builtin_tool.label || builtin_tool.name"
                  :size="36"
                />
                <div class="min-w-0 flex-1">
                  <div class="tool-package-card__title">{{ builtin_tool.label }}</div>
                  <div v-if="builtin_tool.package_purpose" class="tool-package-card__description">
                    {{ builtin_tool.package_purpose }}
                  </div>
                </div>
              </div>
              <!-- 工具列表 -->
              <div class="tool-package-card__tools">
                <div
                  v-for="(tool, tool_idx) in builtin_tool.tools"
                  :key="tool.name"
                  data-tool-option
                  :data-provider-id="builtin_tool.provider_name || builtin_tool.name"
                  :data-tool-name="tool.name"
                  role="button"
                  tabindex="0"
                  :aria-pressed="isToolSelected(builtin_tool, tool)"
                  :class="[
                    'tool-option group',
                    { 'tool-option--selected': isToolSelected(builtin_tool, tool) },
                  ]"
                  @click="
                    handleChooseTool(builtin_tool_idx, tool_idx, isToolSelected(builtin_tool, tool))
                  "
                  @keydown.enter.prevent="
                    handleChooseTool(builtin_tool_idx, tool_idx, isToolSelected(builtin_tool, tool))
                  "
                  @keydown.space.prevent="
                    handleChooseTool(builtin_tool_idx, tool_idx, isToolSelected(builtin_tool, tool))
                  "
                >
                  <!-- 工具信息 -->
                  <div class="flex min-w-0 items-center gap-3">
                    <WorkbenchAssetVisual
                      :name="builtin_tool.label || builtin_tool.name"
                      :size="28"
                    />
                    <div class="tool-option__name">{{ tool.label }}</div>
                  </div>
                  <!-- 添加按钮 -->
                  <a-button
                    size="mini"
                    type="text"
                    :status="isToolSelected(builtin_tool, tool) ? 'danger' : 'normal'"
                    class="tool-option__action"
                    @click.stop="handleSelectTool(builtin_tool_idx, tool_idx)"
                  >
                    <template #icon>
                      <icon-delete v-if="isToolSelected(builtin_tool, tool)" :size="13" />
                      <icon-plus v-else :size="13" />
                    </template>
                    {{ isToolSelected(builtin_tool, tool) ? '删除' : '添加' }}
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
              class="tool-package-list block h-[calc(100vh-130px)] overflow-scroll scrollbar-w-none overflow-x-hidden"
              @scroll="handleScroll"
            >
              <div
                v-for="(api_tool_provider, api_tool_provider_idx) in filteredApiTools"
                :key="api_tool_provider.id"
                class="tool-package-card"
              >
                <!-- 提供者信息 -->
                <div class="tool-package-card__header">
                  <WorkbenchAssetVisual
                    :name="api_tool_provider.name"
                    :image="api_tool_provider.icon"
                    :size="36"
                  />
                  <div class="min-w-0 flex-1">
                    <div class="tool-package-card__title">{{ api_tool_provider.name }}</div>
                    <div
                      v-if="api_tool_provider.description"
                      class="tool-package-card__description"
                    >
                      {{ api_tool_provider.description }}
                    </div>
                  </div>
                </div>
                <!-- 工具列表 -->
                <div class="tool-package-card__tools">
                  <div
                    v-for="(tool, tool_idx) in api_tool_provider.tools"
                    :key="tool.name"
                    data-tool-option
                    :data-provider-id="api_tool_provider.id"
                    :data-tool-name="tool.name"
                    role="button"
                    tabindex="0"
                    :aria-pressed="isToolSelected(api_tool_provider, tool)"
                    :class="[
                      'tool-option group',
                      { 'tool-option--selected': isToolSelected(api_tool_provider, tool) },
                    ]"
                    @click="
                      handleChooseTool(
                        Number(api_tool_provider_idx),
                        tool_idx,
                        isToolSelected(api_tool_provider, tool),
                      )
                    "
                    @keydown.enter.prevent="
                      handleChooseTool(
                        Number(api_tool_provider_idx),
                        tool_idx,
                        isToolSelected(api_tool_provider, tool),
                      )
                    "
                    @keydown.space.prevent="
                      handleChooseTool(
                        Number(api_tool_provider_idx),
                        tool_idx,
                        isToolSelected(api_tool_provider, tool),
                      )
                    "
                  >
                    <!-- 工具信息 -->
                    <div class="flex min-w-0 items-center gap-3">
                      <WorkbenchAssetVisual
                        :name="api_tool_provider.name"
                        :image="api_tool_provider.icon"
                        :size="28"
                      />
                      <div class="tool-option__name">{{ tool.name }}</div>
                    </div>
                    <!-- 添加按钮 -->
                    <a-button
                      size="mini"
                      type="text"
                      :status="isToolSelected(api_tool_provider, tool) ? 'danger' : 'normal'"
                      class="tool-option__action"
                      @click.stop="handleSelectTool(Number(api_tool_provider_idx), tool_idx)"
                    >
                      <template #icon>
                        <icon-delete v-if="isToolSelected(api_tool_provider, tool)" :size="13" />
                        <icon-plus v-else :size="13" />
                      </template>
                      {{ isToolSelected(api_tool_provider, tool) ? '删除' : '添加' }}
                    </a-button>
                  </div>
                </div>
              </div>
              <div v-if="filteredApiTools.length === 0" class="">
                <a-empty
                  description="没有可用的API插件"
                  class="h-[400px] flex flex-col items-center justify-center"
                />
              </div>
              <!-- 加载器 -->
              <a-row
                v-if="
                  paginator.total_page >= 2 &&
                  !searchWord &&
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
          <!-- MCP插件列表 -->
          <div v-if="toolsActivateType === 'mcp_tool'">
            <a-spin
              :loading="getMcpToolProvidersLoading"
              class="tool-package-list block h-[calc(100vh-130px)] overflow-scroll scrollbar-w-none overflow-x-hidden"
              @scroll="handleScroll"
            >
              <div
                v-for="(mcp_tool_provider, mcp_tool_provider_idx) in filteredMcpTools"
                :key="mcp_tool_provider.id"
                class="tool-package-card"
              >
                <div class="tool-package-card__header">
                  <a-avatar :size="36" shape="square" class="tool-package-card__avatar"
                    >MCP</a-avatar
                  >
                  <div class="min-w-0 flex-1">
                    <div class="flex items-center gap-2">
                      <span class="tool-package-card__title">{{ mcp_tool_provider.name }}</span>
                      <a-tag size="small" color="arcoblue">MCP</a-tag>
                    </div>
                    <div
                      v-if="mcp_tool_provider.description"
                      class="tool-package-card__description"
                    >
                      {{ mcp_tool_provider.description }}
                    </div>
                  </div>
                </div>
                <div class="tool-package-card__tools">
                  <div
                    v-for="(tool, tool_idx) in mcp_tool_provider.tools"
                    :key="tool.name"
                    data-tool-option
                    :data-provider-id="mcp_tool_provider.id"
                    :data-tool-name="tool.name"
                    role="button"
                    tabindex="0"
                    :aria-pressed="isToolSelected(mcp_tool_provider, tool)"
                    :class="[
                      'tool-option group',
                      { 'tool-option--selected': isToolSelected(mcp_tool_provider, tool) },
                    ]"
                    @click="
                      handleChooseTool(
                        Number(mcp_tool_provider_idx),
                        tool_idx,
                        isToolSelected(mcp_tool_provider, tool),
                      )
                    "
                    @keydown.enter.prevent="
                      handleChooseTool(
                        Number(mcp_tool_provider_idx),
                        tool_idx,
                        isToolSelected(mcp_tool_provider, tool),
                      )
                    "
                    @keydown.space.prevent="
                      handleChooseTool(
                        Number(mcp_tool_provider_idx),
                        tool_idx,
                        isToolSelected(mcp_tool_provider, tool),
                      )
                    "
                  >
                    <div class="flex min-w-0 items-center gap-3">
                      <a-avatar :size="28" shape="square" class="tool-option__avatar text-[10px]">
                        MCP
                      </a-avatar>
                      <div class="tool-option__name">{{ tool.name }}</div>
                    </div>
                    <a-button
                      size="mini"
                      type="text"
                      :status="isToolSelected(mcp_tool_provider, tool) ? 'danger' : 'normal'"
                      class="tool-option__action"
                      @click.stop="handleSelectTool(Number(mcp_tool_provider_idx), tool_idx)"
                    >
                      <template #icon>
                        <icon-delete v-if="isToolSelected(mcp_tool_provider, tool)" :size="13" />
                        <icon-plus v-else :size="13" />
                      </template>
                      {{ isToolSelected(mcp_tool_provider, tool) ? '删除' : '添加' }}
                    </a-button>
                  </div>
                </div>
              </div>
              <div v-if="filteredMcpTools.length === 0" class="">
                <a-empty
                  description="没有可用的MCP插件"
                  class="h-[400px] flex flex-col items-center justify-center"
                />
              </div>
              <a-row
                v-if="
                  mcpPaginator.total_page >= 2 &&
                  !searchWord &&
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
    </a-modal>
  </div>
</template>

<style>
.tool-setting-modal {
  .arco-modal-wrapper {
    text-align: right;
  }
}

.tools-modal {
  .arco-modal-wrapper {
    text-align: right;
  }

  .arco-modal-body {
    box-sizing: border-box;
    padding: 16px 0 0;
    height: 100%;
    width: 100%;
    border-radius: 8px;
    overflow: hidden;
  }

  /* 仅在工具模态窗内隐藏滚动条 */

  ::-webkit-scrollbar {
    width: 0;
    display: none;
  }

  .arco-modal-container {
    overflow: hidden;
  }

  .tool-modal-panel {
    width: min(1040px, calc(100vw - 32px));
    max-width: calc(100vw - 32px);
  }

  .tool-package-list {
    box-sizing: border-box;
    padding: 6px 10px 28px;
  }

  .tool-package-card {
    overflow: hidden;
    border: 1px solid color-mix(in srgb, var(--app-border) 72%, transparent);
    border-radius: 14px;
    background: var(--app-surface);
    box-shadow: 0 3px 12px color-mix(in srgb, var(--app-text) 4%, transparent);
    transition:
      border-color 160ms ease,
      box-shadow 160ms ease;
  }

  .tool-package-card + .tool-package-card {
    margin-top: 16px;
  }

  .tool-package-card:hover {
    border-color: color-mix(in srgb, var(--app-border-strong) 75%, transparent);
    box-shadow: 0 5px 16px color-mix(in srgb, var(--app-text) 7%, transparent);
  }

  .tool-package-card__header {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 14px 16px 13px;
    background: var(--app-surface);
  }

  .tool-package-card__avatar,
  .tool-option__avatar {
    flex-shrink: 0;
    border: 1px solid var(--app-border);
    border-radius: 8px;
    background: var(--app-bg-muted);
    color: var(--app-text-muted);
  }

  .tool-package-card__title {
    overflow: hidden;
    color: var(--app-text);
    font-size: 15px;
    font-weight: 650;
    line-height: 22px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .tool-package-card__description {
    display: -webkit-box;
    overflow: hidden;
    margin-top: 3px;
    color: var(--app-text-muted);
    font-size: 12px;
    line-height: 18px;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
  }

  .tool-package-card__tools {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 0 12px;
    padding: 12px 0 14px;
    border-top: 1px solid color-mix(in srgb, var(--app-border) 72%, transparent);
  }

  .tool-option {
    display: flex;
    min-height: 46px;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 8px 10px;
    border: 1px solid transparent;
    border-radius: 8px;
    background: color-mix(in srgb, var(--app-bg-muted) 32%, var(--app-surface));
    cursor: pointer;
    transition:
      background-color 140ms ease,
      border-color 140ms ease,
      box-shadow 140ms ease;
  }

  .tool-option:hover {
    border-color: color-mix(in srgb, var(--app-border) 78%, transparent);
    background: var(--app-bg-muted);
  }

  .tool-option:focus-visible {
    outline: 2px solid color-mix(in srgb, var(--app-primary) 55%, transparent);
    outline-offset: 2px;
  }

  .tool-option--selected {
    border-color: color-mix(in srgb, var(--app-primary) 34%, var(--app-border));
    background: var(--app-primary-soft);
    box-shadow:
      inset 3px 0 0 var(--app-primary),
      0 1px 4px color-mix(in srgb, var(--app-primary) 8%, transparent);
    cursor: default;
  }

  .tool-option--selected:hover {
    border-color: color-mix(in srgb, var(--app-primary) 42%, var(--app-border));
    background: var(--app-primary-soft);
  }

  .tool-option__name {
    overflow: hidden;
    color: var(--app-text);
    font-size: 14px;
    font-weight: 500;
    line-height: 20px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .tool-option__action {
    flex-shrink: 0;
    border-radius: 7px;
    padding-right: 8px;
    padding-left: 8px;
  }

  .tool-option__action.arco-btn-text {
    color: var(--app-text-muted);
  }

  .tool-option__action.arco-btn-text:hover {
    background: var(--app-surface-muted);
    color: var(--app-primary);
  }
}

/* 删除全局滚动条样式 */
</style>
