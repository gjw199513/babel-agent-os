<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import MermaidOutput from '@/components/preview/MermaidOutput.vue'
import type { SolutionAsset, SolutionAssetVersion } from '@/models/spec-to-graph'
import { getSolutionAsset, getSolutionAssetVersions } from '@/services/spec-to-graph'

const props = defineProps<{
  assetId: string
}>()

const router = useRouter()
const loading = ref(false)
const activeAsset = ref<SolutionAsset | null>(null)
const assetVersions = ref<SolutionAssetVersion[]>([])
const selectedVersion = ref<SolutionAssetVersion | null>(null)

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

const loadDetail = async () => {
  if (!props.assetId) return
  loading.value = true
  try {
    const [detail, versions] = await Promise.all([getSolutionAsset(props.assetId), getSolutionAssetVersions(props.assetId)])
    activeAsset.value = detail.data
    assetVersions.value = versions.data
    selectedVersion.value = versions.data.find((version) => version.id === detail.data.current_version_id) ?? versions.data[0] ?? null
  } finally {
    loading.value = false
  }
}

const openWorkflowInNewTab = (workflowId?: string) => {
  if (!workflowId) return
  const { href } = router.resolve({ name: 'space-workflows-detail', params: { workflow_id: workflowId } })
  window.open(href, '_blank', 'noopener,noreferrer')
}

const openCodeProject = async () => {
  if (!projectId.value) return
  await router.push({ name: 'space-workflows-spec-to-graph', query: { project_id: projectId.value } })
}

onMounted(loadDetail)
watch(() => props.assetId, loadDetail)
</script>

<template>
  <a-spin :loading="loading" class="solution-asset-detail">
    <a-empty v-if="!activeAsset && !loading" description="未找到模板与方案" />
    <div v-else-if="activeAsset" class="solution-asset-detail__content">
      <template v-if="isCodeFirstAsset">
        <div class="solution-asset-detail__hero">
          <div class="min-w-0">
            <h1 class="solution-asset-detail__title">{{ activeAsset.name }}</h1>
            <p class="solution-asset-detail__subtitle">项目记录 · {{ activeAsset.description || '暂无描述' }}</p>
          </div>
          <a-space wrap>
            <a-button v-if="projectId" @click="openCodeProject">回到项目</a-button>
            <a-button v-if="activeAsset.workflow_id" type="primary" @click="openWorkflowInNewTab(activeAsset.workflow_id)">打开工作流</a-button>
          </a-space>
        </div>

        <section class="solution-detail-section">
          <div class="solution-detail-section__title">输入</div>
          <dl class="solution-detail-definition-list">
            <div v-for="item in codeFirstInputCards" :key="item.label" class="solution-detail-definition-row">
              <dt>{{ item.label }}</dt>
              <dd>{{ item.value }}</dd>
            </div>
          </dl>
        </section>
        <section class="solution-detail-section">
          <div class="solution-detail-section__title">输出</div>
          <dl class="solution-detail-definition-list">
            <div v-for="item in codeFirstOutputCards" :key="item.label" class="solution-detail-definition-row">
              <dt>{{ item.label }}</dt>
              <dd>{{ item.value }}</dd>
            </div>
          </dl>
        </section>

        <a-tabs default-active-key="conversation">
          <a-tab-pane key="conversation" title="聊天记录">
            <div class="space-y-3">
              <article
                v-for="message in activeConversation"
                :key="`${message.created_at}-${message.type}`"
                class="solution-detail-message"
                :class="message.role === 'user' ? 'solution-detail-message--user' : ''"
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
                class="solution-detail-version"
                :class="selectedVersion?.id === version.id ? 'solution-detail-version--active' : ''"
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
        <div class="solution-asset-detail__hero">
          <div class="min-w-0">
            <h1 class="solution-asset-detail__title">{{ activeAsset.name }}</h1>
            <p class="solution-asset-detail__subtitle">{{ activeAsset.description || '暂无描述' }}</p>
          </div>
          <a-space wrap>
            <a-tag>{{ activeAsset.source_type }}</a-tag>
            <a-tag color="orange">{{ activeAsset.status }}</a-tag>
            <a-button v-if="activeAsset.workflow_id" type="primary" @click="openWorkflowInNewTab(activeAsset.workflow_id)">打开工作流</a-button>
            <a-button v-if="projectId" type="outline" @click="openCodeProject">回到代码项目</a-button>
          </a-space>
        </div>

        <div class="solution-detail-summary-grid">
          <div class="solution-detail-section"><div class="solution-detail-section__label">目标</div><div class="solution-detail-section__value">{{ activeSpec.goal || '-' }}</div></div>
          <div class="solution-detail-section"><div class="solution-detail-section__label">输入</div><div class="solution-detail-section__value">{{ activeSpec.input_source || '-' }}</div></div>
          <div class="solution-detail-section"><div class="solution-detail-section__label">输出</div><div class="solution-detail-section__value">{{ activeSpec.expected_output || '-' }}</div></div>
        </div>

        <a-tabs :default-active-key="assetVersions.length ? 'evidence' : 'graph'">
          <a-tab-pane v-if="assetVersions.length" key="evidence" title="过程证据">
            <div class="solution-detail-evidence-grid">
              <div class="solution-detail-version-list">
                <button
                  v-for="version in assetVersions"
                  :key="version.id"
                  type="button"
                  class="solution-detail-version solution-detail-version--compact"
                  :class="selectedVersion?.id === version.id ? 'solution-detail-version--active' : ''"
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
                <div v-if="activeRun.status" class="solution-detail-section">
                  <div class="mb-2 text-sm font-semibold text-gray-900">HTML 试运行</div>
                  <a-tag :color="activeRun.status === 'succeeded' ? 'green' : 'red'">{{ activeRun.status }}</a-tag>
                  <pre class="mt-3 max-h-[180px] overflow-auto rounded bg-gray-950 p-3 text-xs leading-5 text-gray-100">输入 {{ JSON.stringify(activeRun.inputs || {}, null, 2) }}
