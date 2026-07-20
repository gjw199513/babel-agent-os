<script setup lang="ts">
import moment from 'moment'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useFallbackHistoryToDraft, useGetPublishHistoriesWithPage } from '@/hooks/use-chat-service'
import type { GetPublishHistoriesWithPageResponse } from '@/models/chat-service'
import WorkbenchAssetVisual from '@/components/workbench/WorkbenchAssetVisual.vue'

type PublishHistory = GetPublishHistoriesWithPageResponse['data']['list'][number]
type ResourceDetail = {
  id: string
  name: string
  description?: string
  icon?: string
  type?: string
  provider_name?: string
  status?: string
  route_name?: string
  route_params?: Record<string, string>
  route_query?: Record<string, string>
}

// 1.定义组件所需要使用的数据
const props = defineProps({
  visible: { type: Boolean, required: true },
  app: { type: Object, required: true },
  disabled: { type: Boolean, default: false },
})
const emits = defineEmits(['update:visible', 'loadDraftChatServiceConfig'])
const { loading, paginator, publishHistories, loadPublishHistories } =
  useGetPublishHistoriesWithPage()
const { handleFallbackHistoryToDraft } = useFallbackHistoryToDraft()
const router = useRouter()
const selectedHistory = ref<PublishHistory | null>(null)
const detailVisible = ref(false)

const selectedModelName = computed(() => {
  const modelConfig = selectedHistory.value?.model_config
  return modelConfig?.display_name || modelConfig?.model || '未配置模型'
})

const selectedProviderName = computed(() => {
  const modelConfig = selectedHistory.value?.model_config
  return modelConfig?.provider_style || modelConfig?.provider || '未配置供应商'
})

const getDatasetName = (dataset: PublishHistory['datasets'][number]) => {
  return typeof dataset === 'string' ? dataset : dataset.name || dataset.id || '未命名知识库'
}

const getToolName = (toolItem: PublishHistory['tools'][number]) => {
  return typeof toolItem === 'string'
    ? toolItem
    : toolItem.tool?.label || toolItem.tool?.name || toolItem.tool?.id || '未命名工具'
}

const getWorkflowName = (workflow: PublishHistory['workflows'][number]) => {
  return typeof workflow === 'string' ? workflow : workflow.name || workflow.id || '未命名工作流'
}

const getFallbackResourceDetails = (
  type: 'datasets' | 'tools' | 'workflows',
): ResourceDetail[] => {
  if (!selectedHistory.value) {
    return []
  }

  if (type === 'datasets') {
    return selectedHistory.value.datasets.map((dataset) => ({
      id: typeof dataset === 'string' ? dataset : String(dataset.id || ''),
      name: getDatasetName(dataset),
      description: '',
      status: typeof dataset === 'string' ? 'missing' : 'available',
    }))
  }

  if (type === 'tools') {
    return selectedHistory.value.tools.map((toolItem) => ({
      id: typeof toolItem === 'string' ? toolItem : String(toolItem.tool?.id || toolItem.tool?.name || ''),
      name: getToolName(toolItem),
      description: typeof toolItem === 'string' ? '' : toolItem.tool?.description || '',
      status: typeof toolItem === 'string' ? 'missing' : 'available',
    }))
  }

  return selectedHistory.value.workflows.map((workflow) => ({
    id: typeof workflow === 'string' ? workflow : String(workflow.id || ''),
    name: getWorkflowName(workflow),
    description: typeof workflow === 'string' ? '' : workflow.description || '',
    status: typeof workflow === 'string' ? 'missing' : 'available',
  }))
}

const getResourceDetails = (
  type: 'datasets' | 'tools' | 'workflows',
): ResourceDetail[] => {
  const resources = selectedHistory.value?.resource_details?.[type]
  if (resources?.length) {
    return resources
  }
  return getFallbackResourceDetails(type)
}

const getResourceRoute = (resource: ResourceDetail) => {
  if (!resource.route_name || resource.status === 'missing') {
    return null
  }
  return {
    name: resource.route_name,
    params: resource.route_params || {},
    query: resource.route_query || {},
  }
}

const getResourceHref = (resource: ResourceDetail) => {
  const resourceRoute = getResourceRoute(resource)
  if (!resourceRoute) {
    return ''
  }
  return router.resolve(resourceRoute).href
}

const handleOpenDetail = (publishHistory: Record<string, any>) => {
  selectedHistory.value = publishHistory as PublishHistory
  detailVisible.value = true
}

