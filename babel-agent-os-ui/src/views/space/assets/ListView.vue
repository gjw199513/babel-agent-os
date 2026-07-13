<script setup lang="ts">
import moment from 'moment/moment'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MermaidOutput from '@/components/preview/MermaidOutput.vue'
import type { SolutionAsset, SolutionAssetVersion } from '@/models/spec-to-graph'
import { getSolutionAsset, getSolutionAssetVersions, getSolutionAssets } from '@/services/spec-to-graph'

const route = useRoute()
const router = useRouter()

const assets = ref<SolutionAsset[]>([])
const loading = ref(false)
const detailLoading = ref(false)
const drawerVisible = ref(false)
const activeAsset = ref<SolutionAsset | null>(null)
const assetVersions = ref<SolutionAssetVersion[]>([])
const selectedVersion = ref<SolutionAssetVersion | null>(null)
const paginator = ref({
  current_page: 1,
  page_size: 20,
  total_page: 0,
  total_record: 0,
})

const activeVersion = computed<Record<string, any>>(() => selectedVersion.value ?? activeAsset.value?.version ?? {})
const activeNodeSummaries = computed(() => {
  const nodes = activeVersion.value?.node_summaries
  return Array.isArray(nodes) ? nodes : []
})
const activeSpec = computed(() => activeVersion.value?.spec ?? {})
const activeMermaid = computed(() => String(activeVersion.value?.mermaid ?? ''))
const sourcePreview = computed(() => String(activeVersion.value?.source_text ?? ''))
const activeSnapshot = computed<Record<string, any>>(() => activeVersion.value?.snapshot ?? {})
const activeTimeline = computed(() => {
  const timeline = activeSnapshot.value?.timeline
  return Array.isArray(timeline) ? timeline : []
})
const activeFiles = computed<Record<string, string>>(() => {
  const files = activeSnapshot.value?.files
  return files && typeof files === 'object' ? files : {}
})
const activeRun = computed<Record<string, any>>(() => activeSnapshot.value?.html_demo_run ?? {})
const projectId = computed(() => String(activeAsset.value?.metadata?.project_id ?? ''))
const isCodeFirstAsset = computed(() => activeAsset.value?.source_type === 'code_first')
const codeFirstContract = computed<Record<string, any>>(() => activeSnapshot.value?.contract ?? activeSpec.value ?? {})
const codeFirstInput = computed(() => activeRun.value?.inputs ?? codeFirstContract.value?.example_input ?? {})
const codeFirstOutput = computed(() => {
  if (activeRun.value?.status) return activeRun.value.output ?? { error: activeRun.value.error || '运行失败' }
  return { status: '尚未运行' }
})
const formatReadableValue = (value: unknown) => {
  if (value === undefined || value === null || value === '') return '—'
  if (typeof value === 'string') return value.length > 360 ? `${value.slice(0, 360)}…` : value
  if (Array.isArray(value)) return `已记录 ${value.length} 项`
  if (typeof value === 'object') return '已记录结构化内容'
  return String(value)
}
const codeFirstInputCards = computed(() => {
  const fields = Array.isArray(codeFirstContract.value?.inputs) ? codeFirstContract.value.inputs : []
  return fields.map((field: Record<string, any>) => ({
    label: String(field.label || field.name || '输入'),
    value: formatReadableValue(codeFirstInput.value?.[field.name]),
  }))
})
const codeFirstOutputCards = computed(() => {
  const output = codeFirstOutput.value
  if (!output || typeof output !== 'object') return [{ label: '结果', value: formatReadableValue(output) }]
  const labels: Record<string, string> = {
    status: '状态',
    filename: '结果文件',
    mime_type: '文件类型',
    paragraph_count: '段落数量',
    count: '处理数量',
    error: '错误原因',
  }
  return Object.entries(output)
    .filter(([key]) => key !== 'content_base64')
    .map(([key, value]) => ({ label: labels[key] || key, value: formatReadableValue(value) }))
})
const activeConversation = computed<Array<Record<string, any>>>(() => {
  const messages = activeSnapshot.value?.conversation
  if (Array.isArray(messages) && messages.length) return messages
  return activeTimeline.value.flatMap((event: Record<string, any>) => {
    const payload = event.payload ?? {}
    if (event.type === 'project_created') return [{ role: 'user', type: 'requirement', content: payload.requirement || sourcePreview.value, data: {}, created_at: event.created_at }]
    if (event.type === 'code_generated') return [{ role: 'assistant', type: 'code_generated', content: '代码与测试已生成。', data: payload, created_at: event.created_at }]
    if (event.type === 'html_demo_run') return [
      { role: 'user', type: 'demo_input', content: '提交一次试运行输入。', data: { inputs: payload.inputs ?? {} }, created_at: event.created_at },
      { role: 'assistant', type: 'demo_output', content: payload.status === 'succeeded' ? '试运行完成。' : '试运行失败。', data: { output: payload.output ?? {}, error: payload.error ?? '' }, created_at: event.created_at },
    ]
    if (event.type === 'user_feedback') return [{ role: 'user', type: 'feedback', content: payload.feedback || '', data: {}, created_at: event.created_at }]
    if (event.type === 'code_repaired') return [{ role: 'assistant', type: 'code_repaired', content: '已根据反馈更新代码，并完成回归测试。', data: payload, created_at: event.created_at }]
    if (event.type === 'workflow_compiled') return [{ role: 'assistant', type: 'workflow_compiled', content: '已保存为 Workflow 初始版本。', data: payload, created_at: event.created_at }]
    return []
  })
})
const jsonText = (value: unknown) => JSON.stringify(value ?? {}, null, 2)