输出 {{ JSON.stringify(activeRun.output || {}, null, 2) }}</pre>
                </div>
                <div class="solution-detail-section">
                  <div class="mb-2 text-sm font-semibold text-gray-900">保存的项目文件</div>
                  <div class="flex flex-wrap gap-2">
                    <a-tag v-for="(_, path) in activeFiles" :key="path" color="arcoblue">{{ path }}</a-tag>
                    <span v-if="Object.keys(activeFiles).length === 0" class="text-sm text-gray-400">该版本没有代码文件快照。</span>
                  </div>
                </div>
                <div class="solution-detail-section">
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
            <div class="solution-detail-section">
              <mermaid-output v-if="activeMermaid" :id="`solution-asset-${activeAsset.id}`" :value="activeMermaid" :max-width="1080" :show-download-button="false" />
              <a-empty v-else description="暂无 Mermaid" />
            </div>
          </a-tab-pane>
          <a-tab-pane key="nodes" title="节点注释">
            <div class="solution-detail-section">
              <div v-for="node in activeNodeSummaries" :key="node.node_id" class="grid grid-cols-[180px_minmax(0,1fr)] gap-3 border-b border-gray-100 px-3 py-3 last:border-b-0 solution-detail-node-row">
                <div class="min-w-0">
                  <div class="truncate text-sm font-medium text-gray-900">{{ node.node_name }}</div>
                  <div class="mt-1 flex flex-wrap gap-1"><a-tag size="small">{{ node.workflow_node_type }}</a-tag><a-tag size="small" :color="node.status === 'generated' ? 'green' : 'orange'">{{ node.status }}</a-tag></div>
                </div>
                <div class="min-w-0"><div class="text-sm text-gray-700">{{ node.responsibility }}</div><div v-if="node.annotation" class="mt-2 rounded bg-gray-50 px-2 py-1 text-xs text-gray-600">{{ node.annotation }}</div><div v-if="node.todo?.length" class="mt-2 flex flex-wrap gap-1"><a-tag v-for="todo in node.todo" :key="todo" size="small" color="orange">{{ todo }}</a-tag></div></div>
              </div>
              <a-empty v-if="activeNodeSummaries.length === 0" description="暂无节点摘要" />
            </div>
          </a-tab-pane>
          <a-tab-pane key="source" title="原文快照">
            <pre class="max-h-[620px] overflow-auto rounded-lg bg-gray-950 p-4 text-xs leading-5 text-gray-100">{{ sourcePreview || '暂无原文快照' }}</pre>
          </a-tab-pane>
        </a-tabs>
      </template>
    </div>
  </a-spin>
