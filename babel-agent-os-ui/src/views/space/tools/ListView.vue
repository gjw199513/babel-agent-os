<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import {
  useGetToolProvider,
  useGetToolProvidersWithPage,
  useProtocolToolMutations,
  useValidateProtocolTool,
} from '@/hooks/use-protocol-tool'
import type { CreateToolProviderRequest } from '@/models/tool'
import moment from 'moment/moment'
import { Form, type ValidatedError } from '@arco-design/web-vue'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'
import WorkbenchAssetCard from '@/components/workbench/WorkbenchAssetCard.vue'
import WorkbenchAddCard from '@/components/workbench/WorkbenchAddCard.vue'
import WorkbenchListToolbar from '@/components/workbench/WorkbenchListToolbar.vue'

const route = useRoute()
const { t } = useI18n()
const props = defineProps({
  createType: { type: String, required: true },
})
const emits = defineEmits(['update:create-type'])

const openApiForm = ref<{
  name: string
  openapi_schema: string
  headers: Record<string, any>[]
}>({
  name: '',
  openapi_schema: '',
  headers: [],
})
const mcpForm = ref<{ mcp_schema: string }>({
  mcp_schema: '',
})
const cliForm = ref<{ name: string; description: string; cli_manifest: string }>({
  name: '',
  description: '',
  cli_manifest: JSON.stringify({ version: 1, executable: 'rg', operations: [] }, null, 2),
})

const { loading: getToolProviderLoading, tool_provider, loadToolProvider } = useGetToolProvider()
const { loading: getToolProvidersLoading, paginator, tool_providers, loadToolProviders } =
  useGetToolProvidersWithPage()
const {
  loading: toolMutationLoading,
  handleCreate: handleCreateProvider,
  handleUpdate: handleUpdateProvider,
  handleDelete: handleDeleteProvider,
} = useProtocolToolMutations()
const { loading: validateSchemaLoading, preview: mcpRemotePreview, handleValidate } = useValidateProtocolTool()

const openApiFormRef = ref<InstanceType<typeof Form>>()
const mcpFormRef = ref<InstanceType<typeof Form>>()
const cliFormRef = ref<InstanceType<typeof Form>>()
const showIdx = ref<number>(-1)
const showOpenApiUpdateModal = ref<boolean>(false)
const showMcpUpdateModal = ref<boolean>(false)
const showCliUpdateModal = ref<boolean>(false)

const pluginProviders = computed(() => {
  return tool_providers.value.map((item: any) => ({
    ...item,
    plugin_type: item.source_type === 'mcp' ? 'mcp_tool' : item.source_type === 'cli' ? 'cli_tool' : 'api_tool',
    plugin_label: item.source_type === 'mcp' ? 'MCP' : item.source_type === 'cli' ? 'CLI' : 'OpenAPI',
  }))
})
const selectedCategoryId = ref('')
const toolbarRef = ref<InstanceType<typeof WorkbenchListToolbar>>()
const categoryAssetKeys = ref<string[] | null>(null)
const providerAssetKey = (provider: { id: string }) => `tool_provider:${provider.id}`
const visiblePluginProviders = computed(() => categoryAssetKeys.value === null
  ? pluginProviders.value
  : pluginProviders.value.filter((item) => categoryAssetKeys.value?.includes(providerAssetKey(item))))