const resetPaginator = () => {
  paginator.value = {
    current_page: 1,
    page_size: 20,
    total_page: 0,
    total_record: 0,
  }
}

const loadAssets = async (init = false) => {
  if (init) {
    resetPaginator()
  } else if (paginator.value.current_page > paginator.value.total_page) {
    return
  }

  try {
    loading.value = true
    const resp = await getSolutionAssets({
      current_page: paginator.value.current_page,
      page_size: paginator.value.page_size,
      search_word: String(route.query?.search_word ?? ''),
    })
    paginator.value = resp.data.paginator
    if (paginator.value.current_page <= paginator.value.total_page) {
      paginator.value.current_page += 1
    }
    assets.value = init ? resp.data.list : [...assets.value, ...resp.data.list]
  } finally {
    loading.value = false
  }
}

const handleScroll = async (event: UIEvent) => {
  const { scrollTop, scrollHeight, clientHeight } = event.target as HTMLElement
  if (scrollTop + clientHeight >= scrollHeight - 10 && !loading.value) {
    await loadAssets(false)
  }
}

const openAsset = async (asset: SolutionAsset) => {
  try {
    detailLoading.value = true
    drawerVisible.value = true
    const [detail, versions] = await Promise.all([getSolutionAsset(asset.id), getSolutionAssetVersions(asset.id)])
    activeAsset.value = detail.data
    assetVersions.value = versions.data
    selectedVersion.value = versions.data.find((version) => version.id === detail.data.current_version_id) ?? versions.data[0] ?? null
  } finally {
    detailLoading.value = false
  }
}

const openAssetById = async (assetId: string) => {
  if (!assetId) return
  await openAsset({ id: assetId } as SolutionAsset)
}

const openWorkflowInNewTab = (workflowId?: string) => {
  if (!workflowId) return
  const { href } = router.resolve({
    name: 'space-workflows-detail',
    params: { workflow_id: workflowId },
  })
  window.open(href, '_blank', 'noopener,noreferrer')
}

const openCodeProject = async () => {
  if (!projectId.value) return
  drawerVisible.value = false
  await router.push({ name: 'space-workflows-spec-to-graph', query: { project_id: projectId.value } })
}

onMounted(async () => {
  await loadAssets(true)
  if (typeof route.query.asset_id === 'string') await openAssetById(route.query.asset_id)
})

watch(
  () => route.query?.search_word,
  async () => await loadAssets(true),
)

watch(
  () => route.query?.asset_id,
  async (assetId) => {
    if (typeof assetId === 'string' && assetId !== activeAsset.value?.id) await openAssetById(assetId)
  },
)
</script>

