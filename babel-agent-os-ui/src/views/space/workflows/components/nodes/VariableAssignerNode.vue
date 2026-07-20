<script setup lang="ts">
import { computed } from 'vue'
import { Handle, type NodeProps, Position } from '@vue-flow/core'
import { useWorkflowDebugResults } from '../../hooks/use-workflow-debug-results'
import WorkflowNodeDebugResult from './WorkflowNodeDebugResult.vue'

const props = defineProps<NodeProps>()
const { nodeDebugResults } = useWorkflowDebugResults()
const debugResult = computed(() => nodeDebugResults.value[props.id])
</script>

<template>
  <div
    class="flex flex-col gap-3 rounded-2xl p-3 bg-white border-[2px] border-transparent shadow-sm hover:shadow-md selected-border w-[360px]"
  >
    <div class="flex items-center gap-2">
      <a-avatar shape="square" :size="24" class="bg-amber-500 rounded-lg flex-shrink-0">
        <icon-edit />
      </a-avatar>
      <div class="text-gray-700 font-semibold">{{ props.data?.title }}</div>
    </div>
    <div class="flex flex-col gap-2 bg-gray-100 rounded-lg p-3">
      <div class="text-xs font-semibold text-gray-700">变量赋值</div>
      <div
        v-for="assignment in props.data?.assignments"
        :key="assignment.name"
        class="flex items-center justify-between gap-2 text-xs"
      >
        <div class="flex items-center gap-1 min-w-0">
          <span class="text-gray-700 truncate">{{ assignment.name }}</span>
          <span class="text-gray-500 bg-gray-200 px-1 py-0.5 rounded">{{ assignment.type }}</span>
        </div>
        <span class="text-gray-500 truncate max-w-[160px]">
          {{
            assignment.value?.type === 'ref'
              ? `引用 / ${assignment.value?.content?.ref_var_name}`
              : assignment.value?.content ?? ''
          }}
        </span>
      </div>
      <div v-if="!props.data?.assignments?.length" class="text-xs text-gray-500">暂无赋值变量</div>
    </div>
    <div class="flex flex-col gap-2 bg-gray-100 rounded-lg p-3">
      <div class="text-xs font-semibold text-gray-700">输出变量</div>
      <div
        v-for="output in props.data?.outputs"
        :key="output.name"
        class="flex items-center gap-2 text-xs"
      >
        <span class="text-gray-700">{{ output.name }}</span>
        <span class="text-gray-500 bg-gray-200 px-1 py-0.5 rounded">{{ output.type }}</span>
      </div>
    </div>
    <handle type="target" :position="Position.Left" class="!w-4 !h-4 !bg-blue-700" />
    <handle type="source" :position="Position.Right" class="!w-4 !h-4 !bg-blue-700" />
    <workflow-node-debug-result :node-id="props.id" :result="debugResult" />
  </div>
</template>

<style scoped>
.selected {
  .selected-border {
    @apply border-blue-700;
  }
}
</style>
