<script setup lang="ts">
import { Handle, type NodeProps, Position } from '@vue-flow/core'
import { computed } from 'vue'
import { useWorkflowDebugResults } from '../../hooks/use-workflow-debug-results'
import WorkflowNodeDebugResult from './WorkflowNodeDebugResult.vue'

const props = defineProps<NodeProps>()
const { nodeDebugResults } = useWorkflowDebugResults()
const debugResult = computed(() => nodeDebugResults.value[props.id])
</script>

<template>
  <div class="flex flex-col gap-3 rounded-2xl p-3 bg-white border-[2px] border-transparent shadow-sm hover:shadow-md selected-border transition-all w-[360px]">
    <div class="flex items-center gap-2">
      <a-avatar shape="square" :size="24" class="bg-amber-600 rounded-lg"><icon-user :size="16" /></a-avatar>
      <div class="text-gray-700 font-semibold">{{ props.data?.title }}</div>
    </div>
    <div class="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
      未确认时，后续动作不会执行。
    </div>
    <div class="text-xs text-gray-500 line-clamp-2">{{ props.data?.action_summary || props.data?.prompt }}</div>
    <handle type="target" :position="Position.Left" class="!w-4 !h-4 !bg-amber-600" />
    <handle type="source" :position="Position.Right" class="!w-4 !h-4 !bg-amber-600" />
    <workflow-node-debug-result :node-id="props.id" :result="debugResult" />
  </div>
</template>

<style scoped>.selected .selected-border { @apply border-amber-600; }</style>