<template>
  <a-spin
    :loading="loading"
    class="block h-full w-full scrollbar-w-none overflow-scroll"
    @scroll="handleScroll"
  >
    <div class="mb-4 flex items-center justify-between rounded-lg border border-gray-200 bg-white px-4 py-3">
      <div class="text-base font-semibold text-gray-900">资产</div>
      <a-tag color="blue">{{ paginator.total_record }} 个资产</a-tag>
    </div>

    <a-row :gutter="[20, 20]">
      <a-col v-for="asset in assets" :key="asset.id" :span="6">
        <a-card hoverable class="cursor-pointer rounded-lg" @click="openAsset(asset)">
          <div class="mb-3 flex items-start justify-between gap-3">
            <div class="min-w-0">
              <div class="line-clamp-1 text-base font-bold text-gray-900">{{ asset.name }}</div>
              <div class="mt-1 text-xs text-gray-500">
                {{ asset.source_type || 'text' }} · v{{ asset.version?.version_number || 1 }}
                <template v-if="asset.source_type === 'code_first'"> · {{ asset.metadata?.phase || '代码项目' }}</template>
              </div>
            </div>
            <a-tag :color="asset.status === 'draft' ? 'orange' : 'green'">{{ asset.status }}</a-tag>
          </div>

          <div class="mb-3 h-[72px] break-all text-sm leading-[18px] text-gray-500 line-clamp-4">
            {{ asset.description || '暂无描述' }}
          </div>

          <div class="mb-3 grid grid-cols-2 gap-2">
            <div class="rounded bg-gray-50 px-2 py-2">
              <div class="text-xs text-gray-400">节点</div>
              <div class="mt-1 text-sm font-semibold text-gray-900">
                {{ asset.version?.node_summaries?.length || 0 }}
              </div>
            </div>
            <div class="rounded bg-gray-50 px-2 py-2">
              <div class="text-xs text-gray-400">类型</div>
              <div class="mt-1 text-sm font-semibold text-gray-900">{{ asset.asset_type }}</div>
            </div>
          </div>

          <div class="flex items-center justify-between gap-2 text-xs text-gray-400">
            <span>{{ moment(asset.updated_at * 1000).format('MM-DD HH:mm') }}</span>
            <a-button
              v-if="asset.workflow_id"
              type="text"
              size="mini"
              title="打开工作流"
              @click.stop="openWorkflowInNewTab(asset.workflow_id)"
            >
              打开工作流
            </a-button>
          </div>
        </a-card>
      </a-col>

      <a-col v-if="assets.length === 0" :span="24">
        <a-empty description="暂无模板与方案" class="h-[400px] flex flex-col items-center justify-center" />
      </a-col>
    </a-row>

    <a-row v-if="paginator.total_page >= 2">
      <a-col v-if="paginator.current_page <= paginator.total_page" :span="24" align="center">
        <a-space class="my-4">
          <a-spin />
          <div class="text-gray-400">加载中</div>
        </a-space>
      </a-col>
      <a-col v-else :span="24" align="center">
        <div class="my-4 text-gray-400">已加载全部</div>
      </a-col>
    </a-row>

    <a-drawer
      v-model:visible="drawerVisible"
      :width="920"
      unmount-on-close
      :footer="false"
      :title="isCodeFirstAsset ? '项目记录' : '模板与方案详情'"
    >
      <a-spin :loading="detailLoading" class="block min-h-[360px]">
        <div v-if="activeAsset" class="space-y-4">
          <template v-if="isCodeFirstAsset">
            <div class="flex items-center justify-between gap-4">
              <div class="min-w-0 text-lg font-semibold text-gray-900">{{ activeAsset.name }}</div>
              <a-space>
                <a-button v-if="projectId" @click="openCodeProject">回到项目</a-button>
                <a-button v-if="activeAsset.workflow_id" type="primary" @click="openWorkflowInNewTab(activeAsset.workflow_id)">打开 Workflow</a-button>
              </a-space>
            </div>

            <section class="rounded-lg border border-gray-200 p-4">
              <div class="mb-2 text-sm font-semibold text-gray-900">输入</div>
              <dl class="grid gap-2 rounded bg-gray-50 p-3">
                <div v-for="item in codeFirstInputCards" :key="item.label" class="grid grid-cols-[112px_minmax(0,1fr)] gap-3 text-sm">
                  <dt class="text-gray-500">{{ item.label }}</dt>
                  <dd class="m-0 whitespace-pre-wrap break-words text-gray-800">{{ item.value }}</dd>
                </div>
              </dl>
            </section>
            <section class="rounded-lg border border-gray-200 p-4">
              <div class="mb-2 text-sm font-semibold text-gray-900">输出</div>
              <dl class="grid gap-2 rounded bg-gray-50 p-3">
                <div v-for="item in codeFirstOutputCards" :key="item.label" class="grid grid-cols-[112px_minmax(0,1fr)] gap-3 text-sm">
                  <dt class="text-gray-500">{{ item.label }}</dt>
                  <dd class="m-0 whitespace-pre-wrap break-words text-gray-800">{{ item.value }}</dd>
                </div>
              </dl>
            </section>

            <a-tabs default-active-key="conversation">
              <a-tab-pane key="conversation" title="聊天记录">
                <div class="space-y-3">
                  <article
                    v-for="message in activeConversation"
                    :key="`${message.created_at}-${message.type}`"
                    class="max-w-[88%] rounded-lg border p-3"
                    :class="message.role === 'user' ? 'ml-auto border-blue-100 bg-blue-50' : 'border-gray-200 bg-white'"
                  >
                    <div class="mb-1 flex items-center justify-between gap-3 text-xs text-gray-500">
                      <span>{{ message.role === 'user' ? '用户' : '助手' }} · {{ message.type }}</span>
                      <span>{{ new Date(message.created_at).toLocaleString() }}</span>
                    </div>
                    <div class="whitespace-pre-wrap text-sm text-gray-900">{{ message.content }}</div>
                  </article>
                  <a-empty v-if="activeConversation.length === 0" description="暂无聊天记录" />
                </div>
              </a-tab-pane>
              <a-tab-pane key="versions" title="版本记录">
                <div class="space-y-2">
                  <button
                    v-for="version in assetVersions"
                    :key="version.id"
                    type="button"
                    class="w-full rounded-lg border p-3 text-left transition"
                    :class="selectedVersion?.id === version.id ? 'border-blue-300 bg-blue-50' : 'border-gray-200 hover:bg-gray-50'"
                    @click="selectedVersion = version"
                  >
                    <div class="flex items-center justify-between gap-3"><span class="font-semibold text-gray-900">v{{ version.version_number }}</span><span class="text-xs text-gray-500">{{ version.snapshot?.stage || '项目快照' }}</span></div>
                    <div class="mt-1 text-sm text-gray-600">{{ version.change_summary?.[0] || '已保存项目版本。' }}</div>
                  </button>
                </div>
              </a-tab-pane>
              <a-tab-pane key="files" title="代码文件">
                <a-collapse :bordered="false">
                  <a-collapse-item v-for="(content, path) in activeFiles" :key="path" :header="path">
                    <pre class="max-h-[420px] overflow-auto rounded bg-gray-950 p-3 text-xs leading-5 text-gray-100">{{ content }}</pre>
                  </a-collapse-item>
                </a-collapse>
                <a-empty v-if="Object.keys(activeFiles).length === 0" description="该版本没有保存代码文件。" />
              </a-tab-pane>
            </a-tabs>
          </template>

          <template v-else>
          <div class="flex items-start justify-between gap-4">
            <div class="min-w-0">
              <div class="text-lg font-semibold text-gray-900">{{ activeAsset.name }}</div>
              <div class="mt-1 text-sm text-gray-500">{{ activeAsset.description || '暂无描述' }}</div>
            </div>
            <a-space>
              <a-tag>{{ activeAsset.source_type }}</a-tag>
              <a-tag color="orange">{{ activeAsset.status }}</a-tag>
              <a-button
                v-if="activeAsset.workflow_id"
                type="primary"
                title="打开工作流"
                @click="openWorkflowInNewTab(activeAsset.workflow_id)"
              >
                打开工作流
              </a-button>
              <a-button
                v-if="projectId"
                type="outline"
                @click="openCodeProject"
              >
                回到代码项目
              </a-button>
            </a-space>
          </div>

          <div class="grid grid-cols-3 gap-3">
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="mb-1 text-xs text-gray-500">目标</div>
              <div class="text-sm text-gray-900">{{ activeSpec.goal || '-' }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="mb-1 text-xs text-gray-500">输入</div>
              <div class="text-sm text-gray-900">{{ activeSpec.input_source || '-' }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 p-3">
              <div class="mb-1 text-xs text-gray-500">输出</div>
              <div class="text-sm text-gray-900">{{ activeSpec.expected_output || '-' }}</div>
            </div>
          </div>

          <a-tabs :default-active-key="assetVersions.length ? 'evidence' : 'graph'">
            <a-tab-pane v-if="assetVersions.length" key="evidence" title="过程证据">
              <div class="grid grid-cols-[210px_minmax(0,1fr)] gap-4">
                <div class="max-h-[520px] overflow-auto rounded-lg border border-gray-200 p-2">
                  <button
                    v-for="version in assetVersions"
                    :key="version.id"
                    type="button"
                    class="mb-1 w-full rounded px-3 py-2 text-left transition"
                    :class="selectedVersion?.id === version.id ? 'bg-orange-50 text-orange-700' : 'hover:bg-gray-50'"
                    @click="selectedVersion = version"
                  >
                    <div class="text-sm font-semibold">v{{ version.version_number }}</div>
                    <div class="mt-1 text-xs leading-5 text-gray-500">{{ version.change_summary?.[0] || '项目快照' }}</div>
                  </button>
                </div>
                <div class="min-w-0 space-y-4">
                  <div class="rounded-lg border border-orange-100 bg-orange-50 p-3">
                    <div class="text-xs font-semibold uppercase tracking-wider text-orange-700">{{ activeSnapshot.stage || '项目阶段' }}</div>
                    <div class="mt-2 text-sm text-gray-700">{{ activeVersion.change_summary?.[0] || '已保存项目快照。' }}</div>
                  </div>
                  <div v-if="activeRun.status" class="rounded-lg border border-gray-200 p-3">
                    <div class="mb-2 text-sm font-semibold text-gray-900">HTML 试运行</div>
                    <a-tag :color="activeRun.status === 'succeeded' ? 'green' : 'red'">{{ activeRun.status }}</a-tag>
                    <pre class="mt-3 max-h-[180px] overflow-auto rounded bg-gray-950 p-3 text-xs leading-5 text-gray-100">输入 {{ JSON.stringify(activeRun.inputs || {}, null, 2) }}\n输出 {{ JSON.stringify(activeRun.output || {}, null, 2) }}</pre>
                  </div>
                  <div class="rounded-lg border border-gray-200 p-3">
                    <div class="mb-2 text-sm font-semibold text-gray-900">保存的项目文件</div>
                    <div class="flex flex-wrap gap-2">
                      <a-tag v-for="(_, path) in activeFiles" :key="path" color="arcoblue">{{ path }}</a-tag>
                      <span v-if="Object.keys(activeFiles).length === 0" class="text-sm text-gray-400">该版本没有代码文件快照。</span>
                    </div>
                  </div>
                  <div class="rounded-lg border border-gray-200 p-3">
                    <div class="mb-2 text-sm font-semibold text-gray-900">事件时间线</div>
                    <div v-for="event in activeTimeline.slice().reverse()" :key="`${event.created_at}-${event.type}`" class="border-b border-dashed border-gray-100 py-2 last:border-b-0">
                      <div class="flex items-center justify-between gap-3"><span class="font-mono text-xs text-gray-800">{{ event.type }}</span><span class="text-xs text-gray-400">{{ new Date(event.created_at).toLocaleString() }}</span></div>
                    </div>
                    <a-empty v-if="activeTimeline.length === 0" description="暂无过程事件" />
                  </div>
                </div>
              </div>
            </a-tab-pane>
            <a-tab-pane key="graph" title="Mermaid">
              <div class="rounded-lg border border-gray-200 p-3">
                <mermaid-output
                  v-if="activeMermaid"
                  :id="`solution-asset-${activeAsset.id}`"
                  :value="activeMermaid"
                  :max-width="860"
                  :show-download-button="false"
                />
                <a-empty v-else description="暂无 Mermaid" />
              </div>
            </a-tab-pane>

            <a-tab-pane key="nodes" title="节点注释">
              <div class="rounded-lg border border-gray-200">
                <div
                  v-for="node in activeNodeSummaries"
                  :key="node.node_id"
                  class="grid grid-cols-[180px_minmax(0,1fr)] gap-3 border-b border-gray-100 px-3 py-3 last:border-b-0"
                >
                  <div class="min-w-0">
                    <div class="truncate text-sm font-medium text-gray-900">{{ node.node_name }}</div>
                    <div class="mt-1 flex flex-wrap gap-1">
                      <a-tag size="small">{{ node.workflow_node_type }}</a-tag>
                      <a-tag size="small" :color="node.status === 'generated' ? 'green' : 'orange'">
                        {{ node.status }}
                      </a-tag>
                    </div>
                  </div>
                  <div class="min-w-0">
                    <div class="text-sm text-gray-700">{{ node.responsibility }}</div>
                    <div v-if="node.annotation" class="mt-2 rounded bg-gray-50 px-2 py-1 text-xs text-gray-600">
                      {{ node.annotation }}
                    </div>
                    <div v-if="node.todo?.length" class="mt-2 flex flex-wrap gap-1">
                      <a-tag v-for="todo in node.todo" :key="todo" size="small" color="orange">
                        {{ todo }}
                      </a-tag>
                    </div>
                  </div>
                </div>
                <a-empty v-if="activeNodeSummaries.length === 0" description="暂无节点摘要" />
              </div>
            </a-tab-pane>

            <a-tab-pane key="source" title="原文快照">
              <pre class="max-h-[520px] overflow-auto rounded-lg bg-gray-950 p-4 text-xs leading-5 text-gray-100">{{ sourcePreview || '暂无原文快照' }}</pre>
            </a-tab-pane>
          </a-tabs>
          </template>
        </div>
      </a-spin>
    </a-drawer>
  </a-spin>
</template>