const setCategoryFilter = (assetKeys: string[] | null) => { categoryAssetKeys.value = assetKeys }
const activeProvider = computed(() => {
  if (showIdx.value === -1) return {}
  return pluginProviders.value[showIdx.value] ?? {}
})
const openProviderInDrawer = (providerId: string) => {
  const index = pluginProviders.value.findIndex((provider) => provider.id === providerId)
  if (index >= 0) showIdx.value = index
}
const loading = computed(() => getToolProvidersLoading.value || toolMutationLoading.value)
const hasMore = computed(() => paginator.value.total_page >= 2 && paginator.value.current_page <= paginator.value.total_page)
const apiToolsPreview = computed(() => {
  try {
    const availableTools = []
    const openapiSchema = JSON.parse(openApiForm.value.openapi_schema)
    if ('paths' in openapiSchema) {
      for (const path in openapiSchema.paths) {
        for (const method in openapiSchema.paths[path]) {
          if (['get', 'post'].includes(method)) {
            const tool = openapiSchema.paths[path][method]
            if ('operationId' in tool && 'description' in tool) {
              availableTools.push({
                name: tool.operationId,
                description: tool.description,
                method,
                path,
              })
            }
          }
        }
      }
    }
    return availableTools
  } catch (e) {
    return []
  }
})
const mcpServersPreview = computed(() => {
  if (mcpRemotePreview.value.length > 0) return mcpRemotePreview.value
  try {
    const mcpSchema = JSON.parse(mcpForm.value.mcp_schema)
    const servers = mcpSchema?.mcpServers ?? {}
    return Object.entries(servers)
      .filter(([, config]: any) => config?.disabled !== true)
      .map(([name, config]: any) => ({
        name,
        description: config?.description ?? '',
        config: {
          transport: config?.transport ?? 'http',
          url: config?.url ?? '',
          headers: config?.headers ?? {},
        },
        tools: [],
      }))
  } catch (e) {
    return []
  }
})
const cliToolsPreview = computed(() => {
  try {
    const manifest = JSON.parse(cliForm.value.cli_manifest)
    return Array.isArray(manifest?.operations) ? manifest.operations : []
  } catch (e) {
    return []
  }
})

const loadProviders = async (init = true) => {
  const searchWord = String(route.query?.search_word ?? '')
  await Promise.all([
    loadToolProviders(init, searchWord),
  ])
}

const handleScroll = (event: UIEvent) => {
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (loading.value) return
    const searchWord = String(route.query?.search_word ?? '')
    loadToolProviders(false, searchWord)
  }
}

const resetOpenApiForm = () => {
  openApiFormRef.value?.resetFields()
  openApiForm.value = {
    name: '',
    openapi_schema: '',
    headers: [],
  }
}

const resetMcpForm = () => {
  mcpFormRef.value?.resetFields()
  mcpForm.value = { mcp_schema: '' }
  mcpRemotePreview.value = []
}
const resetCliForm = () => {
  cliFormRef.value?.resetFields()
  cliForm.value = { name: '', description: '', cli_manifest: JSON.stringify({ version: 1, executable: 'rg', operations: [] }, null, 2) }
}

const handleUpdate = async () => {
  const provider = activeProvider.value
  if (!provider?.id) return

  if (provider.plugin_type === 'api_tool') {
    await loadToolProvider(provider.id)
    resetOpenApiForm()
    openApiForm.value.name = tool_provider.value.name
    openApiForm.value.openapi_schema = tool_provider.value.openapi_schema
    openApiForm.value.headers = tool_provider.value.headers || []
    showOpenApiUpdateModal.value = true
  } else if (provider.plugin_type === 'mcp_tool') {
    await loadToolProvider(provider.id)
    resetMcpForm()
    mcpForm.value.mcp_schema = tool_provider.value.mcp_schema
    mcpRemotePreview.value = [
      {
        name: tool_provider.value.name,
        description: tool_provider.value.description,
        config: tool_provider.value.config,
        tools: tool_provider.value.tools,
      },
    ]
    showMcpUpdateModal.value = true
  } else {
    await loadToolProvider(provider.id)
    resetCliForm()
    cliForm.value.name = tool_provider.value.name
    cliForm.value.description = tool_provider.value.description || ''
    cliForm.value.cli_manifest = JSON.stringify(tool_provider.value.config?.manifest || {}, null, 2)
    showCliUpdateModal.value = true
  }
}

const handleDelete = () => {
  const provider = activeProvider.value
  if (!provider?.id) return

  const successCallback = async () => {
    handleCancel()
    showIdx.value = -1
    await loadProviders(true)
  }

  handleDeleteProvider(provider.id, successCallback)
}

