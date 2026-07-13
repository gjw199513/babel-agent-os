<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import moment from 'moment'
import { Message } from '@arco-design/web-vue'
import { getWorkflowRunTraceDetail, getWorkflowRunTraces } from '@/services/workflow'
import type { WorkflowRunTrace, WorkflowRunTraceDetail, WorkflowRunTraceNode } from '@/models/workflow'
import { useAccountStore } from '@/stores/account'
import { localCache, LocalCacheNamespace } from '@/utils/local-cache'

const props = defineProps<{
  workflowId: string
}>()

interface WorkflowRunTracePanelState {
  visible: boolean
  selectedTraceId: string
  expandedNodeIds: string[]
}

const accountStore = useAccountStore()
const visible = ref(false)
const loadingHistory = ref(false)
const loadingDetail = ref(false)
const traces = ref<WorkflowRunTrace[]>([])
const selectedTraceId = ref('')
const detail = ref<WorkflowRunTraceDetail | null>(null)
const expandedNodeIds = ref<string[]>([])
const hydratedState = ref(false)

const statusMap: Record<string, { label: string; color: string }> = {
  running: { label: '运行中', color: 'blue' },
  succeeded: { label: '成功', color: 'green' },
  failed: { label: '失败', color: 'red' },
}

const selectedTrace = computed(() => {
  return traces.value.find((trace) => trace.id === selectedTraceId.value) || null
})

const cacheScope = computed(() => {
  return localCache.createScope({
    accountId: accountStore.account.id || 'anonymous',
    workflowId: props.workflowId || 'unknown',
  })
})

const cacheKey = computed(() => {
  return localCache.createKey({
    accountId: accountStore.account.id || 'anonymous',
    workflowId: props.workflowId || 'unknown',
    resourceType: 'run-trace-panel-state',
  })
})

const slowestNodeId = computed(() => {
  return String(detail.value?.slowest_node?.node_id || '')
})

const statusInfo = (status: string) => {
  return statusMap[status] || { label: status || '未知', color: 'gray' }
}

const formatTime = (timestamp?: number) => {
  if (!timestamp) return '-'
  return moment(timestamp * 1000).format('MM-DD HH:mm:ss')
}

const formatDuration = (seconds?: number) => {
  const value = Number(seconds || 0)
  if (value >= 1) return `${value.toFixed(2)}s`
  return `${Math.round(value * 1000)}ms`
}

