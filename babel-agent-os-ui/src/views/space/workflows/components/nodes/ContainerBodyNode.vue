<script setup lang="ts">
import { Handle, Position, type NodeProps } from '@vue-flow/core'
import { computed } from 'vue'

const props = defineProps<NodeProps>()
const isIteration = computed(() => props.type === 'iteration_body' || props.data?.owner_type === 'iteration_container')
const title = computed(() => isIteration.value ? '迭代体' : '循环体')
const hint = computed(() => isIteration.value
  ? '当前工作流中的局部子画布；按输入列表逐项执行'
  : '当前工作流中的局部子画布；按次数重复执行')
const entryLabel = computed(() => isIteration.value ? '迭代上下文：item · index' : '循环上下文：seed · index')
</script>

<template>
  <div class="container-body relative h-full w-full overflow-visible rounded-2xl border border-cyan-200 bg-cyan-50/70 shadow-sm">
    <div class="pointer-events-none absolute inset-0 container-body-grid"></div>
    <div class="pointer-events-none absolute inset-x-0 top-0 z-10 flex h-12 items-center gap-2 rounded-t-2xl border-b border-cyan-100 bg-white/85 px-5 text-gray-700 backdrop-blur-sm">
      <a-avatar shape="square" :size="24" class="rounded-lg bg-cyan-600"><icon-loop :size="14" /></a-avatar>
      <span class="font-semibold">{{ title }}</span>
      <span class="text-xs text-cyan-700">{{ hint }}</span>
      <span class="ml-auto text-xs text-cyan-700">入口：{{ entryLabel }}　出口：本轮结果</span>
    </div>
    <!-- 循环体画布自身就是入口与出口：左侧拉出首节点，末节点接到右侧。 -->
    <handle id="container-body" type="target" :position="Position.Top" class="!h-3 !w-3 !bg-cyan-600" />
    <handle id="body-entry" type="source" :position="Position.Left" :style="{ top: '50%' }" class="!h-4 !w-4 !bg-cyan-600" />
    <handle id="body-exit" type="target" :position="Position.Right" :style="{ top: '50%' }" class="!h-4 !w-4 !bg-cyan-600" />
    <span class="absolute -left-1 top-1/2 -translate-x-full -translate-y-1/2 whitespace-nowrap text-[10px] text-cyan-700">{{ entryLabel }}</span>
    <span class="absolute -right-1 top-1/2 translate-x-full -translate-y-1/2 whitespace-nowrap text-[10px] text-cyan-700">本轮结果</span>
  </div>
</template>

<style scoped>
.container-body-grid {
  background-image: radial-gradient(rgb(8 145 178 / 20%) 1px, transparent 1px);
  background-size: 14px 14px;
}
</style>
