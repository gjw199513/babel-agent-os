<script setup lang="ts">
import { Handle, type NodeProps, Position } from '@vue-flow/core'
import { computed } from 'vue'
const props = defineProps<NodeProps>()
const label = computed(() => props.type === 'iteration_end' ? '迭代输出' : '循环输出')
</script>

<template>
  <div class="nodrag flex items-center gap-2 rounded-lg border border-cyan-300 bg-white px-3 py-2 text-xs font-semibold text-cyan-800 shadow-sm">
    <handle type="target" :position="Position.Left" class="!h-3 !w-3 !bg-cyan-600" />{{ label }}
    <icon-check-circle />
  </div>
</template>