const formatJson = (value: any) => {
  if (value === undefined || value === null || value === '') return '-'
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

const loadDetail = async (traceId: string) => {
  if (!props.workflowId || !traceId) return
  loadingDetail.value = true
  try {
    const response = await getWorkflowRunTraceDetail(props.workflowId, traceId)
    detail.value = response.data
    selectedTraceId.value = traceId
  } finally {
    loadingDetail.value = false
  }
}

const savePanelState = async () => {
  if (!props.workflowId || !hydratedState.value) return
  await localCache.set<WorkflowRunTracePanelState>(
    LocalCacheNamespace.workflowMonitoring,
    cacheKey.value,
    {
      visible: visible.value,
      selectedTraceId: selectedTraceId.value,
      expandedNodeIds: expandedNodeIds.value,
    },
    {
      scope: cacheScope.value,
      schemaVersion: 1,
    },
  )
}

const hydratePanelState = async () => {
  if (!props.workflowId) return
  const state = await localCache.get<WorkflowRunTracePanelState>(
    LocalCacheNamespace.workflowMonitoring,
    cacheKey.value,
  )
  hydratedState.value = true
  if (!state) return

  expandedNodeIds.value = state.expandedNodeIds || []
  selectedTraceId.value = state.selectedTraceId || ''
  if (state.visible) {
    visible.value = true
    await loadHistory(state.selectedTraceId)
  }
}

const loadHistory = async (preferredTraceId = '') => {
  if (!props.workflowId) return
  loadingHistory.value = true
  try {
    const response = await getWorkflowRunTraces(props.workflowId, 20)
    traces.value = response.data || []
    const preferredExists = traces.value.some((trace) => trace.id === preferredTraceId)
    const nextTraceId = preferredExists ? preferredTraceId : traces.value[0]?.id || ''
    selectedTraceId.value = nextTraceId
    if (nextTraceId) {
      await loadDetail(nextTraceId)
    } else {
      detail.value = null
    }
  } catch (error) {
    console.error('加载工作流运行监控失败:', error)
    Message.error('加载运行监控失败')
  } finally {
    loadingHistory.value = false
  }
}

const refresh = async () => {
  await loadHistory()
}

const openPanel = async () => {
  visible.value = true
  if (!traces.value.length) {
    await loadHistory()
  }
}

const selectTrace = async (trace: WorkflowRunTrace) => {
  if (trace.id === selectedTraceId.value) return
  await loadDetail(trace.id)
}

const payloadOf = (node: WorkflowRunTraceNode, key: string) => {
  return (node.payload || {})[key]
}

watch(
  () => props.workflowId,
  () => {
    traces.value = []
    selectedTraceId.value = ''
    detail.value = null
    expandedNodeIds.value = []
    hydratedState.value = false
    if (visible.value) {
      void loadHistory()
    }
    void hydratePanelState()
  },
)

watch(
  [visible, selectedTraceId, expandedNodeIds],
  () => {
    void savePanelState()
  },
  { deep: true },
)

void hydratePanelState()

defineExpose({ refresh })
</script>

<template>
  <a-button class="workflow-run-trace-trigger" size="small" @click="openPanel">
    <template #icon>
      <icon-schedule />
    </template>
    运行监控
  </a-button>

  <a-drawer
    v-model:visible="visible"
    title="Workflow 运行监控"
    :width="860"
    :footer="false"
    unmount-on-close
  >
    <div class="workflow-run-trace-panel">
      <div class="trace-history">
        <div class="trace-section-header">
          <div>
            <div class="trace-section-title">执行历史</div>
            <div class="trace-section-subtitle">最近 20 次调试运行</div>
          </div>
          <a-button size="mini" :loading="loadingHistory" @click="refresh">
            <template #icon>
              <icon-refresh />
            </template>
          </a-button>
        </div>

        <a-spin :loading="loadingHistory">
          <a-empty v-if="!traces.length" description="暂无运行记录" />
          <div v-else class="trace-history-list">
            <button
              v-for="trace in traces"
              :key="trace.id"
              type="button"
              class="trace-history-item"
              :class="{ active: trace.id === selectedTraceId }"
              @click="selectTrace(trace)"
            >
              <div class="trace-history-main">
                <a-tag size="small" :color="statusInfo(trace.status).color">
                  {{ statusInfo(trace.status).label }}
                </a-tag>
                <span>{{ formatTime(trace.created_at) }}</span>
              </div>
              <div class="trace-history-summary">{{ trace.summary || '无摘要' }}</div>
              <div class="trace-history-meta">
                <span>{{ trace.node_count }} 节点</span>
                <span>{{ formatDuration(trace.total_latency) }}</span>
              </div>
            </button>
          </div>
        </a-spin>
      </div>

      <div class="trace-detail">
        <a-spin :loading="loadingDetail">
          <a-empty v-if="!detail" description="选择一次运行查看详情" />
          <template v-else>
            <div class="trace-detail-header">
              <div class="trace-detail-title">
                <a-tag :color="statusInfo(detail.status).color">
                  {{ statusInfo(detail.status).label }}
                </a-tag>
                <span>{{ detail.summary || selectedTrace?.summary || '运行详情' }}</span>
              </div>
              <div class="trace-detail-time">
                {{ formatTime(detail.started_at || detail.created_at) }}
              </div>
            </div>

            <div class="trace-stat-grid">
              <div class="trace-stat">
                <span>总耗时</span>
                <strong>{{ formatDuration(detail.total_latency) }}</strong>
              </div>
              <div class="trace-stat">
                <span>节点数</span>
                <strong>{{ detail.node_count }}</strong>
              </div>
              <div class="trace-stat">
                <span>失败节点</span>
                <strong>{{ detail.failed_node_count }}</strong>
              </div>
              <div class="trace-stat">
                <span>Token</span>
                <strong>{{ detail.usage_summary.total_tokens || 0 }}</strong>
              </div>
            </div>

            <div v-if="detail.error" class="trace-error">{{ detail.error }}</div>

            <div class="trace-node-list">
              <div
                v-for="node in detail.nodes"
                :key="node.id"
                class="trace-node"
                :class="{ slowest: node.node_id === slowestNodeId }"
              >
                <div class="trace-node-index">{{ node.position + 1 }}</div>
                <div class="trace-node-body">
                  <div class="trace-node-header">
                    <div class="trace-node-title">
                      <span>{{ node.node_title || node.node_id }}</span>
                      <a-tag size="small" color="arcoblue">{{ node.node_type || 'node' }}</a-tag>
                      <a-tag v-if="node.node_id === slowestNodeId" size="small" color="orange">
                        最慢
                      </a-tag>
                    </div>
                    <div class="trace-node-meta">
                      <a-tag size="small" :color="statusInfo(node.status).color">
                        {{ statusInfo(node.status).label }}
                      </a-tag>
                      <span>{{ formatDuration(node.latency) }}</span>
                    </div>
                  </div>

                  <div class="trace-node-summary">{{ node.summary }}</div>

                  <div v-if="node.usages?.length" class="trace-node-usage">
                    <span v-for="usage in node.usages" :key="usage.id">
                      {{ usage.provider || 'LLM' }} {{ usage.model }} · {{ usage.total_tokens }} tokens
                    </span>
                  </div>

                  <a-collapse
                    v-model:active-key="expandedNodeIds"
                    :bordered="false"
                    class="trace-collapse"
                  >
                    <a-collapse-item header="输入 / 输出 / 错误详情" :key="node.id">
                      <div class="trace-payload-grid">
                        <div>
                          <div class="trace-payload-title">Inputs</div>
                          <pre>{{ formatJson(payloadOf(node, 'inputs')) }}</pre>
                        </div>
                        <div>
                          <div class="trace-payload-title">Outputs</div>
                          <pre>{{ formatJson(payloadOf(node, 'outputs')) }}</pre>
                        </div>
                        <div v-if="payloadOf(node, 'error')" class="trace-payload-full">
                          <div class="trace-payload-title">Error</div>
                          <pre>{{ formatJson(payloadOf(node, 'error')) }}</pre>
                        </div>
                      </div>
                    </a-collapse-item>
                  </a-collapse>
                </div>
              </div>
            </div>
          </template>
        </a-spin>
      </div>
    </div>
  </a-drawer>
</template>

<style scoped>
.workflow-run-trace-trigger {
  position: absolute;
  top: 16px;
  right: 16px;
  z-index: 40;
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 8px 24px rgb(15 23 42 / 10%);
}

.workflow-run-trace-panel {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 16px;
  height: calc(100vh - 112px);
  min-height: 560px;
}

.trace-history,
.trace-detail {
  min-height: 0;
}

.trace-history {
  border-right: 1px solid #e5e7eb;
  padding-right: 16px;
}

.trace-section-header,
.trace-detail-header,
.trace-node-header,
.trace-history-main,
.trace-history-meta,
.trace-node-title,
.trace-node-meta {
  display: flex;
  align-items: center;
}

.trace-section-header,
.trace-detail-header,
.trace-node-header {
  justify-content: space-between;
  gap: 12px;
}

.trace-section-title {
  color: #1f2937;
  font-size: 14px;
  font-weight: 700;
}

.trace-section-subtitle,
.trace-detail-time,
.trace-history-meta,
.trace-node-meta {
  color: #6b7280;
  font-size: 12px;
}

.trace-history-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 14px;
  max-height: calc(100vh - 178px);
  overflow-y: auto;
  padding-right: 2px;
}

