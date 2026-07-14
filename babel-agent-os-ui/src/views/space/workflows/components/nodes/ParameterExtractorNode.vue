<script setup lang="ts">
import { Handle, type NodeProps, Position } from '@vue-flow/core'
import { computed } from 'vue'
import { IconFilter } from '@arco-design/web-vue/es/icon'
import { useWorkflowDebugResults } from '../../hooks/use-workflow-debug-results'
import WorkflowNodeDebugResult from './WorkflowNodeDebugResult.vue'

const props = defineProps<NodeProps>()
const { nodeDebugResults } = useWorkflowDebugResults()
const debugResult = computed(() => nodeDebugResults.value[props.id])
</script>

<template>
  <div class="flex w-[300px] flex-col gap-3 rounded-2xl border-[2px] border-transparent bg-white p-3 shadow-sm hover:shadow-md selected-border">
    <div class="flex items-center gap-2">
      <a-avatar shape="square" :size="24" class="rounded-lg bg-violet-700">
        <icon-filter :size="16" />
      </a-avatar>
      <div class="font-semibold text-gray-700">{{ props.data?.title }}</div>
    </div>
    <div class="rounded-lg bg-gray-100 p-3">
      <div class="mb-2 flex items-center justify-between text-xs font-semibold text-gray-700">
        <span>提取字段</span>
        <a-tag size="small" color="purple">{{ props.data?.parameters?.length || 0 }}</a-tag>
      </div>
      <div v-if="props.data?.parameters?.length" class="flex flex-wrap gap-1">
        <a-tag v-for="parameter in props.data.parameters" :key="parameter.name" size="small">
          {{ parameter.name }} · {{ parameter.type }}
        </a-tag>
      </div>
      <div v-else class="text-xs text-gray-500">尚未配置提取字段</div>
    </div>
    <div class="truncate rounded-lg bg-gray-50 px-2 py-1 text-xs text-gray-500">
      {{ props.data?.instruction || '按字段描述从上游文本中提取 JSON' }}
    </div>
    <handle type="target" :position="Position.Left" class="!h-4 !w-4 !bg-blue-700" />
    <handle type="source" :position="Position.Right" class="!h-4 !w-4 !bg-blue-700" />
    <workflow-node-debug-result :node-id="props.id" :result="debugResult" />
  </div>
</template>

<style scoped>
.selected .selected-border {
  @apply border-blue-700;
}
</style>
