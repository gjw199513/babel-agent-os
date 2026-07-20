<script setup lang="ts">
import { Handle, Position, type NodeProps } from '@vue-flow/core'
import { computed } from 'vue'

const props = defineProps<NodeProps>()
const isIteration = computed(() => props.type === 'iteration_body' || props.data?.owner_type === 'iteration_container')
const title = computed(() => isIteration.value ? '迭代体' : '循环体')
</script>

<template>
  <div class="container-body relative h-full w-full overflow-visible rounded-2xl border border-cyan-200 bg-cyan-50/70 shadow-sm">
    <div class="pointer-events-none absolute inset-0 container-body-grid"></div>
    <div class="pointer-events-none absolute inset-x-0 top-0 z-10 flex h-12 items-center gap-2 rounded-t-2xl border-b border-cyan-100 bg-white/90 px-5 text-gray-700 backdrop-blur-sm">
      <a-avatar shape="square" :size="24" class="rounded-lg bg-cyan-600"><icon-loop :size="14" /></a-avatar>
      <span class="font-semibold">{{ title }}</span>
    </div>
    <!-- 这三个端点只用于表达循环体边界与内部首尾节点的关系。 -->
    <handle id="container-body" type="target" :position="Position.Top" class="!h-3 !w-3 !bg-cyan-600" />
    <!-- 入口/出口的连接方向朝向画布内部，避免连线先绕到容器外侧。 -->
    <handle id="body-entry" type="source" :position="Position.Right" :style="{ left: '0px', right: 'auto', top: '50%', transform: 'translate(-50%, -50%)' }" class="!h-4 !w-4 !bg-cyan-600" />
    <handle id="body-exit" type="target" :position="Position.Left" :style="{ left: 'auto', right: '0px', top: '50%', transform: 'translate(50%, -50%)' }" class="!h-4 !w-4 !bg-cyan-600" />
  </div>
</template>

<style scoped>
.container-body-grid {
  background-image: radial-gradient(rgb(8 145 178 / 20%) 1px, transparent 1px);
  background-size: 14px 14px;
}
</style>