const handleSubmitOpenApi = async ({
  values,
  errors,
}: {
  values: Record<string, any>
  errors: Record<string, ValidatedError> | undefined
}) => {
  if (errors) return
  if (props.createType === 'tool') {
    await handleCreateProvider({ source_type: 'api', ...(values as CreateToolProviderRequest) })
  } else if (showOpenApiUpdateModal.value) {
    await handleUpdateProvider(activeProvider.value.id, { source_type: 'api', ...(values as CreateToolProviderRequest) })
  }
  handleCancel()
  showIdx.value = -1
  await loadProviders(true)
}

const handleSubmitMcp = async ({
  values,
  errors,
}: {
  values: Record<string, any>
  errors: Record<string, ValidatedError> | undefined
}) => {
  if (errors) return
  if (props.createType === 'mcp_tool') {
    await handleCreateProvider({ source_type: 'mcp', ...(values as CreateToolProviderRequest) })
  } else if (showMcpUpdateModal.value) {
    await handleUpdateProvider(activeProvider.value.id, { source_type: 'mcp', ...(values as CreateToolProviderRequest) })
  }
  handleCancel()
  showIdx.value = -1
  await loadProviders(true)
}

const handleSubmitCli = async ({ values, errors }: { values: Record<string, any>; errors: Record<string, ValidatedError> | undefined }) => {
  if (errors) return
  let manifest: Record<string, any>
  try {
    manifest = JSON.parse(cliForm.value.cli_manifest)
  } catch (error) {
    window.console.error(error)
    return
  }
  const payload: CreateToolProviderRequest = {
    source_type: 'cli',
    name: values.name,
    description: values.description,
    cli_manifest: manifest,
  }
  if (props.createType === 'cli_tool') await handleCreateProvider(payload)
  else if (showCliUpdateModal.value) await handleUpdateProvider(activeProvider.value.id, payload)
  handleCancel()
  showIdx.value = -1
  await loadProviders(true)
}

const handleCancel = () => {
  resetOpenApiForm()
  resetMcpForm()
  resetCliForm()
  emits('update:create-type', '')
  showOpenApiUpdateModal.value = false
  showMcpUpdateModal.value = false
  showCliUpdateModal.value = false
}

onMounted(() => loadProviders(true))

watch(pluginProviders, (providers) => {
  const providerId = String(route.query.provider_id || '')
  if (!providerId || showIdx.value !== -1) return
  const index = providers.findIndex((provider) => provider.id === providerId)
  if (index >= 0) showIdx.value = index
}, { immediate: true })

watch(
  () => route.query?.search_word,
  () => {
    loadProviders(true)
  },
)

watch(
  () => route.query?.create_type,
  (newValue) => {
    if (newValue === 'tool' || newValue === 'mcp_tool' || newValue === 'cli_tool') emits('update:create-type', String(newValue))
  },
  { immediate: true },
)
</script>

