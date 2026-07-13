<script setup lang="ts">
import {
  BaseEdge,
  EdgeLabelRenderer,
  getSmoothStepPath,
  type EdgeProps,
} from '@vue-flow/core'
import { computed, inject } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps<EdgeProps>()
const { t } = useI18n()
const insertAgentOnEdge = inject<(edgeId: string) => void>('multiAgentWorkflowInsert')

const path = computed(() => getSmoothStepPath({
  sourceX: props.sourceX,
  sourceY: props.sourceY,
  targetX: props.targetX,
  targetY: props.targetY,
  sourcePosition: props.sourcePosition,
  targetPosition: props.targetPosition,
  borderRadius: 18,
  offset: 22,
}))

const insertAgent = () => insertAgentOnEdge?.(props.id)
</script>

<template>
  <BaseEdge
    :id="id"
    :path="path[0]"
    :marker-end="markerEnd"
    :style="style"
    :interaction-width="20"
  />
  <EdgeLabelRenderer>
    <button
      class="workflow-edge-insert nodrag nopan"
      :style="{ transform: `translate(-50%, -50%) translate(${path[1]}px, ${path[2]}px)` }"
      :title="t('multiAgent.workflowInsertAgent')"
      type="button"
      @click.stop="insertAgent"
    >
      <icon-plus />
    </button>
  </EdgeLabelRenderer>
</template>

<style scoped>
.workflow-edge-insert {
  position: absolute;
  z-index: 2;
  display: grid;
  width: 24px;
  height: 24px;
  place-items: center;
  border: 1px solid rgba(var(--primary-6), 0.28);
  border-radius: 999px;
  background: var(--color-bg-1);
  color: rgb(var(--primary-6));
  font-size: 12px;
  opacity: 0.42;
  pointer-events: all;
  box-shadow: 0 5px 16px rgba(var(--gray-10), 0.12);
  transition: opacity 140ms ease, transform 140ms ease, background 140ms ease;
}

.workflow-edge-insert:hover,
.workflow-edge-insert:focus-visible {
  background: rgb(var(--primary-6));
  color: var(--color-white);
  opacity: 1;
}

</style>
