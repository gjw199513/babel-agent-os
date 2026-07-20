<script setup lang="ts">
import WorkflowHoverHint from '@/components/WorkflowHoverHint.vue'
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import type { WorkflowNodeDebugResult } from '../../hooks/use-workflow-debug-results'
import { useWorkflowDebugResults } from '../../hooks/use-workflow-debug-results'
import WorkflowOutputRenderer from '../WorkflowOutputRenderer.vue'

const props = defineProps<{
  nodeId: string
  result?: WorkflowNodeDebugResult | null
  outputFields?: Record<string, any>[]
}>()

const route = useRoute()
const historyVisible = ref(false)
const {
  pinnedNodeDebugRecords,
  nodeDebugHistories,
  nodeDebugLoading,
  runNodeDebugToHere,
  loadNodeDebugHistories,
  pinNodeDebugResult,
  unpinNodeDebugResult,
} = useWorkflowDebugResults()

const workflowId = computed(() => String(route.params?.workflow_id ?? ''))
const pinnedRecord = computed(() => pinnedNodeDebugRecords.value[props.nodeId])
const effectiveResult = computed(() => {
  if (props.result) return props.result
  if (!pinnedRecord.value) return null
  return {
    record_id: pinnedRecord.value.id,
    status: pinnedRecord.value.status,
    inputs: pinnedRecord.value.inputs,
    outputs: pinnedRecord.value.outputs,
    error: pinnedRecord.value.error,
    latency: pinnedRecord.value.latency,
    is_pinned: true,
  }
})
const histories = computed(() => nodeDebugHistories.value[props.nodeId] || [])
const isPinned = computed(() => Boolean(effectiveResult.value?.is_pinned || pinnedRecord.value))
const isRunning = computed(() => Boolean(nodeDebugLoading.value[props.nodeId]))
const isFailed = computed(
  () => effectiveResult.value?.status === 'failed' || Boolean(effectiveResult.value?.error),
)

const latencyText = computed(() => {
  const latency = Number(effectiveResult.value?.latency)
  return Number.isFinite(latency) ? `${latency.toFixed(2)}s` : ''
})

const formatValue = (value: any) => {
  if (value === undefined || value === null || value === '') return '-'
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

const displayValue = computed(() => {
  if (!effectiveResult.value) return ''
  if (isFailed.value) {
    return formatValue({
      error: effectiveResult.value.error || '节点运行失败',
      outputs: effectiveResult.value.outputs || {},
    })
  }
  return formatValue(effectiveResult.value.outputs || {})
})

const onRunToHere = async () => {
  await runNodeDebugToHere(workflowId.value, props.nodeId)
}

const onOpenHistories = async () => {
  await loadNodeDebugHistories(workflowId.value, props.nodeId)
  historyVisible.value = true
}

const onTogglePin = async () => {
  if (isPinned.value) {
    await unpinNodeDebugResult(workflowId.value, props.nodeId)
    return
  }
  await pinNodeDebugResult(workflowId.value, props.nodeId, effectiveResult.value?.record_id)
}

const onPinHistory = async (recordId: string) => {
  await pinNodeDebugResult(workflowId.value, props.nodeId, recordId)
  historyVisible.value = false
}
</script>

<template>
  <div
    class="nodrag nowheel flex items-center justify-between gap-2 rounded-lg border p-2 text-xs"
    :class="
      isPinned ? 'border-blue-300 bg-blue-50 shadow-sm shadow-blue-100' : 'border-gray-200 bg-white'
    "
  >
    <div class="flex items-center gap-1 text-gray-600">
      <icon-pushpin v-if="isPinned" class="text-blue-600" />
      <icon-code v-else />
      <span>节点调试</span>
      <a-tag v-if="isPinned" size="small" color="arcoblue">已盯住</a-tag>
    </div>
    <div class="flex items-center gap-1">
      <WorkflowHoverHint content="复用最近一次工作流调试输入，运行到当前节点后停止">
        <a-button size="mini" type="text" :loading="isRunning" @click.stop="onRunToHere">
          <template #icon>
            <icon-play-arrow />
          </template>
        </a-button>
      </WorkflowHoverHint>
      <WorkflowHoverHint content="查看节点调试历史">
        <a-button size="mini" type="text" @click.stop="onOpenHistories">
          <template #icon>
            <icon-history />
          </template>
        </a-button>
      </WorkflowHoverHint>
      <WorkflowHoverHint :content="isPinned ? '取消盯住节点结果' : '盯住最近节点结果'">
        <a-button
          size="mini"
          :type="isPinned ? 'primary' : 'text'"
          :disabled="!effectiveResult"
          @click.stop="onTogglePin"
        >
          <template #icon>
            <icon-pushpin />
          </template>
        </a-button>
      </WorkflowHoverHint>
    </div>
  </div>
  <div
    v-if="effectiveResult"
    class="nodrag nowheel flex flex-col gap-2 rounded-lg border p-3 text-xs"
    :class="
      isFailed
        ? 'border-red-200 bg-red-50 text-red-700'
        : 'border-emerald-200 bg-emerald-50 text-emerald-700'
    "
  >
    <div class="flex items-center justify-between gap-2">
      <div class="flex items-center gap-1 font-semibold">
        <icon-exclamation-circle-fill v-if="isFailed" />
        <icon-check-circle-fill v-else />
        <span>{{ isFailed ? '运行错误' : '运行输出' }}</span>
      </div>
      <div v-if="latencyText" class="text-gray-500">{{ latencyText }}</div>
    </div>
    <WorkflowOutputRenderer
      v-if="props.outputFields?.length"
      :outputs="effectiveResult.outputs || {}"
      :fields="props.outputFields"
      compact
    />
    <pre
      v-else
      class="max-h-[120px] overflow-y-auto whitespace-pre-wrap break-words rounded bg-white/80 p-2 leading-5 text-gray-700"
      >{{ displayValue }}</pre
    >
  </div>
  <a-modal v-model:visible="historyVisible" title="节点调试历史" :footer="false" width="720px">
    <div class="flex max-h-[560px] flex-col gap-3 overflow-y-auto">
      <a-empty v-if="histories.length <= 0">暂无节点调试历史</a-empty>
      <div
        v-for="history in histories"
        :key="history.id"
        class="rounded-lg border border-gray-200 p-3 text-xs"
      >
        <div class="mb-2 flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <a-tag :color="history.status === 'failed' ? 'red' : 'green'" size="small">
              {{ history.status === 'failed' ? '失败' : '成功' }}
            </a-tag>
            <span class="text-gray-500">{{
              new Date(history.created_at * 1000).toLocaleString()
            }}</span>
            <span class="text-gray-500">{{ Number(history.latency || 0).toFixed(2) }}s</span>
          </div>
          <a-button size="mini" type="outline" @click="onPinHistory(history.id)">
            盯住此结果
          </a-button>
        </div>
        <pre
          class="max-h-[180px] overflow-y-auto whitespace-pre-wrap break-words rounded bg-gray-50 p-2 text-gray-700"
          >{{
            formatValue(
              history.error ? { error: history.error, outputs: history.outputs } : history.outputs,
            )
          }}</pre
        >
      </div>
    </div>
  </a-modal>
</template>
