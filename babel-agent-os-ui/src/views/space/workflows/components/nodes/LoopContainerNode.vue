<script setup lang="ts">
import { Handle, type NodeProps, Position } from '@vue-flow/core'
import { computed } from 'vue'
import { useWorkflowDebugResults } from '../../hooks/use-workflow-debug-results'
import WorkflowNodeDebugResult from './WorkflowNodeDebugResult.vue'

const props = defineProps<NodeProps>()
const { nodeDebugResults } = useWorkflowDebugResults()
const debugResult = computed(() => nodeDebugResults.value[props.id])
const isIteration = computed(() => props.type === 'iteration_container' || props.data?.node_type === 'iteration_container')
const bodyLabel = computed(() => isIteration.value ? '迭代体' : '循环体')
const inputLabel = computed(() => isIteration.value ? 'items' : 'seed')
const outputLabel = computed(() => isIteration.value ? 'outputs' : 'outputs / selected')
const executionLabel = computed(() => isIteration.value
  ? `逐项执行 · 串行 ${props.data?.parallelism || 1}`
  : `${props.data?.repeat_count || 1} 次 · ${props.data?.selection_mode || 'all'}`)
</script>

<template>
  <div class="container-overview relative w-[460px] rounded-2xl border border-cyan-200 bg-white shadow-sm">
    <div class="flex items-center gap-2 px-4 pt-3 text-gray-700">
      <a-avatar shape="square" :size="26" class="rounded-lg bg-cyan-600"><icon-loop :size="16" /></a-avatar>
      <div class="font-semibold">{{ props.data?.title }}</div>
      <span class="ml-auto rounded bg-cyan-50 px-2 py-0.5 text-[11px] text-cyan-700">{{ bodyLabel }}</span>
    </div>
    <div class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 px-4 pb-3 pt-3 text-xs text-gray-500">
      <span>输入</span><span class="text-gray-700">{{ inputLabel }}</span>
      <span>{{ isIteration ? '执行' : '循环' }}</span><span class="text-gray-700">{{ executionLabel }}</span>
      <span>输出</span><span class="text-gray-700">{{ outputLabel }}</span>
    </div>
    <!-- 概览节点参与主流程连线，底部端点连接到下方循环体。 -->
    <handle type="target" :position="Position.Left" :style="{ top: '52px' }" class="!h-4 !w-4 !bg-cyan-600" />
    <handle type="source" :position="Position.Right" :style="{ top: '52px' }" class="!h-4 !w-4 !bg-cyan-600" />
    <handle id="container-body" type="source" :position="Position.Bottom" class="!h-3 !w-3 !bg-cyan-600" />
    <workflow-node-debug-result :node-id="props.id" :result="debugResult" />
  </div>
</template>
