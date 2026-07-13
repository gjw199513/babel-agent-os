<script setup lang="ts">
import { Handle, type NodeProps, Position } from '@vue-flow/core'
import { computed } from 'vue'
import { useWorkflowDebugResults } from '../../hooks/use-workflow-debug-results'
import WorkflowNodeDebugResult from './WorkflowNodeDebugResult.vue'

const props = defineProps<NodeProps>()
const { nodeDebugResults } = useWorkflowDebugResults()
const debugResult = computed(() => nodeDebugResults.value[props.id])
const project = computed(() => props.data?.project ?? {})
const boundElements = computed(() => (project.value?.elements ?? []).filter((element: Record<string, any>) => element.bindingRef))
</script>

<template>
  <div
    class="flex flex-col gap-3 rounded-2xl p-3 bg-white border-[2px] border-transparent shadow-sm hover:shadow-md selected-border w-[360px]"
  >
    <div class="flex items-center gap-2">
      <a-avatar shape="square" :size="24" class="bg-fuchsia-500 rounded-lg flex-shrink-0">
        <icon-image :size="16" />
      </a-avatar>
      <div class="text-gray-700 font-semibold line-clamp-1">{{ props.data?.title }}</div>
      <a-tag size="small" color="magenta" class="ml-auto">特殊节点</a-tag>
    </div>

    <div class="flex flex-col gap-2 bg-gray-100 rounded-lg p-3">
      <div class="flex items-center gap-2 text-gray-700">
        <icon-caret-down />
        <div class="text-xs font-semibold">画板工程</div>
      </div>
      <div class="aspect-[9/16] w-[96px] overflow-hidden rounded bg-black border border-gray-200">
        <div
          class="w-full h-full flex items-center justify-center text-[10px] text-gray-400"
          :style="{ background: project.background || '#050505' }"
        >
          {{ project.title || 'Image' }}
        </div>
      </div>
      <div class="text-xs text-gray-500">
        {{ project.width || 720 }} x {{ project.height || 1280 }}
      </div>
      <div class="text-xs text-gray-500">
        已绑定 {{ boundElements.length }} 个参数
      </div>
    </div>

    <div class="flex flex-col items-start bg-gray-100 rounded-lg p-3">
      <div class="flex items-center gap-2 mb-2 text-gray-700">
        <icon-caret-down />
        <div class="text-xs font-semibold">输出数据</div>
      </div>
      <div class="flex flex-col gap-2">
        <div v-for="output in props.data?.outputs" :key="output.name" class="flex items-center gap-2 text-xs">
          <div class="max-w-[180px] text-gray-700 truncate">{{ output.name }}</div>
          <div class="text-gray-500 bg-gray-200 px-1 py-0.5 rounded">{{ output.type === 'file' ? 'image' : output.type }}</div>
        </div>
      </div>
    </div>

    <handle
      type="source"
      :position="Position.Right"
      class="!w-4 !h-4 !bg-blue-700 !text-white flex items-center justify-center"
    >
      <icon-plus :size="12" class="pointer-events-none" />
    </handle>
    <handle
      type="target"
      :position="Position.Left"
      class="!w-4 !h-4 !bg-blue-700 !text-white flex items-center justify-center"
    >
      <icon-plus :size="12" class="pointer-events-none" />
    </handle>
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