.trace-history-item {
  width: 100%;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #ffffff;
  cursor: pointer;
  padding: 10px;
  text-align: left;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease;
}

.trace-history-item.active,
.trace-history-item:hover {
  border-color: #2563eb;
  background: #eff6ff;
}

.trace-history-main,
.trace-history-meta {
  justify-content: space-between;
  gap: 8px;
}

.trace-history-summary {
  display: -webkit-box;
  margin: 8px 0;
  overflow: hidden;
  color: #374151;
  font-size: 12px;
  line-height: 18px;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.trace-detail {
  overflow-y: auto;
  padding-right: 2px;
}

.trace-detail-title {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  color: #111827;
  font-size: 15px;
  font-weight: 700;
}

.trace-detail-title span:last-child {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.trace-stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin: 16px 0;
}

.trace-stat {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 10px;
}

.trace-stat span {
  display: block;
  color: #6b7280;
  font-size: 12px;
}

.trace-stat strong {
  display: block;
  margin-top: 4px;
  color: #111827;
  font-size: 16px;
}

.trace-error {
  margin-bottom: 16px;
  border-radius: 8px;
  background: #fef2f2;
  color: #b91c1c;
  font-size: 12px;
  line-height: 20px;
  padding: 10px 12px;
  white-space: pre-wrap;
}

.trace-node-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.trace-node {
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr);
  gap: 10px;
}

.trace-node-index {
  display: flex;
  width: 28px;
  height: 28px;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: #eef2ff;
  color: #3730a3;
  font-size: 12px;
  font-weight: 700;
}

.trace-node-body {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 12px;
}

.trace-node.slowest .trace-node-body {
  border-color: #f59e0b;
  background: #fffbeb;
}

.trace-node-title,
.trace-node-meta {
  gap: 8px;
}

.trace-node-title {
  min-width: 0;
  color: #111827;
  font-weight: 700;
}

.trace-node-title span:first-child {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.trace-node-summary {
  margin-top: 8px;
  color: #374151;
  font-size: 13px;
  line-height: 20px;
}

.trace-node-usage {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
  color: #4b5563;
  font-size: 12px;
}

.trace-collapse {
  margin-top: 8px;
}

.trace-payload-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.trace-payload-full {
  grid-column: 1 / -1;
}

.trace-payload-title {
  margin-bottom: 6px;
  color: #6b7280;
  font-size: 12px;
  font-weight: 700;
}

pre {
  max-height: 220px;
  overflow: auto;
  border-radius: 8px;
  background: #f9fafb;
  color: #374151;
  font-size: 12px;
  line-height: 18px;
  margin: 0;
  padding: 10px;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