</template>

<style scoped>
.solution-asset-detail {
  display: block;
  min-height: 360px;
}

.solution-asset-detail__content {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 18px;
}

.solution-asset-detail__hero {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
  padding-bottom: 4px;
}

.solution-asset-detail__title {
  margin: 0;
  overflow: hidden;
  color: var(--app-text);
  font-size: clamp(22px, 2.2vw, 30px);
  font-weight: 760;
  letter-spacing: -0.035em;
  line-height: 1.2;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.solution-asset-detail__subtitle {
  max-width: 760px;
  margin: 6px 0 0;
  color: var(--app-text-muted);
  font-size: 14px;
  line-height: 22px;
}

.solution-detail-section {
  min-width: 0;
  border: 1px solid var(--app-border);
  border-radius: 14px;
  background: var(--app-surface-elevated);
  padding: 16px;
}

.solution-detail-section__title {
  margin-bottom: 10px;
  color: var(--app-text);
  font-size: 14px;
  font-weight: 700;
}

.solution-detail-section__label {
  margin-bottom: 6px;
  color: var(--app-text-muted);
  font-size: 12px;
}

.solution-detail-section__value {
  overflow-wrap: anywhere;
  color: var(--app-text);
  font-size: 14px;
  line-height: 22px;
}

.solution-detail-summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.solution-detail-definition-list {
  display: grid;
  gap: 8px;
  margin: 0;
  border-radius: 10px;
  background: var(--app-surface-muted);
  padding: 12px;
}

.solution-detail-definition-row {
  display: grid;
  grid-template-columns: minmax(96px, 112px) minmax(0, 1fr);
  gap: 12px;
  font-size: 14px;
  line-height: 22px;
}

.solution-detail-definition-row dt {
  color: var(--app-text-muted);
}

.solution-detail-definition-row dd {
  min-width: 0;
  margin: 0;
  overflow-wrap: anywhere;
  color: var(--app-text);
  white-space: pre-wrap;
}

.solution-detail-message {
  max-width: 88%;
  border: 1px solid var(--app-border);
  border-radius: 12px;
  background: var(--app-surface-elevated);
  padding: 12px;
}

.solution-detail-message--user {
  margin-left: auto;
  border-color: color-mix(in srgb, var(--app-primary) 18%, var(--app-border));
  background: var(--app-primary-soft);
}

.solution-detail-version {
  width: 100%;
  border: 1px solid var(--app-border);
  border-radius: 10px;
  background: var(--app-surface-elevated);
  padding: 12px;
  text-align: left;
  transition: border-color 160ms ease, background 160ms ease;
}

.solution-detail-version:hover,
.solution-detail-version--active {
  border-color: color-mix(in srgb, var(--app-primary) 42%, var(--app-border));
  background: var(--app-primary-soft);
}

.solution-detail-version--compact {
  margin-bottom: 4px;
  border-color: transparent;
  padding: 10px 12px;
}

.solution-detail-version-list {
  max-height: 560px;
  overflow: auto;
  border: 1px solid var(--app-border);
  border-radius: 14px;
  padding: 8px;
}

.solution-detail-evidence-grid {
  display: grid;
  grid-template-columns: 210px minmax(0, 1fr);
  gap: 16px;
}

.solution-detail-node-row {
  overflow-wrap: anywhere;
}

@media (max-width: 820px) {
  .solution-asset-detail__hero {
    flex-direction: column;
    gap: 14px;
  }

  .solution-detail-summary-grid,
  .solution-detail-evidence-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .solution-detail-version-list {
    max-height: 240px;
  }
}

@media (max-width: 560px) {
  .solution-detail-definition-row,
  .solution-detail-node-row {
    grid-template-columns: minmax(0, 1fr);
    gap: 2px;
  }

  .solution-detail-message {
    max-width: 100%;
  }

  .solution-asset-detail__title {
    white-space: normal;
  }
}
</style>