const handleFallbackSelectedHistory = async () => {
  if (!selectedHistory.value) {
    return
  }

  await handleFallbackHistoryToDraft(
    String(props.app?.id),
    String(selectedHistory.value.id),
    async () => {
      detailVisible.value = false
      emits('update:visible', false)
      emits('loadDraftChatServiceConfig')
    },
  )
}

// 2.定义滚动分页函数
const handleScroll = async (event: UIEvent) => {
  // 1.获取滚动距离、可滚动的最大距离、客户端/浏览器窗口的高度
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement

  // 2.判断是否滑动到底部
  if (scrollTop + clientHeight >= scrollHeight - 10) {
    if (loading.value) {
      return
    }
    await loadPublishHistories(String(props.app?.id))
  }
}

// 2.监听visible属性
watch(
  () => props.visible,
  async (newValue) => {
    if (newValue) {
      await loadPublishHistories(String(props.app?.id), true)
    } else {
      publishHistories.value.splice(0, publishHistories.value.length)
      detailVisible.value = false
      selectedHistory.value = null
    }
  },
)
</script>

<template>
  <!-- 发布历史配置抽屉组件 -->
  <a-drawer
    :visible="props.visible"
    title="发布历史"
    :width="394"
    :footer="false"
    :drawer-style="{ backgroundColor: 'var(--app-bg-muted)' }"
    @cancel="() => emits('update:visible', false)"
  >
    <a-spin
      :loading="loading"
      class="block h-full w-full scrollbar-w-none overflow-scroll"
      @scroll="handleScroll"
    >
      <!-- 顶部的对话式服务信息 -->
      <div class="">
        <!-- 对话式服务基础信息 -->
        <div class="flex items-center gap-3 mb-3">
          <!-- 左侧图标 -->
          <WorkbenchAssetVisual :name="app?.name || '对话式服务'" :image="app?.icon" :size="40" />
          <!-- 右侧信息 -->
          <div class="flex flex-col">
            <div class="text-gray-700 font-bold">{{ app?.name }}</div>
            <div class="text-xs text-gray-500">
              最近编辑 · {{ moment(app?.draft_updated_at * 1000).format('YYYY-MM-DD HH:mm:ss') }}
            </div>
          </div>
        </div>
        <!-- 对话式服务描述 -->
        <div class="text-gray-500">{{ app?.description }}</div>
      </div>
      <!-- 中间分隔符 -->
      <a-divider />
      <!-- 记录总记录条数 -->
      <div class="text-gray-500 text-xs mb-[18px]">
        共计 {{ paginator.total_record }} 条发布记录
      </div>
      <!-- 底部的历史列表信息 -->
      <a-card
        v-for="(publishHistory, idx) in publishHistories"
        :key="publishHistory.id"
        hoverable
        class="rounded-lg mb-4 cursor-pointer group"
        @click="handleOpenDetail(publishHistory)"
      >
        <div class="flex items-center justify-between">
          <!-- 左侧版本信息 -->
          <div class="flex flex-col gap-2">
            <div class="flex items-center gap-2">
              <div class="font-bold text-gray-900">版本</div>
              <a-tag size="small" class="text-gray-700 rounded-lg !border !border-gray-100">
                # {{ String(publishHistory.version).padStart(3, '0') }}
              </a-tag>
              <a-tag
                v-if="idx === 0"
                size="small"
                class="text-gray-700 rounded-lg !border !border-gray-100"
              >
                当前版本
              </a-tag>
            </div>
            <div class="text-xs text-gray-500">
              发布时间：{{ moment(publishHistory.created_at * 1000).format('YYYY-MM-DD HH:mm') }}
            </div>
            <div class="flex flex-wrap items-center gap-2 text-xs text-gray-500">
              <span>{{ publishHistory.model_config?.display_name || publishHistory.model_config?.model || '未配置模型' }}</span>
              <span>·</span>
              <span>{{ publishHistory.datasets?.length || 0 }} 个知识库</span>
              <span>·</span>
              <span>{{ publishHistory.tools?.length || 0 }} 个工具</span>
              <span>·</span>
              <span>{{ publishHistory.workflows?.length || 0 }} 个工作流</span>
            </div>
          </div>
          <!-- 查看详情按钮 -->
          <a-button
            size="small"
            class="rounded-lg hidden group-hover:block"
            @click.stop="handleOpenDetail(publishHistory)"
          >
            查看详情
          </a-button>
        </div>
      </a-card>
      <!-- 数据加载状态 -->
      <div v-if="paginator.total_page >= 2 && (loading || paginator.current_page > paginator.total_page)" class="flex items-center justify-center">
        <!-- 数据加载中 -->
        <a-space v-if="loading" class="my-4">
          <a-spin />
          <div class="text-gray-400">加载中</div>
        </a-space>
        <!-- 数据加载完成 -->
        <div v-else class="text-gray-400 my-4">数据已加载完成</div>
      </div>
    </a-spin>
  </a-drawer>

  <a-modal
    v-model:visible="detailVisible"
    :width="760"
    title="发布版本详情"
    :ok-text="`回退到 #${String(selectedHistory?.version || 0).padStart(3, '0')}`"
    :ok-button-props="{ disabled: props.disabled }"
    cancel-text="关闭"
    @ok="handleFallbackSelectedHistory"
  >
    <div v-if="selectedHistory" class="space-y-5">
      <div class="flex items-start justify-between gap-4 rounded-lg border border-gray-100 bg-gray-50 p-4">
        <div class="min-w-0">
          <div class="mb-2 flex flex-wrap items-center gap-2">
            <a-tag size="small" class="rounded-lg !border !border-gray-100">
              # {{ String(selectedHistory.version).padStart(3, '0') }}
            </a-tag>
            <a-tag size="small" color="arcoblue">发布配置</a-tag>
          </div>
          <div class="truncate text-base font-bold text-gray-900">{{ selectedModelName }}</div>
          <div class="mt-1 text-xs text-gray-500">{{ selectedProviderName }}</div>
        </div>
        <div class="shrink-0 text-right text-xs text-gray-500">
          <div>发布时间</div>
          <div class="mt-1 font-medium text-gray-700">
            {{ moment(selectedHistory.created_at * 1000).format('YYYY-MM-DD HH:mm:ss') }}
          </div>
        </div>
      </div>

      <a-descriptions :column="3" bordered size="small">
        <a-descriptions-item label="上下文轮数">
          {{ selectedHistory.dialog_round || 0 }}
        </a-descriptions-item>
        <a-descriptions-item label="知识库">
          {{ selectedHistory.datasets?.length || 0 }}
        </a-descriptions-item>
        <a-descriptions-item label="工具">
          {{ selectedHistory.tools?.length || 0 }}
        </a-descriptions-item>
        <a-descriptions-item label="工作流">
          {{ selectedHistory.workflows?.length || 0 }}
        </a-descriptions-item>
        <a-descriptions-item label="长期记忆">
          {{ selectedHistory.long_term_memory?.enable ? '开启' : '关闭' }}
        </a-descriptions-item>
        <a-descriptions-item label="建议问题">
          {{ selectedHistory.suggested_after_answer?.enable ? '开启' : '关闭' }}
        </a-descriptions-item>
      </a-descriptions>

      <section>
        <div class="mb-2 text-sm font-semibold text-gray-900">人设与回复逻辑</div>
        <div class="max-h-40 overflow-auto whitespace-pre-wrap rounded-lg border border-gray-100 bg-white p-3 text-sm leading-6 text-gray-700">
          {{ selectedHistory.preset_prompt || '未配置' }}
        </div>
      </section>

      <section>
        <div class="mb-2 text-sm font-semibold text-gray-900">开场白</div>
        <div class="rounded-lg border border-gray-100 bg-white p-3 text-sm text-gray-700">
          {{ selectedHistory.opening_statement || '未配置' }}
        </div>
      </section>

      <section v-if="selectedHistory.opening_questions?.length">
        <div class="mb-2 text-sm font-semibold text-gray-900">开场建议问题</div>
        <div class="flex flex-wrap gap-2">
          <a-tag
            v-for="question in selectedHistory.opening_questions"
            :key="question"
            class="rounded-lg"
          >
            {{ question }}
          </a-tag>
        </div>
      </section>

      <section>
        <div class="mb-2 text-sm font-semibold text-gray-900">能力配置</div>
        <div class="grid grid-cols-1 gap-3 md:grid-cols-3">
          <div class="rounded-lg border border-gray-100 bg-white p-3">
            <div class="mb-2 text-xs text-gray-500">知识库</div>
            <div v-if="getResourceDetails('datasets').length" class="space-y-2">
              <div
                v-for="dataset in getResourceDetails('datasets')"
                :key="dataset.id || dataset.name"
                class="rounded border border-gray-100 px-2 py-1.5"
              >
                <div class="flex items-center justify-between gap-2">
                  <div class="min-w-0 truncate text-sm font-medium text-gray-900">
                    {{ dataset.name }}
                  </div>
                  <a-link
                    v-if="getResourceRoute(dataset)"
                    :href="getResourceHref(dataset)"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="shrink-0 text-xs text-blue-600 hover:text-blue-700"
                    title="打开知识库"
                  >
                    打开
                  </a-link>
                  <a-tag v-else size="small" color="gray" class="shrink-0">不可访问</a-tag>
                </div>
                <div v-if="dataset.description" class="mt-1 line-clamp-2 text-xs text-gray-500">
                  {{ dataset.description }}
                </div>
                <div v-if="dataset.status === 'missing' && dataset.id" class="mt-1 truncate text-xs text-gray-400">
                  ID: {{ dataset.id }}
                </div>
              </div>
            </div>
            <div v-else class="text-sm text-gray-400">未配置</div>
          </div>
          <div class="rounded-lg border border-gray-100 bg-white p-3">
            <div class="mb-2 text-xs text-gray-500">工具</div>
            <div v-if="getResourceDetails('tools').length" class="space-y-2">
              <div
                v-for="toolItem in getResourceDetails('tools')"
                :key="toolItem.id || toolItem.name"
                class="rounded border border-gray-100 px-2 py-1.5"
              >
                <div class="flex items-center justify-between gap-2">
                  <div class="min-w-0 truncate text-sm font-medium text-gray-900">
                    {{ toolItem.name }}
                  </div>
                  <a-link
                    v-if="getResourceRoute(toolItem)"
                    :href="getResourceHref(toolItem)"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="shrink-0 text-xs text-blue-600 hover:text-blue-700"
                    title="打开工具"
                  >
                    打开
                  </a-link>
                  <a-tag v-else size="small" color="gray" class="shrink-0">不可访问</a-tag>
                </div>
                <div v-if="toolItem.provider_name" class="mt-1 truncate text-xs text-gray-500">
                  {{ toolItem.provider_name }}
                </div>
                <div v-if="toolItem.description" class="mt-1 line-clamp-2 text-xs text-gray-500">
                  {{ toolItem.description }}
                </div>
                <div v-if="toolItem.status === 'missing' && toolItem.id" class="mt-1 truncate text-xs text-gray-400">
                  ID: {{ toolItem.id }}
                </div>
              </div>
            </div>
            <div v-else class="text-sm text-gray-400">未配置</div>
          </div>
          <div class="rounded-lg border border-gray-100 bg-white p-3">
            <div class="mb-2 text-xs text-gray-500">工作流</div>
            <div v-if="getResourceDetails('workflows').length" class="space-y-2">
              <div
                v-for="workflow in getResourceDetails('workflows')"
                :key="workflow.id || workflow.name"
                class="rounded border border-gray-100 px-2 py-1.5"
              >
                <div class="flex items-center justify-between gap-2">
                  <div class="min-w-0 truncate text-sm font-medium text-gray-900">
                    {{ workflow.name }}
                  </div>
                  <a-link
                    v-if="getResourceRoute(workflow)"
                    :href="getResourceHref(workflow)"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="shrink-0 text-xs text-blue-600 hover:text-blue-700"
                    title="打开工作流"
                  >
                    打开
                  </a-link>
                  <a-tag v-else size="small" color="gray" class="shrink-0">不可访问</a-tag>
                </div>
                <div v-if="workflow.description" class="mt-1 line-clamp-2 text-xs text-gray-500">
                  {{ workflow.description }}
                </div>
                <div v-if="workflow.status === 'missing' && workflow.id" class="mt-1 truncate text-xs text-gray-400">
                  ID: {{ workflow.id }}
                </div>
              </div>
            </div>
            <div v-else class="text-sm text-gray-400">未配置</div>
          </div>
        </div>
      </section>

      <a-collapse>
        <a-collapse-item header="原始配置" key="raw-config">
          <pre class="max-h-56 overflow-auto rounded-lg bg-gray-950 p-3 text-xs leading-5 text-gray-100">{{ JSON.stringify(selectedHistory, null, 2) }}</pre>
        </a-collapse-item>
      </a-collapse>
    </div>
  </a-modal>
</template>

<style scoped></style>
