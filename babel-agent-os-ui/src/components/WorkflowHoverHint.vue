<template>
  <span
    class="workflow-hover-hint"
    :class="[`workflow-hover-hint--${placement}`, { 'workflow-hover-hint--rich': hasRichContent }]"
    :data-tooltip="hasRichContent ? undefined : content"
  >
    <slot />
    <span v-if="hasRichContent" class="workflow-hover-hint__bubble">
      <slot name="content" />
    </span>
  </span>
</template>

<script setup lang="ts">
import { computed, useSlots } from 'vue'

withDefaults(
  defineProps<{
    content?: string
    placement?: 'top' | 'right' | 'bottom' | 'left'
  }>(),
  {
    placement: 'top',
    content: '',
  },
)

const slots = useSlots()
const hasRichContent = computed(() => Boolean(slots.content))
</script>

<style scoped>
.workflow-hover-hint {
  position: relative;
  display: inline-flex;
  min-width: 0;
  vertical-align: middle;
}

.workflow-hover-hint::after {
  position: absolute;
  z-index: 1000;
  width: max-content;
  max-width: 260px;
  padding: 7px 10px;
  border: 1px solid rgb(55 65 81);
  border-radius: 6px;
  background: rgb(31 41 55);
  box-shadow: 0 8px 18px rgb(15 23 42 / 18%);
  color: white;
  content: attr(data-tooltip);
  font-size: 12px;
  font-weight: 400;
  line-height: 18px;
  opacity: 0;
  pointer-events: none;
  visibility: hidden;
  white-space: normal;
  overflow-wrap: anywhere;
  transition: opacity 120ms ease;
}

.workflow-hover-hint__bubble {
  position: absolute;
  z-index: 1000;
  width: max-content;
  max-width: 260px;
  padding: 7px 10px;
  border: 1px solid rgb(55 65 81);
  border-radius: 6px;
  background: rgb(31 41 55);
  box-shadow: 0 8px 18px rgb(15 23 42 / 18%);
  color: white;
  font-size: 12px;
  font-weight: 400;
  line-height: 18px;
  opacity: 0;
  pointer-events: none;
  visibility: hidden;
  white-space: normal;
  overflow-wrap: anywhere;
  transition: opacity 120ms ease;
}

.workflow-hover-hint--rich::after {
  display: none;
}

.workflow-hover-hint:hover::after,
.workflow-hover-hint:focus-within::after,
.workflow-hover-hint:hover .workflow-hover-hint__bubble,
.workflow-hover-hint:focus-within .workflow-hover-hint__bubble {
  opacity: 1;
  visibility: visible;
}

.workflow-hover-hint--top::after,
.workflow-hover-hint--top .workflow-hover-hint__bubble {
  bottom: calc(100% + 8px);
  left: 50%;
  transform: translateX(-50%);
}

.workflow-hover-hint--right::after,
.workflow-hover-hint--right .workflow-hover-hint__bubble {
  top: 50%;
  left: calc(100% + 8px);
  transform: translateY(-50%);
}

.workflow-hover-hint--bottom::after,
.workflow-hover-hint--bottom .workflow-hover-hint__bubble {
  top: calc(100% + 8px);
  left: 50%;
  transform: translateX(-50%);
}

.workflow-hover-hint--left::after,
.workflow-hover-hint--left .workflow-hover-hint__bubble {
  top: 50%;
  right: calc(100% + 8px);
  transform: translateY(-50%);
}
</style>
