<script setup lang="ts">
import { Handle, Position, type NodeProps } from '@vue-flow/core'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps<NodeProps>()
const { t } = useI18n()

const nodeType = computed(() => String(props.data?.node_type || 'agent'))
const isAgent = computed(() => nodeType.value === 'agent')
const isStart = computed(() => nodeType.value === 'start')
const isEnd = computed(() => nodeType.value === 'end')
const bindingStatus = computed(() => String(props.data?.chat_service_status || 'unknown'))
const isBound = computed(() => Boolean(props.data?.chat_service_id)
  && ['published', 'unknown'].includes(bindingStatus.value))
const isInvalid = computed(() => Boolean(props.data?.chat_service_id)
  && !['published', 'unknown'].includes(bindingStatus.value))
const runStatus = computed(() => String(props.data?.run_status || 'idle'))
const hasRunStatus = computed(() => runStatus.value !== 'idle')
const isVerticalFlow = computed(() => props.data?.flow_direction === 'vertical')
const runStatusLabel = computed(() => {
  if (runStatus.value === 'running') return t('multiAgent.runRunning')
  if (runStatus.value === 'succeeded') return t('multiAgent.runSucceeded')
  if (runStatus.value === 'failed') return t('multiAgent.runNodeFailed')
  if (runStatus.value === 'skipped') return t('multiAgent.runSkipped')
  return t('multiAgent.runWaiting')
})
const eyebrow = computed(() => {
  if (isStart.value) return t('multiAgent.workflowStart')
  if (isEnd.value) return t('multiAgent.workflowEnd')
  return t('multiAgent.workflowAgent')
})
</script>

<template>
  <div
    class="workflow-node"
    :class="{
      'workflow-node--boundary': !isAgent,
      'workflow-node--selected': selected,
      'workflow-node--unbound': isAgent && !isBound,
      [`workflow-node--${runStatus}`]: isAgent,
    }"
  >
    <Handle
      v-if="!isStart && data?.show_handles !== false"
      type="target"
      :position="isVerticalFlow ? Position.Top : Position.Left"
    />

    <div class="workflow-node__icon" :class="`workflow-node__icon--${nodeType}`">
      <icon-play-arrow v-if="isStart" />
      <icon-check v-else-if="isEnd" />
      <icon-loading v-else-if="runStatus === 'running'" />
      <icon-check v-else-if="runStatus === 'succeeded'" />
      <icon-close v-else-if="runStatus === 'failed'" />
      <icon-minus-circle v-else-if="runStatus === 'skipped'" />
      <icon-robot v-else />
    </div>
    <div class="workflow-node__body">
      <div class="workflow-node__eyebrow">
        <span>{{ eyebrow }}</span>
        <span
          v-if="isAgent"
          class="workflow-node__status"
          :class="{
            'is-ready': !hasRunStatus && isBound,
            'is-invalid': !hasRunStatus && isInvalid,
            'is-running': runStatus === 'running',
            'is-succeeded': runStatus === 'succeeded',
            'is-failed': runStatus === 'failed',
            'is-skipped': runStatus === 'skipped',
          }"
        >
          {{ hasRunStatus
            ? runStatusLabel
            : isInvalid
            ? t('multiAgent.unpublishedService')
            : (isBound ? t('multiAgent.bound') : t('multiAgent.unbound'))
          }}
        </span>
      </div>
      <div class="workflow-node__title">{{ data?.label }}</div>
    </div>

    <Handle
      v-if="!isEnd && data?.show_handles !== false"
      type="source"
      :position="isVerticalFlow ? Position.Bottom : Position.Right"
    />
  </div>
</template>

<style scoped>
.workflow-node {
  display: flex;
  width: 244px;
  min-height: 76px;
  align-items: center;
  gap: 12px;
  padding: 13px 15px;
  border: 1px solid var(--color-border-2);
  border-radius: 14px;
  background: var(--color-bg-1);
  box-shadow: 0 10px 28px rgba(var(--gray-10), 0.08);
  transition: border-color 160ms ease, box-shadow 160ms ease, transform 160ms ease;
}

.workflow-node:hover,
.workflow-node--selected {
  border-color: rgb(var(--primary-6));
  box-shadow: 0 0 0 3px rgba(var(--primary-6), 0.1), 0 14px 32px rgba(var(--gray-10), 0.12);
  transform: translateY(-1px);
}

.workflow-node--unbound {
  border-style: dashed;
}

.workflow-node--running {
  border-color: rgb(var(--primary-6));
  box-shadow: 0 0 0 4px rgba(var(--primary-6), 0.12), 0 14px 34px rgba(var(--primary-6), 0.16);
  animation: workflow-node-running 1.5s ease-in-out infinite;
}

.workflow-node--succeeded {
  border-color: rgb(var(--green-6));
  box-shadow: 0 0 0 3px rgba(var(--green-6), 0.1), 0 12px 28px rgba(var(--green-6), 0.1);
}

.workflow-node--failed {
  border-color: rgb(var(--red-6));
  box-shadow: 0 0 0 3px rgba(var(--red-6), 0.1), 0 12px 28px rgba(var(--red-6), 0.12);
}

.workflow-node--skipped {
  border-style: dashed;
  border-color: var(--color-border-3);
  box-shadow: none;
  opacity: 0.72;
}

@keyframes workflow-node-running {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-2px); }
}

.workflow-node--boundary {
  width: 196px;
  min-height: 68px;
}

.workflow-node__icon {
  display: grid;
  width: 36px;
  height: 36px;
  flex: none;
  place-items: center;
  border-radius: 11px;
  background: rgba(var(--primary-6), 0.1);
  color: rgb(var(--primary-6));
  font-size: 17px;
}

.workflow-node__icon--start {
  background: rgba(var(--green-6), 0.12);
  color: rgb(var(--green-6));
}

.workflow-node__icon--end {
  background: rgba(var(--purple-6), 0.12);
  color: rgb(var(--purple-6));
}

.workflow-node__body {
  min-width: 0;
  flex: 1;
}

.workflow-node__eyebrow {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: var(--color-text-3);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  line-height: 16px;
  text-transform: uppercase;
}

.workflow-node__status {
  color: rgb(var(--orange-6));
  letter-spacing: 0;
}

.workflow-node__status.is-ready {
  color: rgb(var(--green-6));
}

.workflow-node__status.is-invalid {
  color: rgb(var(--orange-6));
}

.workflow-node__status.is-running {
  color: rgb(var(--primary-6));
}

.workflow-node__status.is-succeeded {
  color: rgb(var(--green-6));
}

.workflow-node__status.is-failed {
  color: rgb(var(--red-6));
}

.workflow-node__status.is-skipped {
  color: var(--color-text-3);
}

.workflow-node__title {
  overflow: hidden;
  margin-top: 4px;
  color: var(--color-text-1);
  font-size: 14px;
  font-weight: 650;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

:deep(.vue-flow__handle) {
  width: 11px;
  height: 11px;
  border: 2px solid var(--color-bg-1);
  background: rgb(var(--primary-6));
  box-shadow: 0 0 0 1px rgba(var(--primary-6), 0.35);
}

:deep(.vue-flow__handle-left) {
  left: -6px;
}

:deep(.vue-flow__handle-right) {
  right: -6px;
}

:deep(.vue-flow__handle-top) {
  top: -6px;
}

:deep(.vue-flow__handle-bottom) {
  bottom: -6px;
}
</style>