<template>
  <a-spin
    :loading="loading"
    class="workbench-list-content scrollbar-w-none"
    @scroll="handleScroll"
  >
    <WorkbenchListToolbar
      ref="toolbarRef"
      v-model="selectedCategoryId"
      asset-type="tool"
      :assets="pluginProviders.map((item) => ({ id: item.id, name: item.name, assetType: 'tool_provider' }))"
      route-search
      :empty="visiblePluginProviders.length === 0"
      @filter="setCategoryFilter"
    />
    <a-row class="workbench-list-grid flex-1" :gutter="[20, 20]">
      <a-col v-for="provider in visiblePluginProviders" :key="`${provider.plugin_type}-${provider.id}`" :span="6">
        <WorkbenchAssetCard
          :name="provider.name"
          :description="provider.description"
          :meta="`${t('space.provider')} ${provider.name} · ${provider.tools.length} ${t('space.pluginUnit')}`"
          :status="provider.plugin_label"
          :status-color="provider.plugin_type === 'mcp_tool' ? 'arcoblue' : 'green'"
          open-mode="drawer"
          @open="openProviderInDrawer(provider.id)"
        >
          <template #footer>
            <div class="flex min-w-0 items-center gap-1.5">
              <a-avatar :size="18" class="bg-blue-700"><icon-user /></a-avatar>
              <span class="truncate">
                {{ t('space.ownerName') }} · {{ t('space.editTime') }}
                {{ moment((provider.updated_at || provider.created_at) * 1000).format('MM-DD HH:mm') }}
              </span>
            </div>
          </template>
        </WorkbenchAssetCard>
      </a-col>
      <a-col v-if="selectedCategoryId" :span="6">
        <WorkbenchAddCard title="添加工具" @click="toolbarRef?.openCategoryContentPicker()" />
      </a-col>
      <a-col v-if="visiblePluginProviders.length === 0 && !selectedCategoryId" :span="24">
        <a-empty
          :description="t('space.emptyTools')"
          class="h-[400px] flex flex-col items-center justify-center"
        />
      </a-col>
    </a-row>

    <a-row v-if="loading && hasMore">
      <a-col :span="24" align="center">
        <a-space class="my-4">
          <a-spin />
          <div class="text-gray-400">{{ t('common.loading') }}</div>
        </a-space>
      </a-col>
    </a-row>

    <a-drawer
      :visible="showIdx != -1"
      :width="350"
      :footer="false"
      :title="t('space.toolDetail')"
      :drawer-style="{ background: 'var(--app-bg-muted)' }"
      @cancel="showIdx = -1"
    >
      <div v-if="showIdx != -1" class="">
        <div class="flex items-center gap-3 mb-3">
          <WorkbenchAssetVisual
            :name="activeProvider.name || (activeProvider.plugin_type === 'mcp_tool' ? 'MCP' : '工具')"
            :size="40"
          />
          <div class="flex flex-col min-w-0 flex-1">
            <div class="flex items-center gap-2 min-w-0">
              <div class="text-base text-gray-900 font-bold line-clamp-1 break-all">
                {{ activeProvider.name }}
              </div>
              <a-tag size="small" :color="activeProvider.plugin_type === 'mcp_tool' ? 'arcoblue' : 'green'">
                {{ activeProvider.plugin_label }}
              </a-tag>
            </div>
            <div class="text-xs text-gray-500 line-clamp-1">
              {{ t('space.provider') }} {{ activeProvider.name }} · {{ activeProvider.tools.length }} {{ t('space.pluginUnit') }}
            </div>
          </div>
        </div>
        <div class="leading-[18px] text-gray-500 mb-4">
          {{ activeProvider.description }}
        </div>
        <div v-if="activeProvider.plugin_type === 'mcp_tool'" class="text-xs text-gray-500 mb-4 break-all">
          {{ activeProvider.url }}
        </div>
        <a-button
          :loading="getToolProviderLoading"
          type="dashed"
          long
          class="mb-2 rounded-lg"
          @click="handleUpdate"
        >
          <template #icon>
            <icon-settings />
          </template>
          {{ t('space.editTool') }}
        </a-button>
        <hr class="my-4" />
        <div class="flex flex-col gap-2">
          <div class="text-xs text-gray-500">{{ t('space.includesTools', { count: activeProvider.tools.length }) }}</div>
          <a-card
            v-for="tool in activeProvider.tools"
            :key="tool.name"
            class="cursor-pointer flex flex-col rounded-xl"
          >
            <div class="font-bold text-gray-900 mb-2">{{ tool.name }}</div>
            <div class="text-gray-500 text-xs">{{ tool.description }}</div>
            <div v-if="tool.inputs?.length > 0" class="">
                <div class="flex items-center gap-2 my-4">
                <div class="text-xs font-bold text-gray-500">{{ t('space.params') }}</div>
                <hr class="flex-1" />
              </div>
              <div class="flex flex-col gap-4">
                <div v-for="input in tool.inputs" :key="input.name" class="flex flex-col gap-2">
                  <div class="flex items-center gap-2 text-xs">
                    <div class="text-gray-900 font-bold">{{ input.name }}</div>
                    <div class="text-gray-500">{{ t(`types.${input.type}`) }}</div>
                    <div v-if="input.required" class="text-red-700">{{ t('common.required') }}</div>
                  </div>
                  <div class="text-xs text-gray-500">{{ input.description }}</div>
                </div>
              </div>
            </div>
          </a-card>
        </div>
      </div>
    </a-drawer>

    <a-modal
      :width="630"
      :visible="props.createType === 'tool' || showOpenApiUpdateModal"
      hide-title
      :footer="false"
      modal-class="rounded-xl"
      @cancel="handleCancel"
    >
      <div class="flex items-center justify-between">
        <div class="text-lg font-bold text-gray-700">
          {{ props.createType === 'tool' ? t('space.newOpenApiPlugin') : t('space.updateOpenApiPlugin') }}
        </div>
        <a-button type="text" class="!text-gray-700" size="small" @click="handleCancel">
          <template #icon>
            <icon-close />
          </template>
        </a-button>
      </div>
      <div class="pt-6">
        <a-form ref="openApiFormRef" :model="openApiForm" @submit="handleSubmitOpenApi" layout="vertical">
          <a-form-item
            field="name"
            :label="t('space.pluginName')"
            asterisk-position="end"
            :rules="[{ required: true, message: t('space.pluginNameRequired') }]"
          >
            <a-input v-model="openApiForm.name" :placeholder="t('space.pluginNamePlaceholder')" show-word-limit :max-length="60" />
          </a-form-item>
          <a-form-item
            field="openapi_schema"
            label="OpenAPI Schema"
            asterisk-position="end"
            :rules="[{ required: true, message: t('space.openApiSchemaRequired') }]"
          >
            <a-textarea
              v-model="openApiForm.openapi_schema"
              :auto-size="{ minRows: 4, maxRows: 6 }"
              :placeholder="t('space.openApiSchemaPlaceholder')"
              @blur="
                () => {
                  if (openApiForm.openapi_schema.trim() !== '') handleValidate('api', openApiForm.openapi_schema)
                }
              "
            />
          </a-form-item>
          <a-form-item :label="t('space.availableTools')">
            <div class="rounded-lg border border-gray-200 w-full overflow-x-auto">
              <table class="w-full leading-[18px] text-xs text-gray-700 font-normal">
                <thead class="text-gray-500">
                  <tr class="border-b border-gray-200">
                    <th class="p-2 pl-3 font-medium">{{ t('space.name') }}</th>
                    <th class="p-2 pl-3 font-medium w-[236px]">{{ t('space.description') }}</th>
                    <th class="p-2 pl-3 font-medium">{{ t('space.method') }}</th>
                    <th class="p-2 pl-3 font-medium">{{ t('space.path') }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(tool, idx) in apiToolsPreview" :key="idx" class="border-b last:border-0 border-gray-200 text-gray-700">
                    <td class="p-2 pl-3">{{ tool.name }}</td>
                    <td class="p-2 pl-3 w-[236px]">{{ tool.description }}</td>
                    <td class="p-2 pl-3">{{ tool.method }}</td>
                    <td class="p-2 pl-3 w-[62px]">{{ tool.path }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </a-form-item>
          <a-form-item label="Headers">
            <div class="rounded-lg border border-gray-200 w-full overflow-x-auto">
              <table class="w-full leading-[18px] text-xs text-gray-700 font-normal mb-3">
                <thead class="text-gray-500">
                  <tr class="border-b border-gray-200">
                    <th class="p-2 pl-3 font-medium">Key</th>
                    <th class="p-2 pl-3 font-medium">Value</th>
                    <th class="p-2 pl-3 font-medium w-[50px]">{{ t('common.actions') }}</th>
                  </tr>
                </thead>
                <tbody v-if="openApiForm.headers.length > 0" class="border-b border-gray-200">
                  <tr v-for="(header, idx) in openApiForm.headers" :key="idx" class="border-b last:border-0 border-gray-200">
                    <td class="p-2 pl-3">
                      <a-form-item :field="`headers[${idx}].key`" hide-label class="m-0">
                        <a-input v-model="header.key" :placeholder="t('space.headerKeyPlaceholder')" />
                      </a-form-item>
                    </td>
                    <td class="p-2 pl-3">
                      <a-form-item :field="`headers[${idx}].value`" hide-label class="m-0">
                        <a-input v-model="header.value" :placeholder="t('space.headerValuePlaceholder')" />
                      </a-form-item>
                    </td>
                    <td class="p-2 pl-3">
                      <a-button size="mini" type="text" class="!text-gray-700" @click="openApiForm.headers.splice(idx, 1)">
                        <template #icon>
                          <icon-delete />
                        </template>
                      </a-button>
                    </td>
                  </tr>
                </tbody>
              </table>
              <a-button size="mini" class="rounded ml-3 mb-3 !text-gray-700" @click="openApiForm.headers.push({ key: '', value: '' })">
                <template #icon>
                  <icon-plus />
                </template>
                {{ t('space.addParam') }}
              </a-button>
            </div>
          </a-form-item>
          <div class="flex items-center justify-between">
            <a-button v-if="showOpenApiUpdateModal" class="rounded-lg !text-red-700" @click="handleDelete">
              {{ t('common.delete') }}
            </a-button>
            <div v-else></div>
            <a-space :size="16">
              <a-button class="rounded-lg" @click="handleCancel">{{ t('common.cancel') }}</a-button>
              <a-button
                :loading="toolMutationLoading"
                type="primary"
                html-type="submit"
                class="rounded-lg"
              >
                {{ t('common.save') }}
              </a-button>
            </a-space>
          </div>
        </a-form>
      </div>
    </a-modal>

    <a-modal
      :width="700"
      :visible="props.createType === 'mcp_tool' || showMcpUpdateModal"
      hide-title
      :footer="false"
      modal-class="rounded-xl"
      @cancel="handleCancel"
    >
      <div class="flex items-center justify-between">
        <div class="text-lg font-bold text-gray-700">
          {{ props.createType === 'mcp_tool' ? t('space.newMcpServer') : t('space.updateMcpServer') }}
        </div>
        <a-button type="text" class="!text-gray-700" size="small" @click="handleCancel">
          <template #icon>
            <icon-close />
          </template>
        </a-button>
      </div>
      <div class="pt-6">
        <a-form ref="mcpFormRef" :model="mcpForm" @submit="handleSubmitMcp" layout="vertical">
          <a-form-item
            field="mcp_schema"
            :label="t('space.mcpJsonConfig')"
            asterisk-position="end"
            :rules="[{ required: true, message: t('space.mcpJsonRequired') }]"
          >
            <a-textarea
              v-model="mcpForm.mcp_schema"
              :auto-size="{ minRows: 12, maxRows: 18 }"
              :placeholder="t('space.mcpJsonPlaceholder')"
              @blur="
                () => {
                  if (mcpForm.mcp_schema.trim() !== '') handleValidate('mcp', mcpForm.mcp_schema)
                }
              "
            />
          </a-form-item>
          <a-form-item :label="t('space.serversAndTools')">
            <a-spin :loading="validateSchemaLoading" class="block w-full">
            <div class="rounded-lg border border-gray-200 w-full overflow-x-auto">
              <table class="w-full leading-[18px] text-xs text-gray-700 font-normal">
                <thead class="text-gray-500">
                  <tr class="border-b border-gray-200">
                    <th class="p-2 pl-3 font-medium">{{ t('space.server') }}</th>
                    <th class="p-2 pl-3 font-medium">{{ t('space.transport') }}</th>
                    <th class="p-2 pl-3 font-medium w-[260px]">{{ t('space.address') }}</th>
                    <th class="p-2 pl-3 font-medium">{{ t('space.toolCount') }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="server in mcpServersPreview" :key="server.name" class="border-b last:border-0 border-gray-200 text-gray-700">
                    <td class="p-2 pl-3">{{ server.name }}</td>
                    <td class="p-2 pl-3">{{ server.config?.transport }}</td>
                    <td class="p-2 pl-3 w-[260px] break-all">{{ server.config?.url }}</td>
                    <td class="p-2 pl-3">{{ server.tools?.length ?? 0 }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            </a-spin>
          </a-form-item>
          <div class="flex items-center justify-between">
            <a-button v-if="showMcpUpdateModal" class="rounded-lg !text-red-700" @click="handleDelete">
              {{ t('common.delete') }}
            </a-button>
            <div v-else></div>
            <a-space :size="16">
              <a-button class="rounded-lg" @click="handleCancel">{{ t('common.cancel') }}</a-button>
              <a-button
                :loading="toolMutationLoading"
                type="primary"
                html-type="submit"
                class="rounded-lg"
              >
                {{ showMcpUpdateModal ? t('common.update') : t('common.add') }}
              </a-button>
            </a-space>
          </div>
        </a-form>
      </div>
    </a-modal>

    <a-modal
      :width="720"
      :visible="props.createType === 'cli_tool' || showCliUpdateModal"
      hide-title
      :footer="false"
      modal-class="rounded-xl"
      @cancel="handleCancel"
    >
      <div class="flex items-center justify-between">
        <div class="text-lg font-bold text-gray-700">
          {{ props.createType === 'cli_tool' ? t('space.addCliTool') : t('space.updateCliTool') }}
        </div>
        <a-button type="text" class="!text-gray-700" size="small" @click="handleCancel">
          <template #icon><icon-close /></template>
        </a-button>
      </div>
      <div class="pt-6">
        <a-form ref="cliFormRef" :model="cliForm" layout="vertical" @submit="handleSubmitCli">
          <a-form-item field="name" :label="t('space.pluginName')" :rules="[{ required: true, message: t('space.pluginNameRequired') }]">
            <a-input v-model="cliForm.name" :placeholder="t('space.cliNamePlaceholder')" />
          </a-form-item>
          <a-form-item field="description" :label="t('space.description')">
            <a-input v-model="cliForm.description" :placeholder="t('space.cliDescriptionPlaceholder')" />
          </a-form-item>
          <a-form-item field="cli_manifest" label="CLI Manifest" :rules="[{ required: true, message: t('space.cliManifestRequired') }]">
            <a-textarea
              v-model="cliForm.cli_manifest"
              :auto-size="{ minRows: 12, maxRows: 22 }"
              :placeholder="t('space.cliManifestPlaceholder')"
              @blur="() => { if (cliForm.cli_manifest.trim() !== '') handleValidate('cli', cliForm.cli_manifest) }"
            />
          </a-form-item>
          <a-form-item label="Operations">
            <div class="rounded-lg border border-gray-200 w-full overflow-x-auto">
              <table class="w-full leading-[18px] text-xs text-gray-700 font-normal">
                <thead class="text-gray-500"><tr class="border-b border-gray-200"><th class="p-2 pl-3 text-left">{{ t('space.name') }}</th><th class="p-2 pl-3 text-left">{{ t('space.description') }}</th><th class="p-2 pl-3 text-left">Effect</th></tr></thead>
                <tbody><tr v-for="item in cliToolsPreview" :key="item.name" class="border-b last:border-0 border-gray-200"><td class="p-2 pl-3">{{ item.name }}</td><td class="p-2 pl-3">{{ item.description }}</td><td class="p-2 pl-3">{{ item.effect || 'read' }}</td></tr></tbody>
              </table>
            </div>
          </a-form-item>
          <div class="flex items-center justify-between">
            <a-button v-if="showCliUpdateModal" class="rounded-lg !text-red-700" @click="handleDelete">{{ t('common.delete') }}</a-button>
            <div v-else />
            <a-space :size="16">
              <a-button class="rounded-lg" @click="handleCancel">{{ t('common.cancel') }}</a-button>
              <a-button :loading="toolMutationLoading" type="primary" html-type="submit" class="rounded-lg">{{ showCliUpdateModal ? t('common.update') : t('common.add') }}</a-button>
            </a-space>
          </div>
        </a-form>
      </div>
    </a-modal>
  </a-spin>
</template>

<style scoped>
</style>
