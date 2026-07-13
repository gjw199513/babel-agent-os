<script setup lang="ts">
import { computed } from 'vue'
import { BaseEdge, EdgeLabelRenderer, getBezierPath, type EdgeProps, Position } from '@vue-flow/core'

const props = defineProps<EdgeProps>()

// 节点尺寸、拖动和自动布局都会让 Vue Flow 后续更新端点坐标。
// 自定义边若只在初始化时计算路径，数据边仍存在，但 SVG 会停在旧位置。
const edgeGeometry = computed(() => getBezierPath({
  sourceX: props.sourceX,
  sourceY: props.sourceY,
  sourcePosition: props.sourcePosition || Position.Right,
  targetX: props.targetX,
  targetY: props.targetY,
  targetPosition: props.targetPosition || Position.Left,
}))
const edgePath = computed(() => edgeGeometry.value[0])
const labelX = computed(() => edgeGeometry.value[1])
const labelY = computed(() => edgeGeometry.value[2])

const openInsertPicker = (event: MouseEvent) => {
  event.stopPropagation()
  window.dispatchEvent(new CustomEvent('workflow:insert-node-on-edge', {
    detail: {
      edgeId: props.id,
      source: props.source,
      sourceHandle: props.sourceHandleId,
      target: props.target,
      targetHandle: props.targetHandleId,
      clientX: event.clientX,
      clientY: event.clientY,
    },
  }))
}
</script>

<template>
  <base-edge :id="props.id" :path="edgePath" :style="props.style" />
  <edge-label-renderer>
    <button
      type="button"
      class="workflow-insert-edge nodrag nopan"
      :style="{ transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)` }"
      title="在线路中插入节点"
      aria-label="在线路中插入节点"
      @click="openInsertPicker"
    >
      <icon-plus :size="14" />
    </button>
  </edge-label-renderer>
</template>

<style scoped>
.workflow-insert-edge {
  position: absolute;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border: 2px solid white;
  border-radius: 999px;
  background: rgb(14 165 233);
  box-shadow: 0 2px 8px rgb(14 116 144 / 30%);
  color: white;
  cursor: pointer;
  opacity: 0.9;
  pointer-events: all;
  transition: transform 120ms ease, opacity 120ms ease, background-color 120ms ease;
}

.workflow-insert-edge:hover,
.workflow-insert-edge:focus-visible {
  opacity: 1;
  pointer-events: all;
}

.workflow-insert-edge:hover,
.workflow-insert-edge:focus-visible {
  background: rgb(2 132 199);
  outline: none;
}
</style>
